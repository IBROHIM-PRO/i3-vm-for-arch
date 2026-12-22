//! scale=4 smooth fps=20
// Slow curtains of light.
vec3 scene(vec2 p) {
    vec2 u = p / R.y;
    vec3 c = mix(BG0H, BG0, u.y);
    for (int i = 0; i < 3; i++) {
        float k = float(i);
        float x = u.x * (1.1 + k * .35) + k * 7.;
        float base = .62 - k * .13 + .22 * (fbm(vec2(x * 1.3 - T * .025, T * .03 + k * 3.)) - .5) * 2.;
        float d = base - u.y;                           // above the lower edge
        float rays = .45 + .55 * noise(vec2(x * 14. + T * .12 * (k + 1.), T * .15 + k));
        float light = smoothstep(-.025, .02, d) * exp(-max(d, 0.) * mix(7., 3.5, rays)) * rays;
        vec3 low = i == 0 ? GREEN : i == 1 ? AQUA : BLUE, high = i == 0 ? BLUE : PURPLE;
        c += mix(low, high, clamp(d * 3., 0., 1.)) * light * .38;
    }
    return c;
}
