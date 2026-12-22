//! rows=180 fps=12
// An 8-bit night city that drives past, above dark water.
const float SHORE = 135.;

float dither(vec2 p) { return mod(p.x + p.y, 2.); }

vec3 band(int i) {
    if (i <= 0) return BG0H;
    if (i == 1) return BG0;
    if (i == 2) return mix(BG0, BLUE, .22);
    if (i == 3) return mix(BG0, BLUE, .34);
    if (i == 4) return mix(BG0H, PURPLE, .40);
    if (i == 5) return mix(BG0H, mix(RED, PURPLE, .35), .55);
    return mix(BG0H, RED, .75);
}

vec3 sky(vec2 p) {
    float y = p.y / 16.;
    int i = int(y);
    if (fract(y) > .87 && dither(p) > .5) i++;
    vec3 c = band(i);
    float star = hash(p + 3.);
    if (star > .9965 && p.y < 66.) {
        float blink = hash(p + floor(T * 1.5 + star * 9000.));
        c = blink < .12 ? c : blink < .35 ? FG4 : star > .9985 ? AQUA : FG;
    }
    // a shooting star every 9 seconds
    float n = floor(T / 9.), f = fract(T / 9.) * 9.;
    if (f < .9) {
        vec2 head = floor(vec2(R.x * (.2 + .7 * hash(vec2(n, 1.))) - f * 110., 6. + 20. * hash(vec2(n, 2.)) + f * 38.));
        float along = p.x - head.x;
        if (along >= 0. && along < 14. && abs(p.y - floor(head.y - along * .345)) < 1.)
            c = along < 4. ? FG : AQUA * .7;
    }
    vec2 moon = p - vec2(floor(R.x * .78), 33.);
    if (length(moon) < 13.5) {
        c = YELLOW;
        if (all(lessThan(abs(moon - vec2(-5, -4)), vec2(2.6, 2.1))) || all(lessThan(abs(moon - vec2(5, 5)), vec2(2.6)))
            || all(lessThan(abs(moon - vec2(1, -8)), vec2(1.6)))) c = ORANGE;
    }
    // flat clouds
    vec2 q = vec2(floor(p.x + T * 2.5), p.y);
    float row = floor(q.y / 3.);
    if (row > 9. && row < 21. && noise(vec2(q.x / 26., row * 1.7)) > .74) c = mix(c, FG4, .16);
    return c;
}

// one row of houses; returns false where the sky shows
bool houses(vec2 p, float speed, float wide, float low, float high, float seed, vec3 wall, float lit, inout vec3 c) {
    float x = floor(p.x + T * speed), id = floor(x / wide), in_x = x - id * wide;
    float r = hash(vec2(id, seed));
    float top = SHORE - floor(mix(low, high, r * r));
    float w = wide - floor(3. * hash(vec2(id, seed + 1.)));
    float mast = floor(wide * .5);
    if (r > .55 && in_x == mast + .0 && p.y >= top - 7. && p.y < top) {
        c = wall;
        if (p.y < top - 6. && fract(T * .5 + r) < .5) c = RED;
        return true;
    }
    if (in_x >= w || p.y < top) return false;
    c = wall;
    vec2 win = vec2(in_x - 2., p.y - top - 3.), cell = floor(win / vec2(4, 5));
    vec2 at = win - cell * vec2(4, 5);
    if (lit > 0. && win.x >= 0. && win.y >= 0. && at.x < 2. && at.y < 2. && in_x < w - 2. && p.y < SHORE - 4.) {
        float k = hash(vec2(id * 31. + cell.x, cell.y + seed));
        // lights go on and off, each window at its own time
        float s = hash(vec2(k * 999., floor(T * .08 + k * 50.)));
        if (s < lit) c = k < .5 ? YELLOW : k < .75 ? AQUA : GREEN;
    }
    return true;
}

vec3 water(vec2 p) {
    vec3 c = BG0H;
    float row = floor((p.y - SHORE) / 3.);
    if (mod(p.y - SHORE, 3.) >= 1.) return c;
    float dir = hash(vec2(row, 4.)) < .5 ? -1. : 1.;
    float x = floor(p.x + dir * T * mix(1.5, 5., hash(vec2(row, 7.))));
    float id = floor(x / 14.), r = hash(vec2(id, row));
    float in_x = x - id * 14.;
    if (r > .45 && in_x < 3. + r * 9.) c = r > .88 ? mix(BG0, BLUE, .75) : r > .72 ? mix(BG0H, PURPLE, .4) : mix(BG0, BLUE, .28);
    float half_w = 13. - row * .75 + floor(2. * sin(T * 1.6 + row * 1.3));
    if (mod(row, 2.) < 1. && abs(p.x - floor(R.x * .78)) < half_w) c = YELLOW;
    return c;
}

vec3 scene(vec2 p) {
    p = floor(p);
    if (p.y >= SHORE) return water(p);
    vec3 c = sky(p);
    if (houses(p, 3.0, 25., 14., 34., 21., BG0H, .30, c)) return c;
    if (houses(p, 1.5, 29., 26., 52., 11., mix(BG0H, BG1, .45), .10, c)) return c;
    houses(p, .6, 23., 30., 66., 1., mix(BG0, BLUE, .24), 0., c);
    return c;
}
