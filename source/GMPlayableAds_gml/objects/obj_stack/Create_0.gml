// Sky Stack: the playable. Start: the first picture shows the game already moving. End: a card with the store button.
application_surface_enable(false);
random_set_seed(floor(frac(date_current_datetime()) * 86400000));     // once: a second randomise() freezes random() on the web

closed = false;
playable_init(function(_event) {
    show_debug_message("DEMO event " + json_stringify(_event));
    if (_event.type == "close") closed = true;
});
// the links for a build that wasn't packed; a packed one has them from its config
if (!playable_in_ad() && !stack_switch("autotest")) playable_set_store("https://apps.apple.com/app/id1234567890", "https://play.google.com/store/apps/details?id=com.kaguva.gmplayableads");

snd_drop = [];
var _scale = [1, 1.125, 1.25, 1.5, 1.667, 2, 2.25, 2.5];
for (var i = 0; i < array_length(_scale); i++) array_push(snd_drop, stack_sound([392 * _scale[i]], 0.1, 0.12, 0.5));
snd_perfect = stack_sound([784, 988, 1175], 0.055, 0.14, 0.4);
snd_miss = stack_sound([196, 165], 0.09, 0.1, 0.5);
snd_win = stack_sound([523, 659, 784, 1047, 0, 1319], 0.11, 0.2, 0.4);
music = stack_tune();
audio_play_sound(music, 1, true, 0.4);

stars = [];
repeat (46) array_push(stars, { x: random(1), y: random(1), s: random_range(0.6, 2.2), p: random(6.28) });

/// A new tower.
begin_tower = function() {
    floors = [{ x: -1.5, y: -1.5, w: 3, d: 3 }];
    scraps = [];
    sparks = [];
    rings = [];
    built = 0;
    perfects = 0;
    streak = 0;
    clock = 0;
    played = 0;
    idle = 0;
    camera = 0;
    over = false;
    over_time = 0;
    word = "";
    word_time = 9;
    first = true;
    zoom = 1;
    next_floor();
};

next_floor = function() {
    var _top = array_last(floors);
    along = built mod 2;                                  // 0: slides along x, 1: along y
    mover = { x: _top.x, y: _top.y, w: _top.w, d: _top.d };
    phase = 0;
    slide = -3.4;
};

say = function(_text) {
    word = _text;
    word_time = 0;
};

drop = function() {
    var _top = array_last(floors), _off = slide, _size = along == 0 ? _top.w : _top.d, _z = array_length(floors);
    if (abs(_off) < 0.16) {                               // perfect: nothing is cut, and it grows back a little
        streak++;
        perfects++;
        var _grow = streak >= 2 ? 0.14 : 0;
        var _f = { x: _top.x - _grow / 2, y: _top.y - _grow / 2, w: min(3, _top.w + _grow), d: min(3, _top.d + _grow) };
        array_push(floors, _f);
        array_push(rings, { f: _f, z: _z, t: 0 });
        audio_play_sound(snd_perfect, 2, false, 0.35, 0, 1 + min(7, streak) * 0.06);
        say(streak >= 3 ? "AMAZING!" : "PERFECT!");
        repeat (14) array_push(sparks, { x: random_range(-1, 1), y: random_range(-1, 1), z: _z + 0.5, vx: random_range(-3, 3), vy: random_range(-3, 3), vz: random_range(2, 6), t: 0, h: irandom(255) });
        built++;
    } else if (abs(_off) < _size * 0.96) {
        streak = 0;
        var _keep = _size - abs(_off), _f = { x: _top.x, y: _top.y, w: _top.w, d: _top.d }, _c = { x: _top.x, y: _top.y, w: _top.w, d: _top.d, z: _z, vz: 0, v: sign(_off) * 1.6, along: along, i: built + 1, t: 0 };
        if (along == 0) {
            _f.w = _keep;
            _f.x = _off > 0 ? _top.x + _off : _top.x;
            _c.w = abs(_off);
            _c.x = _off > 0 ? _top.x + _size : _top.x + _off;
        } else {
            _f.d = _keep;
            _f.y = _off > 0 ? _top.y + _off : _top.y;
            _c.d = abs(_off);
            _c.y = _off > 0 ? _top.y + _size : _top.y + _off;
        }
        if (along == 0) _f.w = max(0.7, _f.w); else _f.d = max(0.7, _f.d);       // never too thin to go on
        array_push(floors, _f);
        array_push(scraps, _c);
        audio_play_sound(snd_drop[built mod array_length(snd_drop)], 2, false, 0.5);
        if (_keep / _size > 0.85) say("GREAT!");
        built++;
    } else {                                              // beside the tower: no punishment, the next one comes
        streak = 0;
        array_push(scraps, { x: along == 0 ? _top.x + _off : _top.x, y: along == 1 ? _top.y + _off : _top.y, w: _top.w, d: _top.d, z: _z, vz: 0, v: sign(_off) * 1.2, along: along, i: built + 1, t: 0 });
        audio_play_sound(snd_miss, 2, false, 0.4);
        say("ALMOST!");
    }
    if (built >= STACK_GOAL) finish_tower(); else next_floor();
};

finish_tower = function() {
    if (over) return;
    over = true;
    over_time = 0;
    audio_play_sound(snd_win, 3, false, 0.35);
    repeat (70) array_push(sparks, { x: random_range(-2, 2), y: random_range(-2, 2), z: camera + random_range(1, 7), vx: random_range(-4, 4), vy: random_range(-4, 4), vz: random_range(2, 9), t: -random(0.5), h: irandom(255) });
    playable_finished(built >= STACK_GOAL);
};

store = function() {
    var _ok = playable_open_store();
    show_debug_message("DEMO store " + string(_ok) + " " + playable_last_error());
};

/// Where the small store button is during the game: middle x, y, width, height.
store_place = function() {
    var _u = min(view.width, view.height) / 100;
    return [view.width - _u * 18, view.height - _u * 8.75, _u * 30, _u * 9.5];
};

if (stack_switch("autotest")) {
    room_goto(rm_tests);
    exit;
}
view = playable_fit(1400);
begin_tower();
drawn = 0;
