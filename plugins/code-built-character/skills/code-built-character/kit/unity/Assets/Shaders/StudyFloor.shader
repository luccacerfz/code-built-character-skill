// Floor of the studio: invisible except for the key light's shadow (_Blob = 0) or a round contact shade (_Blob = 1).
Shader "Study/Floor"
{
    Properties { _Opacity ("Opacity", Float) = 0.22 _Blob ("Contact blob", Float) = 0 _ShadowRadius ("Soft shadow radius (m)", Float) = 0.09 }
    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" "Queue"="Transparent" "RenderType"="Transparent" }
        Pass
        {
            Tags { "LightMode"="UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            CBUFFER_START(UnityPerMaterial) float _Opacity, _Blob, _ShadowRadius; CBUFFER_END
            struct A { float4 positionOS : POSITION; float2 uv : TEXCOORD0; };
            struct V { float4 positionCS : SV_POSITION; float3 positionWS : TEXCOORD0; float2 uv : TEXCOORD1; };
            V vert(A i)
            {
                V o;
                o.positionWS = TransformObjectToWorld(i.positionOS.xyz);
                o.positionCS = TransformWorldToHClip(o.positionWS);
                o.uv = i.uv;
                return o;
            }
            half4 frag(V i) : SV_Target
            {
                if (_Blob > 0.5)
                {
                    float r = saturate(1.0 - length(i.uv - 0.5) * 2.0);
                    return half4(0.04, 0.03, 0.03, r * r * _Opacity);
                }
                float lit = 0.0;                       // softbox on the sweep: average the shadow over a disc (9 cm on a 1.5 m figure)
                for (int k = 0; k < 32; k++)
                {
                    float r = sqrt((k + 0.5) / 32.0) * _ShadowRadius;
                    float a = k * 2.39996323;
                    float3 p = i.positionWS + float3(cos(a) * r, 0.0, sin(a) * r);
                    lit += MainLightRealtimeShadow(TransformWorldToShadowCoord(p));
                }
                return half4(0.03, 0.025, 0.025, (1.0 - lit / 32.0) * _Opacity);
            }
            ENDHLSL
        }
    }
}
