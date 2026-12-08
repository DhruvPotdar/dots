import kitty_custom_shader_types;

public float4 fragment_main(float4 color, KittyTextures t, KittyCustomShaderData d) {
    float2 uv = t.pos;
    float2 texelSize = 1.0 / float2(d.viewport_size_pixels);
    
    // Ignore the data storage pixel
    if (uv.x < 1.5 * texelSize.x && uv.y < 1.5 * texelSize.y) {
        return float4(0.0);
    }
    
    float pL = t.b.Sample(uv - float2(texelSize.x, 0.0)).z;
    float pR = t.b.Sample(uv + float2(texelSize.x, 0.0)).z;
    float pT = t.b.Sample(uv + float2(0.0, texelSize.y)).z;
    float pB = t.b.Sample(uv - float2(0.0, texelSize.y)).z;
    
    float2 vel = t.b.Sample(uv).xy;
    vel.xy -= 0.5 * float2(pR - pL, pT - pB);
    
    return float4(vel, 0.0, 0.0);
}
