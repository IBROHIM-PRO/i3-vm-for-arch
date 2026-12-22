//! scale=1 fps=24
// A calm flight through the stars.
vec3 scene(vec2 p) {
    vec2 u = (p - R * .5) / R.y;
    vec3 c = BG0H;
    float px = 1. / R.y;
    for (int i = 0; i < 7; i++) {
        float depth = fract(float(i) / 7. + T * .022);
        float size = mix(26., 1.2, depth);
        float fade = smoothstep(0., .35, depth) * smoothstep(1., .85, depth);
        vec2 q = u * size + float(i) * 31.7, id = floor(q);
        float r = hash(id);
        if (r < .72) continue;
        vec2 at = .2 + .6 * vec2(hash(id + 5.), hash(id + 9.));
        float d = length(fract(q) - at) / size;            // screen distance
        float radius = px * mix(.8, 2.6, depth) * (.6 + r);
        vec3 tint = r > .97 ? BLUE : r > .94 ? ORANGE : FG;
        c += tint * smoothstep(radius + px, radius - px * .5, d) * fade * .9;
    }
    return c;
}
