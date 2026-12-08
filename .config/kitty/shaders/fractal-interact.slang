import kitty_custom_shader_types;

public float4 fragment_main(float4 color, KittyTextures t, KittyCustomShaderData d) {
    float2 uv = t.pos;
    float aspectRatio = float(d.viewport_size_pixels.x) / float(d.viewport_size_pixels.y);
    float2 texel = 1.0 / float2(d.viewport_size_pixels);
    
    // Read current height and previous height from memory
    float current = t.persist.Sample(uv).x;
    float prev = t.persist.Sample(uv).y;
    
    // Sample immediate neighbors for the Laplacian
    float L = t.persist.Sample(uv - float2(texel.x, 0.0)).x;
    float R = t.persist.Sample(uv + float2(texel.x, 0.0)).x;
    float T = t.persist.Sample(uv + float2(0.0, texel.y)).x;
    float B = t.persist.Sample(uv - float2(0.0, texel.y)).x;
    
    // Compute the 2D Laplacian (spatial derivative)
    float laplacian = (L + R + T + B - 4.0 * current);
    
    // Physics: 2D Wave Equation (verlet integration)
    // 0.45 is the wave speed squared; must be < 0.5 for stability
    float new_h = 2.0 * current - prev + 0.45 * laplacian;
    
    // Damping so the ripples slowly calm down
    new_h *= 0.97;
    
    // Cursor interaction (injecting energy into the wave pool)
    if (d.cursor_trail_state > 0.0 || d.cursor_trail_edge.x > 0.0) {
        float2 cursor_center = float2((d.cursor_trail_edge.x + d.cursor_trail_edge.y) * 0.5, (d.cursor_trail_edge.z + d.cursor_trail_edge.w) * 0.5);
        float2 prev_cursor_center = float2((d.cursor_trail_prev_edge.x + d.cursor_trail_prev_edge.y) * 0.5, (d.cursor_trail_prev_edge.z + d.cursor_trail_prev_edge.w) * 0.5);
        
        float2 p = uv - cursor_center;
        p.x *= aspectRatio;
        
        float splat = exp(-dot(p, p) / 0.0002); // Tighter radius for crisp ripples
        
        // Only inject if it's moving, creating a trailing wake
        if (length(cursor_center - prev_cursor_center) > 0.0001) {
            new_h -= splat * 0.2; // Subtracting creates a nice physical "dip"
        }
    }
    
    // Mouse interaction for testing
    float2 m = d.mouse_pos.xy;
    if (m.x >= 0.0 && m.x <= 1.0 && m.y >= 0.0 && m.y <= 1.0) {
        if (d.mouse_button_pressed.x > 0.0) {
            float2 p = uv - m;
            p.x *= aspectRatio;
            float splat = exp(-dot(p, p) / 0.0002);
            new_h -= splat * 0.5;
        }
    }
    
    // X is the new height, Y is the old height (which becomes 'prev' next frame)
    return float4(new_h, current, 0.0, 1.0);
}
