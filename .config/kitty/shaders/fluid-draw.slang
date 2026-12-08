#language slang 2026
import kitty_custom_shader_types;

public float4 fragment_main(float4 color, KittyTextures t, KittyCustomShaderData d) {
    float4 state = t.persist.Sample(t.pos);
    float dye = state.w;
    
    // Smooth dye appearance
    dye = smoothstep(0.0, 1.0, dye);
    
    // Single color fluid (Cyan/Blue) with high intensity for a neon look
    float3 fluidColor = float3(0.1, 0.8, 1.0) * dye * 1.5;
    
    // Add the fluid glow to the terminal color
    float3 final_rgb = min(color.rgb + fluidColor, float3(1.0));
    
    return float4(final_rgb, color.a);
}
