if (!variable_instance_exists(id, "drawn")) exit;
var _w = view.width, _h = view.height, _u = min(_w, _h) / 100, _wide = view.landscape;
draw_set_alpha(1);

// sky: its colours move with the tower's height
var _hue = (150 + camera * 4) mod 256;
var _top = make_color_hsv(_hue, 190, 70), _low = make_color_hsv((_hue + 28) mod 256, 150, 190);
draw_rectangle_color(0, 0, _w, _h, _top, _top, _low, _low, false);
for (var i = 0; i < array_length(stars); i++) {
    var _s = stars[i], _y = frac(_s.y + camera * 0.03 * _s.s) * _h;
    draw_set_alpha((0.25 + 0.25 * sin(clock * 2 + _s.p)) * (1 - _y / _h));
    draw_set_color(c_white);
    draw_circle(_s.x * _w, _y, _s.s * _u * 0.28, false);
}
draw_set_alpha(1);

// the tower. In a wide picture it stands left when the end card comes
var _size = (_wide ? _h * 0.092 : min(_w * 0.135, _h * 0.085)) * (over ? zoom : 1);
var _cx = over && _wide ? lerp(_w * 0.5, _w * 0.27, 1 - zoom + 0.38 * (zoom < 0.7)) : _w * 0.5;
var _cy = _h * (_wide ? 0.62 : 0.58) + (over ? _h * (_wide ? 0.2 : 0.02) : 0);
if (over && !_wide) _cy = _h * 0.5;
var _view = { x: _cx, y: _cy + camera * _size * (over ? 0.75 : 1), s: _size };
var _n = array_length(floors), _from = max(0, floor(camera) - 14);
// the pillar below the tower
stack_box(_view, floors[0].x, floors[0].y, -26, 0, floors[0].w, floors[0].d, 0);
for (var i = _from; i < _n; i++) {
    var _f = floors[i];
    stack_box(_view, _f.x, _f.y, i, i + 1, _f.w, _f.d, i);
}
draw_set_color(c_white);
for (var i = 0; i < array_length(rings); i++) {
    var _r = rings[i], _k = _r.t / 0.6;
    draw_set_alpha(1 - _k);
    stack_ring(_view, _r.f.x, _r.f.y, _r.z + 1, _r.f.w, _r.f.d, _k * 1.3, max(1, _size * 0.12 * (1 - _k)));
}
draw_set_alpha(1);
if (!over) {
    var _ox = along == 0 ? slide : 0, _oy = along == 1 ? slide : 0;
    stack_box(_view, mover.x + _ox, mover.y + _oy, _n, _n + 1, mover.w, mover.d, _n);
}
for (var i = 0; i < array_length(scraps); i++) {
    var _s = scraps[i];
    draw_set_alpha(clamp(1.6 - _s.t, 0, 1));
    stack_box(_view, _s.x, _s.y, _s.z, _s.z + 1, _s.w, _s.d, _s.i);
}
for (var i = 0; i < array_length(sparks); i++) {
    var _s = sparks[i];
    if (_s.t < 0) continue;
    draw_set_alpha(clamp(1.8 - _s.t, 0, 1));
    draw_set_color(make_color_hsv(_s.h, 130, 255));
    var _px = _view.x + (_s.x - _s.y) * 0.866 * _size, _py = _view.y + (_s.x + _s.y) * 0.5 * _size - _s.z * _size, _q = _size * 0.11;
    draw_rectangle(_px - _q, _py - _q * abs(cos(clock * 9 + i)), _px + _q, _py + _q * abs(cos(clock * 9 + i)), false);
}
draw_set_alpha(1);

if (!over) {
    // floors so far, and the way to the goal
    stack_text(_w / 2, _u * 14, string(built), _u * 17);
    var _bw = _u * 44, _bx = _w / 2 - _bw / 2, _by = _u * 24;
    draw_set_color(#101833);
    draw_set_alpha(0.45);
    draw_roundrect_ext(_bx, _by, _bx + _bw, _by + _u * 2.4, _u * 2.4, _u * 2.4, false);
    draw_set_alpha(1);
    if (built > 0) {
        draw_set_color(#FFD24A);
        draw_roundrect_ext(_bx, _by, _bx + max(_u * 2.4, _bw * built / STACK_GOAL), _by + _u * 2.4, _u * 2.4, _u * 2.4, false);
    }
    if (word_time < 0.9) {
        var _pop = word_time < 0.12 ? word_time / 0.12 * 1.25 : 1.25 - 0.25 * min(1, (word_time - 0.12) / 0.1);
        draw_set_alpha(clamp((0.9 - word_time) * 4, 0, 1));
        stack_text(_w / 2, _u * (_wide ? 36 : 40) - word_time * _u * 5, word, _u * 9 * _pop, #FFE27A);
        draw_set_alpha(1);
    }
    if (first || idle > 4) {
        // the hint: a finger that taps, and one word
        var _beat = abs(sin(clock * 3.4)), _hx = _w / 2 + (_wide ? _w * 0.24 : _u * 14), _hy = _h * (_wide ? 0.6 : 0.8);
        draw_set_color(c_white);
        draw_set_alpha(0.5 * (1 - _beat));
        draw_circle(_hx, _hy, _u * (5 + 7 * (1 - _beat)), false);
        draw_set_alpha(1);
        stack_finger(_hx, _hy + _u * 3 * _beat, _u * 5);
        stack_text(_wide ? _hx : _w / 2 - _u * 10, _wide ? _hy - _u * 14 : _hy + _u * 2, first ? "TAP!" : "TAP AGAIN!", _u * 10 * (1 + 0.06 * _beat));
    }
    // the way to the store stays in sight during the whole game
    var _p = store_place();
    stack_button(_p[0], _p[1], _p[2], _p[3], "GET THE GAME", #FFFFFF, #C9D3EE, #1E2A55);      // Step looks at the press
} else {
    var _in = clamp(over_time / 0.5, 0, 1), _ease = 1 - power(1 - _in, 3);
    draw_set_color(#0D1430);
    draw_set_alpha(0.35 * _ease);
    draw_rectangle(0, 0, _w, _h, false);
    draw_set_alpha(_ease);
    var _ex = _wide ? _w * 0.68 : _w / 2, _ey = _wide ? _h * 0.2 : _h * 0.13, _k = _wide ? 0.95 : 1;
    stack_text(_ex, _ey, "SKY STACK", _u * 15 * _k, #FFD24A);
    stack_text(_ex, _ey + _u * 14 * _k, string(built) + " FLOORS!", _u * 9 * _k);
    draw_set_alpha(1);
    var _by = _wide ? _h * 0.62 : _h * 0.8, _grow = over_time < 0.35 ? 0.01 + over_time / 0.35 : 1;
    if (stack_button(_ex, _by, _u * 62 * _grow, _u * 17 * _grow, "PLAY NOW", #FFC533, #D98A12, #3A2400, 1) && over_time > 0.6) store();
    if (over_time > 1.2 && stack_button(_ex, _by + _u * 17, _u * 28, _u * 8, "AGAIN", #3E4F8F, #26315E, #FFFFFF)) {
        playable_retry();
        begin_tower();
        first = false;
    }
}

// the second picture on the screen: now the player can play
drawn++;
if (drawn == 2) playable_ready();
