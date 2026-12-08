import kitty_custom_shader_types;

public float4 fragment_main(float4 color, KittyTextures t, KittyCustomShaderData d) {
    float2 uv = t.pos;
    float2 texelSize = 1.0 / float2(d.viewport_size_pixels);
    
    // Ignore the data storage pixel
    if (uv.x < 1.5 * texelSize.x && uv.y < 1.5 * texelSize.y) {
        return float4(0.0);
    }
    
    float2 vel = t.a.Sample(uv).xy;
    
    float vL = t.a.Sample(uv - float2(texelSize.x, 0.0)).x;
    float vR = t.a.Sample(uv + float2(texelSize.x, 0.0)).x;
    float vT = t.a.Sample(uv + float2(0.0, texelSize.y)).y;
    float vB = t.a.Sample(uv - float2(0.0, texelSize.y)).y;
    
    // Boundary conditions
    if (uv.x - texelSize.x < 0.0) vL = -vel.x;
    if (uv.x + texelSize.x > 1.0) vR = -vel.x;
    if (uv.y + texelSize.y > 1.0) vT = -vel.y;
    if (uv.y - texelSize.y < 0.0) vB = -vel.y;
    
    float div = 0.5 * (vR - vL + vT - vB);
    
    return float4(vel, 0.0, div); // X=VelX, Y=VelY, Z=Pressure, W=Divergence
}
