import kitty_custom_shader_types;

static const float dt = 0.016;
static const float dissipation = 0.98;
static const float splatRadius = 0.0025;

float2 encodeVel(float2 v) { return (v / 10.0) + 0.5; }
float2 decodeVel(float2 v) { return (v - 0.5) * 10.0; }

public float4 fragment_main(float4 color, KittyTextures t, KittyCustomShaderData d) {
    float2 uv = t.pos;
    float2 texelSize = 1.0 / float2(d.viewport_size_pixels);
    float aspectRatio = float(d.viewport_size_pixels.x) / float(d.viewport_size_pixels.y);
    
    if (uv.x < 1.5 * texelSize.x && uv.y < 1.5 * texelSize.y) {
        return float4(d.mouse_pos.x, d.mouse_pos.y, 0.0, 0.0); // Raw mouse pos
    }
    
    // Read the encoded velocity from a
    float2 new_vel = decodeVel(t.a.Sample(uv).xy);
    
    // Advect Dye
    float2 coord = uv - dt * new_vel;
    float4 old_state = t.persist.Sample(coord);
    
    float hue = old_state.z;
    float intensity = old_state.w;
    float splatHue = fract(d.timestamp * 0.1);
    
    float2 m = d.mouse_pos.xy;
    if (m.x >= 0.0 && m.x <= 1.0 && m.y >= 0.0 && m.y <= 1.0) {
        float2 p = uv - m;
        p.x *= aspectRatio;
        float splat = exp(-dot(p, p) / splatRadius);
        
        if (d.mouse_button_pressed.x > 0.0) {
            hue = lerp(hue, splatHue, splat);
            intensity += splat * 1.0; 
        }
    }
    
    intensity *= dissipation;
    
    return float4(encodeVel(new_vel), hue, intensity);
}
