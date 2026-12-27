#ifndef NP_SURFACE_INCLUDED
#define NP_SURFACE_INCLUDED
// Cœur du shader « NP/Surface » : textures PBR répétées en mètres (UV0 ou projection monde),
// masque baké sur UV1 (R occlusion, G arêtes usées, B creux sales) et usure ajoutée en code.
// _NP_TEAM : personnage, tout est peint dans son atlas ; le masque donne les zones d'équipe (R uniforme, G écusson).
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

TEXTURE2D(_BaseMap);   SAMPLER(sampler_BaseMap);
TEXTURE2D(_BumpMap);   SAMPLER(sampler_BumpMap);
TEXTURE2D(_OrmMap);    SAMPLER(sampler_OrmMap);
TEXTURE2D(_MaskMap);   SAMPLER(sampler_MaskMap);

CBUFFER_START(UnityPerMaterial)
    float4 _BaseColor, _EmissionColor, _WearColor, _PatchColor;
    float _Gain, _TileSize, _WorldUV, _BumpScale, _Smoothness, _Metallic, _Cutoff;
    float _WearAmount, _GrimeAmount, _RoomGrime, _RoomHeight, _SweepSpeed;
CBUFFER_END

struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float4 tangentOS : TANGENT; float2 uv : TEXCOORD0; float2 uv1 : TEXCOORD1; UNITY_VERTEX_INPUT_INSTANCE_ID };
struct Varyings
{
    float4 positionCS : SV_POSITION; float4 uv : TEXCOORD0; float3 positionWS : TEXCOORD1; float3 normalWS : TEXCOORD2; float4 tangentWS : TEXCOORD3; float fog : TEXCOORD4;
    UNITY_VERTEX_INPUT_INSTANCE_ID UNITY_VERTEX_OUTPUT_STEREO
};

Varyings NPVertex(Attributes v)
{
    Varyings o = (Varyings)0;
    UNITY_SETUP_INSTANCE_ID(v); UNITY_TRANSFER_INSTANCE_ID(v, o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
    VertexNormalInputs n = GetVertexNormalInputs(v.normalOS, v.tangentOS);
    o.positionWS = TransformObjectToWorld(v.positionOS.xyz);
    o.positionCS = TransformWorldToHClip(o.positionWS);
    o.normalWS = n.normalWS;
    o.tangentWS = float4(n.tangentWS, v.tangentOS.w * GetOddNegativeScale());
    o.uv = float4(v.uv, v.uv1);
    o.fog = ComputeFogFactor(o.positionCS.z);
    return o;
}

// ---------- Bruit ----------
float NPHash(float3 p) { p = frac(p * .1031); p += dot(p, p.zyx + 31.32); return frac((p.x + p.y) * p.z); }
float NPNoise(float3 p)
{
    float3 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
    return lerp(lerp(lerp(NPHash(i), NPHash(i + float3(1,0,0)), f.x), lerp(NPHash(i + float3(0,1,0)), NPHash(i + float3(1,1,0)), f.x), f.y),
                lerp(lerp(NPHash(i + float3(0,0,1)), NPHash(i + float3(1,0,1)), f.x), lerp(NPHash(i + float3(0,1,1)), NPHash(i + 1), f.x), f.y), f.z);
}

// UV et repère tangent : du modèle, ou projetés selon l'axe dominant (murs, sols, boîtes étirées).
void NPFrame(Varyings i, float3 N, out float2 uv, out float3 T, out float3 B)
{
    float3 a = abs(N);
    float2 wuv; float3 wt, wb = float3(0, 1, 0);
    if (a.y > a.x && a.y > a.z) { wuv = i.positionWS.xz; wt = float3(1, 0, 0); wb = float3(0, 0, 1); }
    else if (a.x > a.z)         { wuv = i.positionWS.zy; wt = float3(0, 0, 1); }
    else                        { wuv = i.positionWS.xy; wt = float3(1, 0, 0); }
    bool w = _WorldUV > .5;
    uv = (w ? wuv : i.uv.xy) / _TileSize;
    T = w ? wt : i.tangentWS.xyz;
    B = w ? wb : i.tangentWS.w * cross(N, i.tangentWS.xyz);
}

float3 NPNormal(float2 uv, float3 N, float3 T, float3 B)
{
    float3 t = UnpackNormalScale(SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, uv), _BumpScale);
    return normalize(t.x * T + t.y * B + t.z * N);
}

void NPClip(float2 uv)
{
#if defined(_ALPHATEST_ON)
    clip(SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, uv).a - _Cutoff);
#endif
}

half4 NPForward(Varyings i, bool front : SV_IsFrontFace) : SV_Target
{
    UNITY_SETUP_INSTANCE_ID(i); UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
    float3 N = normalize(i.normalWS) * (front ? 1 : -1);
    float2 uv; float3 T, B; NPFrame(i, N, uv, T, B);
    float4 tex = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, uv);
    float3 orm = SAMPLE_TEXTURE2D(_OrmMap, sampler_OrmMap, uv).rgb;
    float3 mask = SAMPLE_TEXTURE2D(_MaskMap, sampler_MaskMap, i.uv.zw).rgb;
    float3 P = i.positionWS;

    SurfaceData s = (SurfaceData)0;
    s.alpha = 1; s.normalTS = float3(0, 0, 1);
    s.metallic = saturate(orm.b * _Metallic); s.smoothness = saturate((1 - orm.g) * _Smoothness); s.occlusion = orm.r * mask.r;

