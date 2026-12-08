#language slang 2026
import kitty_custom_shader_types;

public float4 fragment_main(float4 color, KittyTextures t, KittyCustomShaderData d) {
    float2 uv = t.pos;
    float2 texelSize = 1.0 / max(float2(d.viewport_size_pixels), float2(1.0));
    float dt = 0.016; 
    
    // Read previous state
    float4 currentState = t.persist.Sample(uv);
    float2 vel = currentState.xy;
    float p = currentState.z;
    float dye = currentState.w;
    
    // 1. ADVECTION (MacCormack or semi-Lagrangian)
    float2 advected_uv = uv - vel * dt;
    float4 advState = t.persist.Sample(advected_uv);
    float2 adv_vel = advState.xy;
    float adv_dye = advState.w;
    
    // 2. MOUSE INPUT (Splat)
    float2 mouse = d.mouse_pos.xy;
    float2 mouse_prev = d.mouse_pos.zw;
    if (mouse.x >= 0.0 && mouse.x <= 1.0 && mouse.y >= 0.0 && mouse.y <= 1.0) {
        float2 mouse_vel = mouse - mouse_prev;
        if (length(mouse_vel) > 0.0) {
            float aspect = float(d.viewport_size_pixels.x) / max(float(d.viewport_size_pixels.y), 1.0);
            float2 uv_aspect = uv * float2(aspect, 1.0);
            float2 mouse_aspect = mouse * float2(aspect, 1.0);
            
            float dist = distance(uv_aspect, mouse_aspect);
            float radius = 0.02; // Splat radius
            if (dist < radius * 3.0) {
                float influence = exp(-dot(uv_aspect - mouse_aspect, uv_aspect - mouse_aspect) / radius);
                // Add velocity and dye
                adv_vel += mouse_vel * influence * 8000.0 * dt; 
                adv_dye = max(adv_dye, influence * 1.5);
            }
        }
    }
    
    // 3. VORTICITY CONFINEMENT
    // We compute curl at neighbors (using previously advected/current velocities)
    float2 vL = t.persist.Sample(uv - float2(texelSize.x, 0.0)).xy;
    float2 vR = t.persist.Sample(uv + float2(texelSize.x, 0.0)).xy;
    float2 vB = t.persist.Sample(uv - float2(0.0, texelSize.y)).xy;
    float2 vT = t.persist.Sample(uv + float2(0.0, texelSize.y)).xy;
    
    float curlC = (vR.y - vL.y - vT.x + vB.x) * 0.5;
    
    // To get the vorticity force, we need the gradient of the absolute curl
    float curlL = (t.persist.Sample(uv - float2(texelSize.x * 2.0, 0.0)).xy.y - t.persist.Sample(uv).xy.y - t.persist.Sample(uv - float2(texelSize.x, texelSize.y)).xy.x + t.persist.Sample(uv - float2(texelSize.x, -texelSize.y)).xy.x) * 0.5;
    float curlR = (t.persist.Sample(uv + float2(texelSize.x * 2.0, 0.0)).xy.y - t.persist.Sample(uv).xy.y - t.persist.Sample(uv + float2(texelSize.x, texelSize.y)).xy.x + t.persist.Sample(uv + float2(texelSize.x, -texelSize.y)).xy.x) * 0.5;
    float curlB = (t.persist.Sample(uv + float2(texelSize.x, -texelSize.y)).xy.y - t.persist.Sample(uv - float2(texelSize.x, texelSize.y)).xy.y - t.persist.Sample(uv).xy.x + t.persist.Sample(uv - float2(0.0, texelSize.y * 2.0)).xy.x) * 0.5;
    float curlT = (t.persist.Sample(uv + float2(texelSize.x, texelSize.y)).xy.y - t.persist.Sample(uv - float2(texelSize.x, -texelSize.y)).xy.y - t.persist.Sample(uv + float2(0.0, texelSize.y * 2.0)).xy.x + t.persist.Sample(uv).xy.x) * 0.5;

    // Approximate curl using just neighboring raw velocities as a simplified version
    // since taking neighbors of neighbors in 1 pass is expensive.
    float cL = t.persist.Sample(uv - float2(texelSize.x, 0.0)).xy.y - t.persist.Sample(uv - float2(texelSize.x, 0.0)).xy.x; // hack approximation
    // Let's use the actual Dobryakov approximation:
    float absT = abs(vT.y - vL.y - t.persist.Sample(uv+float2(0.0, texelSize.y*2.0)).x + vB.x); // Too complex for single pass without extra buffers.
    
    // Simpler vorticity: use center curl and neighbor curl computed simply
    float cL2 = (t.persist.Sample(uv - float2(texelSize.x, 0)).y - t.persist.Sample(uv - float2(texelSize.x*2.0, 0)).y - t.persist.Sample(uv - float2(texelSize.x, -texelSize.y)).x + t.persist.Sample(uv - float2(texelSize.x, texelSize.y)).x)*0.5;
    float cR2 = (t.persist.Sample(uv + float2(texelSize.x*2.0, 0)).y - t.persist.Sample(uv + float2(texelSize.x, 0)).y - t.persist.Sample(uv + float2(texelSize.x, -texelSize.y)).x + t.persist.Sample(uv + float2(texelSize.x, texelSize.y)).x)*0.5;
    float cB2 = (t.persist.Sample(uv + float2(texelSize.x, -texelSize.y)).y - t.persist.Sample(uv - float2(texelSize.x, -texelSize.y)).y - t.persist.Sample(uv).x + t.persist.Sample(uv - float2(0, texelSize.y*2.0)).x)*0.5;
    float cT2 = (t.persist.Sample(uv + float2(texelSize.x, texelSize.y)).y - t.persist.Sample(uv - float2(texelSize.x, texelSize.y)).y - t.persist.Sample(uv + float2(0, texelSize.y*2.0)).x + t.persist.Sample(uv).x)*0.5;

    float2 force = 0.5 * float2(abs(cT2) - abs(cB2), abs(cR2) - abs(cL2));
    force = force / (length(force) + 0.0001);
    force *= 25.0 * curlC;
    force.y *= -1.0;
    adv_vel += force * dt;

    // 4. DIVERGENCE
    float div = 0.5 * (vR.x - vL.x + vT.y - vB.y);
    
    // 5. PRESSURE (1 Iteration of Jacobi)
    float pL = t.persist.Sample(uv - float2(texelSize.x, 0.0)).z;
    float pR = t.persist.Sample(uv + float2(texelSize.x, 0.0)).z;
    float pB = t.persist.Sample(uv - float2(0.0, texelSize.y)).z;
    float pT = t.persist.Sample(uv + float2(0.0, texelSize.y)).z;
    float new_p = (pL + pR + pB + pT - div) * 0.25;
    
    // 6. GRADIENT SUBTRACT
    adv_vel -= 0.5 * float2(pR - pL, pT - pB);
    
    // BOUNDARIES
    if (uv.x <= texelSize.x || uv.x >= 1.0 - texelSize.x) adv_vel.x = 0.0;
    if (uv.y <= texelSize.y || uv.y >= 1.0 - texelSize.y) adv_vel.y = 0.0;
    
    // DISSIPATION
    adv_vel *= 0.98; // velocity dissipation
    adv_dye *= 0.98; // dye dissipation
    
    return float4(adv_vel, new_p, clamp(adv_dye, 0.0, 1.0));
}
