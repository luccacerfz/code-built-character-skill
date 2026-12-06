// Painted-figurine surface for the study: the colour is all in the baked texture; light only turns it. Wrapped
// diffuse, a warm band where light becomes shadow, one soft highlight (strong only on the metal region),
// a faint cool rim, screen-space occlusion when the renderer has it.
Shader "Study/Figurine"
{
    Properties
    {
        _BaseMap ("Painted colour", 2D) = "white" {}
        _RegionMap ("Region ids (id * 16)", 2D) = "black" {}
        _EmissionMap ("Emission", 2D) = "black" {}
        _EmissionStrength ("Emission strength", Float) = 0
        _Wrap ("Light wrap", Range(0,1)) = 0.35
        _ShadowTint ("Terminator warmth", Color) = (0.30, 0.11, 0.08, 1)
        _RimColor ("Rim colour", Color) = (0.80, 0.86, 1.0, 1)
        _RimGain ("Rim gain", Float) = 0.14
        _RimPower ("Rim power", Float) = 3.2
        _Gloss ("Highlight", Float) = 0.05
        _ShadowRadius ("Soft shadow radius (m)", Float) = 0.024
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }
        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode"="UniversalForward" }
            Cull Off
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            TEXTURE2D(_BaseMap);     SAMPLER(sampler_BaseMap);
            TEXTURE2D(_RegionMap);   SAMPLER(sampler_RegionMap);
            TEXTURE2D(_EmissionMap); SAMPLER(sampler_EmissionMap);

            CBUFFER_START(UnityPerMaterial)
                float4 _BaseMap_ST;
                float4 _ShadowTint;
                float4 _RimColor;
                float _EmissionStrength, _Wrap, _RimGain, _RimPower, _Gloss, _ShadowRadius;
            CBUFFER_END
            float _StudyDebug;   // set by StudyStudio for diagnostic stills: 1 = painted colour only, 2 = no terminator warmth, 3 = no occlusion

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float2 uv : TEXCOORD0; };
            struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; float3 positionWS : TEXCOORD1; float3 normalWS : TEXCOORD2; };

            Varyings vert(Attributes input)
            {
                Varyings o;
                VertexPositionInputs p = GetVertexPositionInputs(input.positionOS.xyz);
                o.positionCS = p.positionCS;
                o.positionWS = p.positionWS;
                o.normalWS = TransformObjectToWorldNormal(input.normalOS);
                o.uv = input.uv;
                return o;
            }

            // A big softbox has no hard cast shadows: average the sun's shadow over a small disc lying on the surface.
            float AreaShadow(float3 positionWS, float3 n)
            {
                float3 t = normalize(cross(abs(n.y) < 0.9 ? float3(0, 1, 0) : float3(1, 0, 0), n));
                float3 b = cross(n, t);
                float sum = 0.0;
                for (int k = 0; k < 20; k++)
                {
                    float r = sqrt((k + 0.5) / 20.0) * _ShadowRadius;
                    float a = k * 2.39996323;
                    float3 p = positionWS + (t * cos(a) + b * sin(a)) * r + n * (r * 0.35);
                    sum += MainLightRealtimeShadow(TransformWorldToShadowCoord(p));
                }
                return sum / 20.0;
            }

            half4 frag(Varyings i, FRONT_FACE_TYPE face : FRONT_FACE_SEMANTIC) : SV_Target
            {
                float3 n = normalize(i.normalWS) * IS_FRONT_VFACE(face, 1.0, -1.0);
                float3 v = GetWorldSpaceNormalizeViewDir(i.positionWS);
                float3 albedo = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv).rgb;
                if (_StudyDebug > 0.5 && _StudyDebug < 1.5) return half4(albedo, 1.0);
                float id = floor(SAMPLE_TEXTURE2D(_RegionMap, sampler_RegionMap, i.uv).r * 255.0 / 16.0 + 0.5);
                float metal = abs(id - 9.0) < 0.5 ? 1.0 : 0.0;
                float wet = (abs(id - 10.0) < 0.5 || abs(id - 11.0) < 0.5 || abs(id - 12.0) < 0.5) ? 1.0 : 0.0;

                Light sun = GetMainLight(TransformWorldToShadowCoord(i.positionWS));
                sun.shadowAttenuation = AreaShadow(i.positionWS, n);
                float ndl = dot(n, sun.direction);
                float wrap = saturate((ndl + _Wrap) / (1.0 + _Wrap));
                float shade = wrap * lerp(0.44, 1.0, sun.shadowAttenuation);     // soft studio: cast shadows only dim

                float aoDirect = 1.0, aoAmbient = 1.0;
                #if defined(_SCREEN_SPACE_OCCLUSION)
                    AmbientOcclusionFactor ao = GetScreenSpaceAmbientOcclusion(GetNormalizedScreenSpaceUV(i.positionCS));
                    if (_StudyDebug < 2.5) {
                        aoDirect = ao.directAmbientOcclusion;
                        aoAmbient = ao.indirectAmbientOcclusion;
                    }
                #endif

                float3 light = sun.color * shade * aoDirect + SampleSH(n) * aoAmbient;
                float turn = (ndl - 0.05) * 3.6;
                light += _ShadowTint.rgb * exp(-turn * turn) * (_StudyDebug > 1.5 && _StudyDebug < 2.5 ? 0.0 : 1.0);
                #if defined(_ADDITIONAL_LIGHTS)
                    uint count = GetAdditionalLightsCount();
                    for (uint k = 0u; k < count; ++k)
                    {
                        Light extra = GetAdditionalLight(k, i.positionWS);
                        light += extra.color * extra.distanceAttenuation * saturate(dot(n, extra.direction)) * aoDirect;
                    }
                #endif
                float3 colour = albedo * light;
                colour = lerp(colour, colour * 0.72, metal);

                float3 h = normalize(sun.direction + v);
                float gloss = lerp(lerp(_Gloss, 0.5, wet), 0.7, metal);
                float power = lerp(lerp(16.0, 130.0, wet), 48.0, metal);
                colour += pow(saturate(dot(n, h)), power) * gloss * sun.shadowAttenuation * sun.color * lerp(1.0, albedo * 1.8, metal);
                float sky = saturate(reflect(-v, n).y * 0.5 + 0.5);
                colour += metal * albedo * sky * sky * 0.45;

                float rim = pow(1.0 - saturate(dot(n, v)), _RimPower) * _RimGain;
                colour += _RimColor.rgb * rim * (0.35 + albedo) * aoAmbient;
                colour += SAMPLE_TEXTURE2D(_EmissionMap, sampler_EmissionMap, i.uv).rgb * _EmissionStrength;
                return half4(colour, 1.0);
            }
            ENDHLSL
        }
        UsePass "Universal Render Pipeline/Lit/ShadowCaster"
        UsePass "Universal Render Pipeline/Lit/DepthOnly"
        UsePass "Universal Render Pipeline/Lit/DepthNormals"
    }
}
