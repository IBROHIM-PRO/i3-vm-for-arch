//! scale=2 smooth fps=24
// A striped sun over an endless grid.
vec3 scene(vec2 p) {
    vec2 u = vec2((p.x - R.x * .5) / R.y, p.y / R.y);
    const float H = .62;
    vec3 c;
    if (u.y < H) {
        c = mix(BG0H, mix(BG0H, PURPLE, .38), pow(u.y / H, 2.5));
        vec2 g = floor(p / 3.);
        float s = hash(g);
        if (s > .9975 && u.y < .45) c += FG * (.25 + .35 * sin(T * 1.5 + s * 5e4)) * step(length(fract(p / 3.) - .5), .5);
        vec2 q = u - vec2(0, .40);
        float d = length(q);
        c += ORANGE * .22 * exp(-max(d - .2, 0.) * 9.);
        float y = (q.y + .2) / .4;                     // 0 top, 1 bottom
        float stripe = fract(y * 9. - T * .25);
        float cut = smoothstep(.0, .06, stripe - (y - .42) * .85);
        if (y < .42) cut = 1.;
        c = mix(c, mix(YELLOW, RED, clamp(y * 1.15, 0., 1.)), smoothstep(.202, .198, d) * cut * .92);
        float hills = H - .025 - .085 * noise(vec2(u.x * 5. + 20., 1.)) * smoothstep(.05, .6, abs(u.x));
        c = mix(c, mix(BG0H, PURPLE, .16), smoothstep(hills - .002, hills + .002, u.y));
    } else {
        float z = .12 / (u.y - H + .004);
        vec2 g = vec2(u.x * z * 6., z * 3. + T * .8);
        vec2 px = max(fwidth(g), 1e-4), d = abs(fract(g - .5) - .5);
        vec2 line = 1. - smoothstep(px * .6, px * 1.8, d);
        float fade = smoothstep(16., 1., z);
        c = mix(BG0H, BG0H + PURPLE * .10, fade);
        c += mix(PURPLE, AQUA, .25) * max(line.x, line.y) * fade * .7;
        c += PURPLE * .35 * exp(-(u.y - H) * 45.);
    }
    return c;
}
