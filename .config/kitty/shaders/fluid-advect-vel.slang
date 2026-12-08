import kitty_custom_shader_types;

static const float dt = 0.016;
static const float velocityDissipation = 0.98;
static const float splatRadius = 0.0025;
static const float splatForce = 2.0;

// Encoding helpers to safely store signed velocity in unsigned textures
float2 encodeVel(float2 v) { return (v / 10.0) + 0.5; }
float2 decodeVel(float2 v) { return (v - 0.5) * 10.0; }

public float4 fragment_main(float4 color, KittyTextures t, KittyCustomShaderData d) {
    float2 uv = t.pos;
    float2 texelSize = 1.0 / float2(d.viewport_size_pixels);
    float aspectRatio = float(d.viewport_size_pixels.x) / float(d.viewport_size_pixels.y);
    
    if (uv.x < 1.5 * texelSize.x && uv.y < 3.5 * texelSize.y) {
        return float4(encodeVel(float2(0.0, 0.0)), 0.0, 0.0);
    }
    
    // Read velocity from persist and decode it
    float2 vel = decodeVel(t.persist.Sample(uv).xy);
    
    // Advection
    float2 coord = uv - dt * vel;
    float2 adv_vel = decodeVel(t.persist.Sample(coord).xy);
    
    // Splats
    float2 m = d.mouse_pos.xy;
    float2 prev_mouse = t.persist.Sample(float2(0.5 * texelSize.x, 0.5 * texelSize.y)).xy; // Raw stored mouse pos
    float2 mouse_vel = m - prev_mouse;
    
    if (m.x >= 0.0 && m.x <= 1.0 && m.y >= 0.0 && m.y <= 1.0) {
        float2 p = uv - m;
        p.x *= aspectRatio;
        float distSq = dot(p, p);
        float splat = exp(-distSq / splatRadius);
        
        if (d.mouse_button_pressed.x > 0.0) {
            float2 push = (length(mouse_vel) > 0.001) ? mouse_vel : float2(sin(d.timestamp*5.0), cos(d.timestamp*5.0)) * 0.01;
            
            // Hardcode a massive constant push UP if the mouse is totally still, just to guarantee movement!
            if (length(mouse_vel) <= 0.001) { push = float2(0.0, 1.0); }
            
            adv_vel += push * splatForce * splat;
        }
    }
    
    adv_vel *= velocityDissipation;
    
    // Encode back into a format safe for RGBA8 textures
    return float4(encodeVel(adv_vel), 0.0, 0.0);
}
