if (room != rm_demo || !variable_instance_exists(id, "drawn")) exit;
view = playable_fit(1400);
if (closed) exit;

// at most a twentieth of a second: after a pause the tower doesn't jump
dt = min(0.05, delta_time / 1000000);
clock += dt;
word_time += dt;
camera += (array_length(floors) - 1 - camera) * (1 - exp(-6 * dt));

if (!over) {
    if (!first) played += min(0.5, delta_time / 1000000);      // real time: a slow phone gets the same minute
    idle += dt;
    // the floor slides to and fro; a little faster with each one
    var _speed = 2.5 + min(built, 14) * 0.09;
    phase += dt * _speed;
    slide = -3.4 * cos(phase);
    if (mouse_check_button_pressed(mb_left)) {
        var _p = store_place();
        if (abs(device_mouse_x_to_gui(0) - _p[0]) < _p[2] / 2 && abs(device_mouse_y_to_gui(0) - _p[1]) < _p[3] / 2) store();
        else {
            first = false;
            idle = 0;
            drop();
        }
    }
    if (!over && played > STACK_SECONDS) finish_tower();
} else {
    over_time += dt;
    zoom += (0.62 - zoom) * (1 - exp(-3 * dt));
}

for (var i = array_length(scraps) - 1; i >= 0; i--) {
    var _s = scraps[i];
    _s.t += dt;
    _s.vz -= 22 * dt;
    _s.z += _s.vz * dt;
    if (_s.along == 0) _s.x += _s.v * dt; else _s.y += _s.v * dt;
    if (_s.t > 1.6) array_delete(scraps, i, 1);
}
for (var i = array_length(sparks) - 1; i >= 0; i--) {
    var _s = sparks[i];
    _s.t += dt;
    if (_s.t < 0) continue;
    _s.vz -= 9 * dt;
    _s.x += _s.vx * dt;
    _s.y += _s.vy * dt;
    _s.z += _s.vz * dt;
    if (_s.t > 1.8) array_delete(sparks, i, 1);
}
for (var i = array_length(rings) - 1; i >= 0; i--) {
    rings[i].t += dt;
    if (rings[i].t > 0.6) array_delete(rings, i, 1);
}
