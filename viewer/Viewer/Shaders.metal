#include <metal_stdlib>
using namespace metal;

// Low-poly models with glowing outlines and ambient occlusion baked into the corners.
//
// The outline costs no extra geometry: every corner carries a barycentric coordinate, and the fragment's distance
// to an edge in pixels is bary / fwidth(bary). Edges that shouldn't glow get +HIDDEN on their component (the
// exporter's glow mask decides), which pushes them thousands of pixels away. Flat faces, one normal a triangle.

struct Vertex {
    float4 position;   // xyz, w = ambient occlusion at this corner (1 = open)
    float4 normal;     // xyz
    float4 bary;       // xyz
};

struct FrameUniforms {
    float4x4 viewProj;
    float4 viewDir;    // xyz: from the camera towards the scene
    float4 lightDir;   // xyz: towards the light
    float4 params;     // x outline half-width (px), y look (0 neon, 1 solid), z floor height, w floor size
    float4 floorInfo;  // xy floor centre (x, z), z grid step, w unused
    float4 background; // rgb: the clear colour (linear), so the deck is invisible but for its grid
};

struct DrawUniforms {
    float4x4 model;
    float4 color;      // rgb, a = 1 for light (glow) parts
};

struct SolidOut {
    float4 position [[position]];
    float3 normal;
    float3 bary;
    float ao;
};

vertex SolidOut solid_vertex(uint vid [[vertex_id]],
                             const device Vertex* vertices [[buffer(0)]],
                             constant FrameUniforms& u [[buffer(1)]],
                             constant DrawUniforms& d [[buffer(2)]]) {
    Vertex v = vertices[vid];
    SolidOut o;
    o.position = u.viewProj * (d.model * float4(v.position.xyz, 1.0));
    o.normal = (d.model * float4(v.normal.xyz, 0.0)).xyz;
    o.bary = v.bary.xyz;
    o.ao = v.position.w;
    return o;
}

/// 1 on a line `w` pixels from its centre, anti-aliased over a pixel.
static float lineMask(float dist, float w) {
    return saturate(w + 0.5 - dist);
}

fragment float4 solid_fragment(SolidOut in [[stage_in]],
                               constant FrameUniforms& u [[buffer(1)]],
                               constant DrawUniforms& d [[buffer(2)]]) {
    float3 V = -u.viewDir.xyz;
    float3 N = normalize(in.normal);
    if (dot(N, V) < 0.0) N = -N;
    float3 L = u.lightDir.xyz;

    float3 fw = max(fwidth(in.bary), float3(1e-6));
    float3 px = in.bary / fw;
    float dist = min(px.x, min(px.y, px.z));
    float w = u.params.x;
    float edge = lineMask(dist, w);
    float halo = exp(-dist / (w * 6.0));

    float3 c = d.color.rgb;
    float ndl = saturate(dot(N, L));
    float fres = pow(1.0 - saturate(dot(N, V)), 3.0);
    float sky = 0.5 + 0.5 * N.y;
    float ao = 0.25 + 0.75 * saturate(in.ao);   // even a deep crease keeps a quarter of its light

    if (d.color.a > 0.5) {
        // Light: filled with its colour, a hot outline.
        float3 col = c * (1.1 + 0.4 * fres) + c * edge * 0.8;
        return float4(col, 1.0);
    }

    // Neon: dark glass faces that only pick up a hint of the object's colour, bright outlines.
    float3 glass = float3(0.012, 0.016, 0.026) * (0.35 + 1.4 * ndl) + c * (0.03 + 0.08 * fres);
    glass *= ao;
    float3 neon = glass + c * 1.6 * (edge + halo * 0.05);

    // Solid: flat-shaded faces in the object's own colour, the outline a lighter shade of the face.
    // Colours are evened out by luminance so pale ones (cyan, green) don't turn pastel beside deep ones.
    float lum = dot(c, float3(0.2126, 0.7152, 0.0722));
    float3 albedo = c * (0.45 / max(lum, 0.2));
    float shade = 0.18 + 0.6 * ndl + 0.22 * sky;
    float3 painted = albedo * (0.32 * shade + 0.06 * fres) * ao;
    float3 solid = mix(painted, painted * 1.9 + c * 0.08, edge * 0.85);

    return float4(mix(neon, solid, u.params.y), 1.0);
}

// The floor: a deck in the background's colour with a faint grid, fading out with distance and where its cells get
// too small to read. It is drawn first and writes depth, so whatever the model has below it (a hatch's shaft) stays
// hidden, as it would under a game's deck.

struct FloorOut {
    float4 position [[position]];
    float2 xz;
};

vertex FloorOut floor_vertex(uint vid [[vertex_id]], constant FrameUniforms& u [[buffer(1)]]) {
    float2 corner = float2((vid & 1) ? 1.0 : -1.0, (vid & 2) ? 1.0 : -1.0);
    float2 xz = u.floorInfo.xy + corner * u.params.w;
    FloorOut o;
    o.position = u.viewProj * float4(xz.x, u.params.z, xz.y, 1.0);
    o.xz = xz;
    return o;
}

fragment float4 floor_fragment(FloorOut in [[stage_in]], constant FrameUniforms& u [[buffer(1)]]) {
    float step = u.floorInfo.z;
    float2 g = in.xz / step;
    float2 fw = max(fwidth(g), float2(1e-5));
    float2 dist = abs(fract(g + 0.5) - 0.5) / fw;
    float line = saturate(0.75 - min(dist.x, dist.y));
    float2 gm = g / 4.0;
    float2 fwm = max(fwidth(gm), float2(1e-5));
    float2 distM = abs(fract(gm + 0.5) - 0.5) / fwm;
    float major = saturate(1.0 - min(distM.x, distM.y));
    float readable = saturate(1.0 - max(fw.x, fw.y) * 6.0);      // cells under ~6 px fade away
    float r = length(in.xz - u.floorInfo.xy) / u.params.w;
    float fade = saturate(1.0 - r * r) * readable;
    float a = (line * 0.18 + major * 0.32) * fade;
    return float4(u.background.rgb + float3(0.35, 0.5, 0.75) * a, 1.0);
}
