Shader "NP/Surface"
{
    Properties
    {
        [MainColor] _BaseColor ("Couleur moyenne", Color) = (1,1,1,1)
        [MainTexture] _BaseMap ("Couleur (A = zone teintée)", 2D) = "white" {}
        [Normal] _BumpMap ("Relief", 2D) = "bump" {}
        _OrmMap ("ORM (occlusion, rugosité, métal)", 2D) = "white" {}
        _MaskMap ("Masque UV1 (occlusion, arêtes, creux)", 2D) = "red" {}
        [HDR] _EmissionColor ("Lueur", Color) = (0,0,0,1)
        _Gain ("Gain (2 = texture normalisée)", Float) = 2
        _TileSize ("Taille d'une répétition (m)", Float) = 1
        [Toggle] _WorldUV ("Projection monde", Float) = 0
        _BumpScale ("Force du relief", Range(0,2)) = 1
        _Smoothness ("Brillance", Range(0,2)) = 1
        _Metallic ("Métal", Range(0,1)) = 1
        _WearColor ("Métal nu (A = métallique)", Color) = (.5,.49,.46,.9)
        _WearAmount ("Usure des arêtes", Range(0,1)) = 0
        _GrimeAmount ("Saleté des creux", Range(0,1)) = .6
        _RoomGrime ("Saleté des murs", Range(0,1)) = 0
        _RoomHeight ("Hauteur de la salle", Float) = 3
        _SweepSpeed ("Balayage radar (tours/s)", Float) = 0
        _Cutoff ("Seuil de découpe", Range(0,1)) = .5
        [Toggle(_ALPHATEST_ON)] _AlphaClip ("Découpe", Float) = 0
        _PatchColor ("Écusson (personnages)", Color) = (1,1,1,1)
        [Toggle(_NP_TEAM)] _Team ("Personnage (masque = zones d'équipe)", Float) = 0
        [Toggle(_NP_SCREEN)] _Screen ("Écran CRT", Float) = 0
        [Enum(UnityEngine.Rendering.CullMode)] _Cull ("Faces cachées", Float) = 2
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Opaque" "Queue" = "Geometry" }
        Cull [_Cull]
        HLSLINCLUDE
        #pragma target 4.5
        #pragma multi_compile_instancing
        #pragma shader_feature_local _ALPHATEST_ON
        ENDHLSL
        Pass
        {
            Name "ForwardLit" Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma vertex NPVertex
            #pragma fragment NPForward
            #pragma shader_feature_local_fragment _ _NP_SCREEN _NP_TEAM
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile _ _ADDITIONAL_LIGHTS
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BLENDING
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BOX_PROJECTION
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_ATLAS
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #include "NPSurface.hlsl"
            ENDHLSL
        }
        Pass
        {
            Name "ShadowCaster" Tags { "LightMode" = "ShadowCaster" }
            ZWrite On ZTest LEqual ColorMask 0
            HLSLPROGRAM
            #pragma vertex NPShadowVertex
            #pragma fragment NPShadow
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include "NPSurface.hlsl"
            ENDHLSL
        }
        Pass
        {
            Name "DepthOnly" Tags { "LightMode" = "DepthOnly" }
            ZWrite On ColorMask R
            HLSLPROGRAM
            #pragma vertex NPVertex
            #pragma fragment NPDepth
            #include "NPSurface.hlsl"
            ENDHLSL
        }
        Pass
        {
            Name "DepthNormals" Tags { "LightMode" = "DepthNormals" }
            ZWrite On
            HLSLPROGRAM
            #pragma vertex NPVertex
            #pragma fragment NPDepthNormals
            #pragma multi_compile_fragment _ _GBUFFER_NORMALS_OCT
            #include "NPSurface.hlsl"
            ENDHLSL
        }
    }
    FallBack Off
}
