// Sky Stack, the demo: one tap drops a floor on the tower. Everything is drawn and played from code, with one font.

#macro STACK_GOAL 16
#macro STACK_SECONDS 48

/// Text _size pixels high, with a soft dark edge.
function stack_text(_x, _y, _text, _size, _color = c_white, _align = fa_center, _edge = 0.5) {
    var _s = _size / 64;
    draw_set_font(fnt_demo);
    draw_set_halign(_align);
    draw_set_valign(fa_middle);
    if (_edge > 0) {
        var _d = max(1, _size * 0.05), _a = draw_get_alpha();
        draw_set_alpha(_a * _edge);
        draw_text_transformed_color(_x, _y + _d * 1.6, _text, _s, _s, 0, #101833, #101833, #101833, #101833, _a * _edge);
        draw_set_alpha(_a);
    }
    draw_text_transformed_color(_x, _y, _text, _s, _s, 0, _color, _color, _color, _color, draw_get_alpha());
}

/// A round button that breathes. True on the frame it is pressed.
function stack_button(_x, _y, _w, _h, _text, _top, _bottom, _ink, _pulse = 0) {
    var _k = 1 + _pulse * 0.05 * sin(current_time / 170);
    var _hw = _w * _k / 2, _hh = _h * _k / 2, _r = _hh * 2;
    var _mx = device_mouse_x_to_gui(0), _my = device_mouse_y_to_gui(0);
    var _over = abs(_mx - _x) < _w / 2 && abs(_my - _y) < _h / 2;
    var _down = _over && mouse_check_button(mb_left) ? _hh * 0.12 : 0;
    draw_set_color(_bottom);
    draw_roundrect_ext(_x - _hw, _y - _hh + _hh * 0.16, _x + _hw, _y + _hh + _hh * 0.16, _r, _r, false);
    draw_set_color(_top);
    draw_roundrect_ext(_x - _hw, _y - _hh + _down, _x + _hw, _y + _hh + _down, _r, _r, false);
    draw_set_font(fnt_demo);
    var _size = _h * 0.5 * _k;
    _size = min(_size, (_w * 0.84) / max(1, string_width(_text)) * 64);
    stack_text(_x, _y + _down, _text, _size, _ink, fa_center, 0);
    return _over && mouse_check_button_pressed(mb_left);
}

function stack_color(_i, _light) {
    var _hue = (138 + _i * 7) mod 256;
    return make_color_hsv(_hue, 150 - 30 * max(0, _light - 0.8), clamp(255 * _light, 0, 255));
}

/// A box on the ground plan: corner x, y, size w, d, height z0 to z1, seen from above at an angle.
function stack_box(_v, _x, _y, _z0, _z1, _w, _d, _i) {
    var _s = _v.s, _c = 0.866 * _s, _n = 0.5 * _s;
    var _ax = _v.x + (_x - _y) * _c, _ay = _v.y + (_x + _y) * _n;                     // far corner
    var _bx = _ax + _w * _c, _by = _ay + _w * _n;                                     // right
    var _ex = _ax - _d * _c, _ey = _ay + _d * _n;                                     // left
    var _fx = _bx - _d * _c, _fy = _by + _d * _n;                                     // near
    var _t = _z1 * _s, _b = _z0 * _s;
    var _top = stack_color(_i, 1), _left = stack_color(_i, 0.78), _right = stack_color(_i, 0.6), _low = stack_color(_i, 0.5);
    draw_primitive_begin(pr_trianglestrip);
    draw_vertex_color(_ex, _ey - _t, _left, draw_get_alpha());
    draw_vertex_color(_fx, _fy - _t, _left, draw_get_alpha());
    draw_vertex_color(_ex, _ey - _b, _right, draw_get_alpha());
    draw_vertex_color(_fx, _fy - _b, _right, draw_get_alpha());
    draw_primitive_end();
    draw_primitive_begin(pr_trianglestrip);
    draw_vertex_color(_fx, _fy - _t, _right, draw_get_alpha());
    draw_vertex_color(_bx, _by - _t, _right, draw_get_alpha());
    draw_vertex_color(_fx, _fy - _b, _low, draw_get_alpha());
    draw_vertex_color(_bx, _by - _b, _low, draw_get_alpha());
    draw_primitive_end();
    draw_primitive_begin(pr_trianglestrip);
    draw_vertex_color(_ax, _ay - _t, _top, draw_get_alpha());
    draw_vertex_color(_bx, _by - _t, _top, draw_get_alpha());
    draw_vertex_color(_ex, _ey - _t, _top, draw_get_alpha());
    draw_vertex_color(_fx, _fy - _t, _top, draw_get_alpha());
    draw_primitive_end();
}

/// The outline of a floor, for the ring after a perfect drop.
function stack_ring(_v, _x, _y, _z, _w, _d, _grow, _wide) {
    var _s = _v.s, _px = [_x - _grow, _x + _w + _grow, _x + _w + _grow, _x - _grow], _py = [_y - _grow, _y - _grow, _y + _d + _grow, _y + _d + _grow];
    for (var i = 0; i < 4; i++) {
        var _j = (i + 1) mod 4;
        draw_line_width(_v.x + (_px[i] - _py[i]) * 0.866 * _s, _v.y + (_px[i] + _py[i]) * 0.5 * _s - _z * _s,
            _v.x + (_px[_j] - _py[_j]) * 0.866 * _s, _v.y + (_px[_j] + _py[_j]) * 0.5 * _s - _z * _s, _wide);
    }
}

/// A sound from samples times _loud (1: as loud as it goes). 8-bit samples: GameMaker's HTML5 runner (2024.14) plays 16-bit ones moved down and cut off.
/// The loudest sample gets all 8 bits, and the sound's own gain makes it as loud as it was.
function stack_make_sound(_samples, _loud, _rate) {
    var _n = array_length(_samples), _b = buffer_create(_n, buffer_fixed, 1), _top = 0.001;
    for (var i = 0; i < _n; i++) _top = max(_top, abs(_samples[i]));
    for (var i = 0; i < _n; i++) buffer_write(_b, buffer_u8, 128 + round(_samples[i] / _top * 127));
    var _snd = audio_create_buffer_sound(_b, buffer_u8, _rate, 0, _n, audio_mono);
    audio_sound_gain(_snd, min(1, _top * _loud), 0);
    return _snd;
}

/// A short sound made here: notes in hertz one after the other, _gap seconds apart, fading out.
function stack_sound(_notes, _gap, _fade, _loud, _soft = 0.25) {
    var _rate = 22050, _n = ceil((array_length(_notes) * _gap + _fade * 3) * _rate);
    var _sum = array_create(_n, 0);
    for (var k = 0; k < array_length(_notes); k++) {
        if (_notes[k] <= 0) continue;
        var _from = floor(k * _gap * _rate), _step = 2 * pi * _notes[k] / _rate, _to = min(_n, _from + floor(_fade * 5 * _rate));
        for (var i = _from; i < _to; i++) {
            var _t = i - _from, _a = exp(-_t / (_fade * _rate)) * min(1, _t / 60);
            _sum[i] += (sin(_t * _step) + _soft * sin(_t * _step * 2) + _soft * 0.4 * sin(_t * _step * 4)) * _a;
        }
    }
    return stack_make_sound(_sum, _loud * 0.61, _rate);
}

/// The tune: eight chords' notes plucked softly, made to loop without a gap.
function stack_tune() {
    var _rate = 22050, _beat = floor(_rate * 0.21), _n = _beat * 32;
    var _sum = array_create(_n, 0);
    var _root = [261.6, 220.0, 174.6, 196.0], _steps = [1, 1.5, 2, 2.5, 3, 2.5, 2, 1.5];
    for (var k = 0; k < 32; k++) {
        var _f = _root[k div 8] * _steps[k mod 8], _minor = (k div 8) == 1 && (k mod 8 == 3 || k mod 8 == 5);
        if (_minor) _f = _root[1] * 2.4;
        var _step = 2 * pi * _f / _rate, _low = 2 * pi * _root[k div 8] / 2 / _rate, _bass = (k mod 4) == 0;
        for (var t = 0; t < _beat * 3; t++) {
            var _i = (k * _beat + t) mod _n;
            _sum[_i] += sin(t * _step) * exp(-t / 3600) * min(1, t / 80) * 0.2;
            if (_bass) _sum[_i] += sin(t * _low) * exp(-t / 5200) * min(1, t / 200) * 0.34;
        }
    }
    return stack_make_sound(_sum, 0.46, _rate);
}

/// True when the page's address (or the command line) has name=1 or -name.
function stack_switch(_name) {
    for (var i = 0; i <= parameter_count(); i++) {
        var _p = string(parameter_string(i));
        if (_p == _name + "=1" || _p == "?" + _name + "=1" || _p == "-" + _name) return true;
        if (_p == _name) return true;
    }
    return os_browser == browser_not_a_browser && environment_get_variable("GMPLAYABLEADS_" + string_upper(_name)) != "";
}

/// A pointing finger; x, y is its tip and _s its width.
function stack_finger(_x, _y, _s) {
    var _parts = [[-0.5, 0, 0.5, 3.4, 1], [-1.5, 2.3, 1.75, 5, 1.2], [-2.1, 2.6, -1.1, 4.3, 1]];
    for (var _pass = 0; _pass < 2; _pass++) {
        var _g = _pass == 0 ? _s * 0.16 : 0;
        draw_set_color(_pass == 0 ? #101833 : c_white);
        for (var i = 0; i < 3; i++) {
            var _p = _parts[i], _r = _s * _p[4] + _g;
            draw_roundrect_ext(_x + _p[0] * _s - _g, _y + _p[1] * _s - _g, _x + _p[2] * _s + _g, _y + _p[3] * _s + _g, _r, _r, false);
        }
    }
}
