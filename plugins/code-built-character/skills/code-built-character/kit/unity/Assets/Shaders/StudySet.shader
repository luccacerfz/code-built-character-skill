// The studio set: a screen-space grey sweep, a floor that shows only the shadow, and a soft contact blob.
Shader "Study/Sweep"
{
    Properties { _Centre ("Centre", Color) = (0.61,0.60,0.60,1) _Middle ("Middle", Color) = (0.52,0.51,0.51,1) _Edge ("Edge", Color) = (0.37,0.37,0.38,1) }
    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" "Queue"="Background" }
        Pass
        {
            ZWrite Off Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            CBUFFER_START(UnityPerMaterial) float4 _Centre, _Middle, _Edge; CBUFFER_END
            struct V { float4 positionCS : SV_POSITION; float4 screen : TEXCOORD0; };
            V vert(float4 p : POSITION) { V o; o.positionCS = TransformObjectToHClip(p.xyz); o.screen = ComputeScreenPos(o.positionCS); return o; }
            half4 frag(V i) : SV_Target
            {
                float2 uv = i.screen.xy / i.screen.w;
                float d = length((uv - float2(0.5, 0.58)) * float2(1.15, 1.2));
                float3 c = lerp(_Centre.rgb, _Middle.rgb, smoothstep(0.0, 0.42, d));
                c = lerp(c, _Edge.rgb, smoothstep(0.42, 0.9, d));
                return half4(c, 1);
            }
            ENDHLSL
        }
    }
}
