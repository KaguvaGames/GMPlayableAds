if (asked == "store" && mouse_check_button_pressed(mb_left)) {
    asked = "";
    opened = playable_open_store();
    open_error = playable_last_error();
    opened_twice = playable_open_store();
    opened_error = playable_last_error();
    tapped = true;
}
test_step();
if (global.gtest.over && !web) game_end(global.gtest.failed > 0 ? 1 : 0);
