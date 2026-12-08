import kitty_custom_shader_types;

// 2D Hash Function
float2 hash(float2 p) {
    p = float2(dot(p, float2(127.1, 311.7)), dot(p, float2(269.5, 183.3)));
    return -1.0 + 2.0 * fract(sin(p) * 43758.5453123);
}

// 2D Perlin / Gradient Noise
float noise(float2 p) {
    float2 i = floor(p);
    float2 f = fract(p);
    float2 u = f * f * (3.0 - 2.0 * f);

    return lerp(lerp(dot(hash(i + float2(0.0, 0.0)), f - float2(0.0, 0.0)),
                   dot(hash(i + float2(1.0, 0.0)), f - float2(1.0, 0.0)), u.x),
               lerp(dot(hash(i + float2(0.0, 1.0)), f - float2(0.0, 1.0)),
                   dot(hash(i + float2(1.0, 1.0)), f - float2(1.0, 1.0)), u.x), u.y);
}

// Fractional Brownian Motion (fBm)
float fbm(float2 p) {
    float v = 0.0;
    float a = 0.5;
    float2x2 rot = float2x2(0.8, 0.6, -0.6, 0.8);
    for (int i = 0; i < 5; i++) {
        v += a * noise(p);
        p = mul(rot, p) * 2.0;
        a *= 0.5;
    }
    return v;
}

// Multi-Tiered Domain Warping
float map(float2 p, float time) {
    float t = time * 0.05; 
    
    float2 q = float2(
        fbm(p + float2(t * 0.5, t * 0.3)),
        fbm(p + float2(1.7, 9.2) - float2(t * 0.4, t * 0.2))
    );
    
    float2 r = float2(
        fbm(p + 1.5 * q + float2(1.7, 9.2) + float2(t * 0.3, -t * 0.5)),
        fbm(p + 1.5 * q + float2(8.3, 2.8) + float2(-t * 0.2, t * 0.4))
    );
    
    return fbm(p + 1.5 * r);
}

// Extremely muted, dark Cosine Color Palette
float3 palette(float t) {
    float3 a = float3(0.08, 0.08, 0.12); // Deep midnight blue base
    float3 b = float3(0.05, 0.05, 0.08); // Soft waves
    float3 c = float3(1.0, 1.0, 1.0);
    float3 d = float3(0.0, 0.33, 0.67);
    return a + b * cos(6.28318 * (c * t + d));
}

public float4 fragment_main(float4 color, KittyTextures t, KittyCustomShaderData data) {
    float2 uv = t.pos;
    float aspectRatio = float(data.viewport_size_pixels.x) / float(data.viewport_size_pixels.y);
    
    // Compute gradient of the interaction density to get a 2D smear vector
    float2 texel = 1.0 / float2(data.viewport_size_pixels);
    float dL = t.persist.Sample(uv - float2(texel.x, 0.0)).x;
    float dR = t.persist.Sample(uv + float2(texel.x, 0.0)).x;
    float dT = t.persist.Sample(uv + float2(0.0, texel.y)).x;
    float dB = t.persist.Sample(uv - float2(0.0, texel.y)).x;
    
    // MASSIVELY increased the smear multiplier (was 5.0, now 30.0)
    float2 smear = float2(dR - dL, dT - dB) * 30.0; 

    // Base coordinate space 
    float2 p = (uv - 0.5) * float2(aspectRatio, 1.0) * 3.0;

    // Apply the powerful cursor smear to the domain
    p -= smear; 

    float h = map(p, data.timestamp);

    float2 e = float2(0.003, 0.0);
    float2 grad = float2(
        map(p + e.xy, data.timestamp) - map(p - e.xy, data.timestamp),
        map(p + e.yx, data.timestamp) - map(p - e.yx, data.timestamp)
    ) / (2.0 * e.x);

    float3 N = normalize(float3(-grad * 0.2, 1.0));
    float3 L = normalize(float3(0.5, 0.75, 1.0));
    float3 V = float3(0.0, 0.0, 1.0);
    float3 H = normalize(L + V);

    float diff = max(dot(N, L), 0.0);
    float spec = pow(max(dot(N, H), 0.0), 32.0);

    float3 col = palette(h + length(grad) * 0.08);
    
    // Apply surface lighting and soft glossy reflection
    col = col * (0.3 + 0.7 * diff) + float3(0.05, 0.08, 0.12) * spec * 0.5;

    col = smoothstep(0.0, 1.0, col);
    col = pow(col, float3(0.9, 0.9, 0.9));

    float distance = length(color.rgb - data.background.rgb);
    
    if (distance < 0.01) {
        return float4(col, color.a);
    } else {
        float mix_factor = smoothstep(0.0, 0.15, distance);
        return float4(lerp(col, color.rgb, mix_factor), color.a);
    }
}
