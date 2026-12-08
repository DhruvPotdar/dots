import kitty_custom_shader_types;

static const float pressureDissipation = 0.8;

public float4 fragment_main(float4 color, KittyTextures t, KittyCustomShaderData d) {
    float2 uv = t.pos;
    float2 texelSize = 1.0 / float2(d.viewport_size_pixels);
    
    float4 state = t.b.Sample(uv);
    float pL = t.b.Sample(uv - float2(texelSize.x, 0.0)).z;
    float pR = t.b.Sample(uv + float2(texelSize.x, 0.0)).z;
    float pT = t.b.Sample(uv + float2(0.0, texelSize.y)).z;
    float pB = t.b.Sample(uv - float2(0.0, texelSize.y)).z;
    float div = state.w;
    
    float pC = (pL + pR + pT + pB - div) * 0.25;
    
    return float4(state.x, state.y, pC * pressureDissipation, div);
}