#if defined(_NP_SCREEN)
    // Écran CRT : verre sombre ; l'image (niveaux de gris) prend la couleur d'état du poste.
    float2 q = i.uv.xy, c = q * 2 - 1;
    float img = tex.r;
    float scan = .82 + .18 * sin(q.y * 900);
    float edge = saturate(1.15 - dot(c * c, c * c) * .55);
    float light = img * 1.25 + .05;
    if (_SweepSpeed > 0) // balayage radar avec rémanence
    {
        float ang = frac((atan2(c.x, c.y) / 6.2831853) - _Time.y * _SweepSpeed);
        float trail = pow(ang, 7) * step(dot(c, c), .85);
        light = light * (.55 + .6 * trail) + trail * .32;
    }
    s.albedo = _BaseColor.rgb * .25; s.metallic = 0; s.smoothness = .92;
    s.emission = _EmissionColor.rgb * light * scan * edge * (.97 + .03 * sin(_Time.y * 47));
    float3 nrm = N;
#elif defined(_NP_TEAM)
    // L'atlas est divisé par deux fois la couleur de référence : on multiplie par deux fois celle de l'équipe.
    // Pas de bruit en position monde ici : il glisserait sur un personnage qui marche.
    s.albedo = tex.rgb * lerp(lerp(1, 2 * _BaseColor.rgb, mask.r), 2 * _PatchColor.rgb, mask.g);
    s.occlusion = orm.r;
    float3 nrm = NPNormal(uv, N, T, B);
#else
    #if defined(_ALPHATEST_ON)
        clip(tex.a - _Cutoff);
        s.albedo = tex.rgb * _BaseColor.rgb * _Gain;
    #else
        s.albedo = lerp(tex.rgb, tex.rgb * _BaseColor.rgb * _Gain, tex.a);
    #endif
    float3 nrm = NPNormal(uv, N, T, B);
    float big = NPNoise(P * 1.3) * .65 + NPNoise(P * 4.7) * .35;          // variation lente : casse la répétition
    float fine = NPNoise(P * 38) * .6 + NPNoise(P * 90) * .4;
    s.albedo *= .86 + .28 * big;
    // Creux sales
    float grime = saturate(mask.b * 1.35 * (.45 + big)) * _GrimeAmount;
    // Murs : salissure au ras du sol, coulures sous le plafond
    if (_RoomGrime > 0)
    {
        float low = saturate(1 - P.y / .5) * (.35 + fine), side = P.x + P.z;
        float drip = smoothstep(.52, .85, NPNoise(float3(side * 5.5, P.y * .35, 3))) * smoothstep(_RoomHeight * .25, _RoomHeight, P.y) * step(abs(N.y), .5);
        grime = saturate(grime + (low * .7 + drip * .75 + smoothstep(.62, .9, big) * .35) * _RoomGrime);
    }
    s.albedo = lerp(s.albedo, s.albedo * float3(.34, .29, .23), grime);
    s.smoothness *= 1 - .55 * grime;
    // Arêtes usées : la peinture part et laisse le métal
    float wear = smoothstep(.42, .62, mask.g * (.35 + fine * .75) * (.6 + big * .9)) * _WearAmount;
    s.albedo = lerp(s.albedo, _WearColor.rgb, wear);
    s.metallic = lerp(s.metallic, _WearColor.a, wear);
    s.smoothness = lerp(s.smoothness, .55, wear);
    s.emission = _EmissionColor.rgb;
#endif

    InputData d = (InputData)0;
    d.positionWS = P; d.positionCS = i.positionCS; d.normalWS = nrm; d.viewDirectionWS = GetWorldSpaceNormalizeViewDir(P);
    d.shadowCoord = TransformWorldToShadowCoord(P); d.fogCoord = i.fog; d.bakedGI = SampleSH(nrm);
    d.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.positionCS); d.shadowMask = half4(1, 1, 1, 1);
    half4 col = UniversalFragmentPBR(d, s);
    col.rgb = MixFog(col.rgb, i.fog);
    return half4(col.rgb, 1);
}

// ---------- Profondeur, normales (pour l'occlusion écran) et ombres ----------
half4 NPDepth(Varyings i) : SV_Target { NPClip(i.uv.xy / _TileSize); return i.positionCS.z; }
half4 NPDepthNormals(Varyings i, bool front : SV_IsFrontFace) : SV_Target
{
    NPClip(i.uv.xy / _TileSize);
    float3 N = normalize(i.normalWS) * (front ? 1 : -1); float2 uv; float3 T, B; NPFrame(i, N, uv, T, B);
    float3 n = NPNormal(uv, N, T, B);
#if defined(_GBUFFER_NORMALS_OCT)
    return half4(PackFloat2To888(saturate(PackNormalOctQuadEncode(n) * .5 + .5)), 0);
#else
    return half4(n, 0);
#endif
}

float3 _LightDirection, _LightPosition;
Varyings NPShadowVertex(Attributes v)
{
    Varyings o = NPVertex(v);
#if defined(_CASTING_PUNCTUAL_LIGHT_SHADOW)
    float3 L = normalize(_LightPosition - o.positionWS);
#else
    float3 L = _LightDirection;
#endif
    o.positionCS = ApplyShadowClamping(TransformWorldToHClip(ApplyShadowBias(o.positionWS, o.normalWS, L)));
    return o;
}
half4 NPShadow(Varyings i) : SV_Target { NPClip(i.uv.xy / _TileSize); return 0; }
#endif
