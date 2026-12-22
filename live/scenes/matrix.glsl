//! fps=20
// Falling code. Glyphs come from a 8x8 atlas made by live-wallpaper.py.
float glyph(vec2 cell, vec2 uv, float seed) {
    // every glyph changes now and then, each at its own moment
    float turn = floor(T * .6 + hash(cell + seed) * 40.);
    float n = floor(hash(cell + seed + turn * 7.3) * 64.);
    uv = clamp(uv, .02, .98);
    return texture(G, (vec2(mod(n, 8.), floor(n / 8.)) + uv) / 8.).r;
}

vec3 rain(vec2 p, float rows, float seed, float power) {
    float h = floor(R.y / rows);
    vec2 size = vec2(floor(h * .62), h), cell = floor(p / size), uv = fract(p / size);
    float r = hash(vec2(cell.x, seed));
    float speed = mix(5., 15., hash(vec2(cell.x, seed + 3.)));
    float len = mix(10., 34., r);
    float total = rows + len + 30. * hash(vec2(cell.x, seed + 5.));
    float run = T * speed + hash(vec2(cell.x, seed + 9.)) * total * 20.;
    // about a quarter of the columns rests in every round
    if (hash(vec2(cell.x, seed + floor(run / total))) < .25) return vec3(0);
    float behind = floor(mod(run, total)) - cell.y;
    if (behind < 0. || behind > len) return vec3(0);
    float tail = pow(1. - behind / len, 1.4);
    vec3 colour = behind < 1. ? mix(GREEN, FG, .85) : GREEN * tail * .75;
    return colour * glyph(cell, uv, seed) * power;
}

vec3 scene(vec2 p) {
    vec3 c = BG0H * .8;
    c += rain(p, 96., 40., .28);
    c += rain(p + 7., 58., 10., .85);
    return c;
}
