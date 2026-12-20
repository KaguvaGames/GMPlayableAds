// The self-test: ?autotest=1 in the address, -autotest on desktops, or the environment variable GMPLAYABLEADS_AUTOTEST.
// In a packed ad the checker's stand-in plays the network; "TEST please ..." lines ask it for a tap, a hide and a show.
events = [];
by_type = function(_type) {
    var _n = 0;
    for (var i = 0; i < array_length(events); i++) if (events[i].type == _type) _n++;
    return _n;
};
in_ad = playable_init(function(_event) { array_push(events, _event); });
web = os_browser != browser_not_a_browser;
asked = "";
picture = -1;
loaded = false;
voice = -1;
show_debug_message("TEST network " + playable_network() + " in an ad " + string(in_ad) + " web " + string(web));

/// One pixel of a drawn picture, as [red, green, blue].
pixel = function(_sprite, _x, _y) {
    var _s = surface_create(32, 32);
    surface_set_target(_s);
    draw_clear_alpha(c_black, 1);
    draw_sprite(_sprite, 0, 0, 0);
    surface_reset_target();
    var _c = surface_getpixel(_s, _x, _y);
    surface_free(_s);
    return _c;
};

var _steps = [
    function() { test_wait(function() { return obj_tests.by_type("start") > 0; }); },
    function() {
        test_equal(by_type("start"), 1, "the start event comes once");
        test_equal(playable_in_ad(), in_ad, "playable_in_ad agrees with playable_init");
        test_check((playable_network() != "none") == in_ad, "a network only in an ad: " + playable_network());
        test_equal(playable_is_touched(), false, "nobody has touched yet");
        test_equal(playable_is_visible() || !web, true, "visible");
        test_equal(playable_volume(), 1, "the volume is 1");
        test_equal(playable_last_error(), "", "no error yet");
        test_equal(playable_retry(), false, "no retry before the end");
        // the store needs a tap inside ads and browsers
        if (web) {
            test_equal(playable_open_store(), false, "no store without a tap");
            test_equal(playable_last_error(), "NO_TAP", "and the reason");
            test_equal(by_type("store"), 0, "no store event");
        }
        test_equal(playable_event("no such event"), false, "an unknown event is refused");
        test_equal(playable_event(""), false, "an empty event is refused");
        test_equal(playable_event(string_repeat("long ", 2000)), false, "a very long event is refused");
    },
    function() {
        var _f = playable_fit(900);
        test_check(_f.width > 0 && _f.height > 0 && (!web || max(_f.width, _f.height) <= 900), "playable_fit: " + string(_f.width) + " x " + string(_f.height));
        test_equal(_f.landscape, _f.width > _f.height, "landscape or not");
        test_equal(playable_fit(900).changed, false, "nothing changed at the second call");
        test_equal(window_get_width() == _f.width && window_get_height() == _f.height, true, "the window has that size");
    },
    function() {                                        // everything a game loads comes from inside the ad
        var _b = buffer_load("test_words.txt");
        test_check(_b >= 0, "buffer_load of an included file");
        if (_b >= 0) {
            var _t = buffer_read(_b, buffer_text);
            test_check(string_pos("ready steady go", _t) == 1, "its first words");
            test_check(string_pos("zażółć 日本 🙂", _t) > 0, "its letters from other languages");
            buffer_delete(_b);
        }
        test_equal(file_exists("test_words.txt"), true, "file_exists of an included file");
        test_equal(file_exists("not_there.txt"), false, "file_exists of a file that isn't there");
        var _f = file_text_open_read("test_words.txt");
        test_check(_f >= 0 && file_text_read_string(_f) == "ready steady go", "file_text_open_read");
        if (_f >= 0) file_text_close(_f);
        test_check(colour_get_red(pixel(spr_test, 4, 4)) > 250 && colour_get_green(pixel(spr_test, 20, 4)) > 250 && colour_get_blue(pixel(spr_test, 4, 20)) > 250, "a sprite's colours after the 256-colour step");
        picture = sprite_add("test/test_picture.png", 1, false, false, 0, 0);
        test_check(picture >= 0, "sprite_add of an included picture");
        test_wait(function() { return obj_tests.loaded || !obj_tests.web; });
    },
    function() {
        test_equal(sprite_get_width(picture), 32, "the added picture's width");
        test_check(colour_get_red(pixel(picture, 4, 4)) > 250 && colour_get_red(pixel(picture, 20, 20)) > 250 && colour_get_blue(pixel(picture, 4, 20)) > 250, "its colours");
        sprite_delete(picture);
        ini_open("save.ini");
        ini_write_real("a", "b", 7);
        ini_close();
        ini_open("save.ini");
        test_equal(ini_read_real("a", "b", 0), 7, "a save during the run");
        ini_close();
        test_equal(playable_ready(), true, "ready");
        test_equal(playable_ready(), false, "ready a second time is ignored");
        if (web) {
            asked = "tap";
            show_debug_message("TEST please tap");
            test_wait(function() { return playable_is_touched(); });
        }
    },
    function() {
        if (web) {
            test_equal(playable_is_touched(), true, "touched");
            test_check(abs(device_mouse_x_to_gui(0) / display_get_gui_width() - 0.5) < 0.01 && abs(device_mouse_y_to_gui(0) / display_get_gui_height() - 600 / 844) < 0.01,
                "the tap is where the finger was: " + string(device_mouse_x_to_gui(0)) + ", " + string(device_mouse_y_to_gui(0)) + " of " + string(display_get_gui_width()) + " x " + string(display_get_gui_height()));
            test_hold(3);
        }
    },
    function() {
        if (web) test_equal(by_type("touch"), 1, "the touch event");
        voice = audio_play_sound(snd_test, 1, true);
        test_check(voice >= 0, "the streamed sound starts");
        test_wait(function() { return audio_sound_get_track_position(obj_tests.voice) > 0.2; });
    },
    function() {
        test_check(audio_sound_get_track_position(voice) > 0.2, "the streamed sound plays: " + string(audio_sound_get_track_position(voice)));
        if (in_ad && playable_network() == "applovin") {
            show_debug_message("TEST please hide");
            test_wait(function() { return obj_tests.by_type("visible") > 0; });
        }
    },
    function() {
        if (in_ad && playable_network() == "applovin") {
            test_equal(by_type("hidden"), 1, "the hidden event");
            test_equal(by_type("visible"), 1, "the visible event");
            test_equal(playable_is_visible(), true, "visible again");
        }
        audio_stop_sound(voice);
        // wrong links are the caller's mistake, but nothing breaks
        if (!in_ad) {
            test_equal(playable_store_url(), "", "no link yet");
            if (!web) {
                test_equal(playable_open_store(), false, "no store without a link");
                test_equal(playable_last_error(), "NO_URL", "and the reason");
            }
            playable_set_store("https://apps.apple.com/app/id1", "https://play.google.com/store/apps/details?id=a");
            test_check(string_pos("https://", playable_store_url()) == 1, "a link: " + playable_store_url());
            playable_set_store("", "");
            test_check(string_pos("https://", playable_store_url()) == 1, "an empty link keeps the old one");
        }
        test_equal(playable_finished(true), true, "finished");
        test_equal(playable_finished(false), false, "finished a second time is ignored");
        test_equal(playable_retry(), true, "retry");
        test_equal(playable_retry(), false, "retry a second time is ignored");
        test_equal(playable_finished(), true, "finished again after the retry");
        if (web) {
            show_debug_message("TEST please tap");
            asked = "store";
            tapped = false;
            test_wait(function() { return obj_tests.tapped; });
        }
    },
    function() {
        if (!web) return;
        test_equal(opened, true, "the store opens from a tap (" + open_error + ")");
        test_equal(opened_twice, false, "not twice at once");
        test_equal(opened_error, "TWICE", "and the reason");
        test_hold(3);
    },
    function() {
        if (web) test_equal(by_type("store"), 1, "the store event comes once");
        test_equal(by_type("close"), 0, "nobody closed the ad");
        if (web) test_equal(__playable_get("callback_errors"), 0, "no error in the callback");
    },
];
tapped = false;
opened = false;
opened_twice = false;
opened_error = "";
open_error = "";
for (var i = 0; i < array_length(_steps); i++) _steps[i] = method(id, _steps[i]);
test_begin(_steps);
