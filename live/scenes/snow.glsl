//! scale=2 smooth fps=24
// Snowfall in front of quiet mountains.
float ridge(float x, float k) { return fbm(vec2(x * (1.3 + k * .6) + k * 13., k)); }

vec3 scene(vec2 p) {
    vec2 u = p / R.y;
    vec3 c = mix(BG0H, mix(BG1, BLUE, .22), smoothstep(0., .85, u.y));
    for (int i = 0; i < 3; i++) {
        float k = float(i), top = .52 + k * .13 - .30 * (ridge(u.x, k) - .35);
        vec3 wall = mix(mix(BG1, BLUE, .16), BG0H, .25 + k * .33);
        // snow on the upper slopes
        float cap = smoothstep(.05, .0, u.y - top - .05 * noise(vec2(u.x * 26., k)));
        wall = mix(wall, FG4, cap * (.30 - k * .09));
        c = mix(c, wall, smoothstep(top - .0015, top + .0015, u.y));
    }
    for (int i = 0; i < 5; i++) {
        float k = float(i), size = 24. - k * 3.6;
        vec2 q = u * size + vec2(sin(T * .3 + k * 2.) * .5 + k * 5.3 + T * .12, -T * (1.15 - k * .06));
        vec2 id = floor(q);
        float r = hash(id + k * 37.);
        vec2 at = vec2(.5) + .32 * vec2(sin(T * .7 + r * 40.), cos(r * 90.));
        float radius = mix(.05, .10, fract(r * 7.));
        c += FG * smoothstep(radius, radius * .3, length(fract(q) - at)) * step(.68, r) * (.25 + k * .09);
    }
    return c;
}
