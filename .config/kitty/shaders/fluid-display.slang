import kitty_custom_shader_types;

// Vaporwave / Synthwave liquid palette
float3 getFluidColor(float t) {
    float3 color1 = float3(0.321, 0.152, 1.0);     // #5227FF
    float3 color2 = float3(1.0, 0.623, 0.988);     // #FF9FFC
    float3 color3 = float3(0.705, 0.592, 0.811);   // #B497CF
    
    float phase = fract(t) * 3.0;
    int idx = int(floor(phase));
    float f = smoothstep(0.0, 1.0, fract(phase)); // Smooth interpolation
    
    if (idx == 0) return lerp(color1, color2, f);
    if (idx == 1) return lerp(color2, color3, f);
    return lerp(color3, color1, f);
}

public float4 fragment_main(float4 color, KittyTextures t, KittyCustomShaderData d) {
    float2 uv = t.pos;
    float2 px = 1.0 / float2(d.viewport_size_pixels);
    
    // Ignore the data storage pixels
    if (uv.x < 1.5 * px.x && uv.y < 3.5 * px.y) {
        return t.backbuffer.Sample(uv);
    }
    
    float4 p_val = t.persist.Sample(uv);
    
    float hue = p_val.z;
    float intensity = p_val.w;
    
    // Map the 0..1 hue value to our custom neon palette
    float3 fluid_color = getFluidColor(hue) * intensity;
    
    // Tone mapping to prevent blow-out
    fluid_color = clamp(fluid_color, 0.0, 1.0);
    
    // Read the current screen
    float4 bg = t.backbuffer.Sample(uv);
    
    // Additive blending onto the background
    float3 final_color = bg.rgb + fluid_color;
    return float4(clamp(final_color, 0.0, 1.0), bg.a);
}
