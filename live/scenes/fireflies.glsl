//! scale=2 smooth fps=20
// Fireflies between the trees at dusk.
float trees(vec2 u, float k) {
    float wide = .10 + k * .055, x = u.x + k * 3.7, id = floor(x / wide);
    float r = hash(vec2(id, k)), c = (id + .5 + (r - .5) * .5) * wide;
    float sway = .003 * sin(T * .5 + r * 20.) * (1. - u.y);
    float half_w = (.006 + .010 * r) * (.6 + k * .5) * (.7 + .5 * u.y);
    float trunk = smoothstep(half_w + .002, half_w, abs(x - c + sway + .006 * (noise(vec2(u.y * 5., id)) - .5)));
    return trunk * step(.25, r);
}

vec3 scene(vec2 p) {
    vec2 u = p / R.y;
    vec3 c = mix(BG0H, mix(BG0, GREEN, .20), smoothstep(-.1, .75, u.y));
    float mist = fbm(vec2(u.x * 1.6 + T * .02, u.y * 3.));
    for (int i = 0; i < 3; i++) {
        float k = float(i);
        c = mix(c, mix(mix(BG0, GREEN, .13), BG0H, k * .45), trees(u, k));
        c += mix(BG1, AQUA, .15) * mist * .10 * smoothstep(.3, 1., u.y);
    }
    float ground = .90 - .05 * noise(vec2(u.x * 3., 2.)) - .035 * noise(vec2(u.x * 90., 5.));
    c = mix(c, BG0H * .8, smoothstep(ground, ground + .004, u.y));
    for (int i = 0; i < 26; i++) {
        float k = float(i), a = hash(vec2(k, 1.)), b = hash(vec2(k, 2.));
        vec2 at = vec2(a * R.x / R.y, .35 + .55 * b);
        at += .07 * vec2(sin(T * (.11 + .1 * b) + a * 40.), cos(T * (.13 + .1 * a) + b * 40.));
        float glow = pow(.5 + .5 * sin(T * (.5 + .5 * a) + b * 60.), 3.), d = length(u - at);
        c += YELLOW * glow * (.9 * smoothstep(.0035, .001, d) + .22 * exp(-d * 65.));
    }
    return c;
}
