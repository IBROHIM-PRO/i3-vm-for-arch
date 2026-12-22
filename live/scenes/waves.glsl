//! scale=2 smooth fps=20
// Broad layered waves in the colours of the design.
vec3 scene(vec2 p) {
    vec2 u = p / R.y;
    vec3 c = mix(BG0H, BG0, u.y);
    for (int i = 0; i < 6; i++) {
        float k = float(i);
        float y = .34 + k * .115 + .055 * sin(u.x * (2.2 - k * .16) + T * (.10 + k * .022) + k * 1.9)
                + .025 * sin(u.x * (5.1 + k * .3) - T * .16 + k * 4.);
        vec3 tint = i == 0 ? PURPLE : i == 1 ? RED : i == 2 ? ORANGE : i == 3 ? YELLOW : i == 4 ? AQUA : BLUE;
        vec3 wave = mix(BG0H, tint, .34 - k * .02) * (1. - .55 * clamp((u.y - y) * 3., 0., 1.));
        c *= 1. - .30 * exp(-max(y - u.y, 0.) * 45.) * step(u.y, y);   // soft shadow
        c = mix(c, wave, smoothstep(y - .0012, y + .0012, u.y));
    }
    return c;
}
