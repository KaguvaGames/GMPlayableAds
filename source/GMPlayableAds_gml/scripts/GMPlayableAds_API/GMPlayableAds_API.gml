// GMPlayableAds 1.0.0 - playable ads from GameMaker HTML5 games. Guide: docs/GUIDE.md.
//
// The same calls for every ad network. Outside an ad (a normal web build, desktops, phones) they do the sensible
// thing: the store opens as a link, the game counts as visible, and the volume is 1.

#macro PLAYABLE_VERSION "1.0.0"

function __playable_on_web() {
    return os_browser != browser_not_a_browser && os_type != os_operagx;
}

/// What the functions need when there is no browser around the game.
function __playable_state() {
    static _s = { callback: undefined, ios: "", android: "", ready: false, finished: false, touched: false, focus: true,
        width: 0, height: 0, error: "", last_open: -1000000, step: undefined };
    return _s;
}

/// Runs every frame outside the web: touches, window size and focus become events.
function __playable_native_step() {
    var _s = __playable_state();
    var _send = function(_event) {
        var _f = __playable_state().callback;
        if (_f != undefined) _f(_event);
    };
    if (!_s.touched && (mouse_check_button_pressed(mb_left) || keyboard_check_pressed(vk_anykey))) {
        _s.touched = true;
        _send({ type: "touch" });
    }
    var _w = window_get_width(), _h = window_get_height();
    if (_w > 0 && _h > 0 && (_w != _s.width || _h != _s.height)) {
        _s.width = _w;
        _s.height = _h;
        _send({ type: "size", width: _w, height: _h });
    }
    var _focus = window_has_focus();
    if (_focus != _s.focus) {
        _s.focus = _focus;
        _send({ type: _focus ? "visible" : "hidden" });
    }
}

/// @desc Starts the extension; call it first. Returns true inside a playable ad.
/// @param {Function} [callback]  gets { type: ... }: "start", "touch", "visible", "hidden", "size" (width, height),
///                               "volume" (volume), "store" (url), "play" (Mintegral's start) and "close"
function playable_init(_callback = undefined) {
    var _s = __playable_state();
    _s.callback = _callback;
    if (__playable_on_web()) {
        return __playable_init(method(undefined, function(_json) {
            var _event = json_parse(_json);
            var _f = __playable_state().callback;
            if (_f != undefined) _f(_event);
        })) > 0;
    }
    if (_s.step == undefined) {
        _s.focus = window_has_focus();
        _s.step = call_later(1, time_source_units_frames, __playable_native_step, true);
        call_later(1, time_source_units_frames, function() {
            var _f = __playable_state().callback;
            if (_f != undefined) _f({ type: "start" });
        });
    }
    return false;
}

/// @desc True inside a file made by tools/playable.py.
function playable_in_ad() { return __playable_on_web() && __playable_get("in_ad") > 0; }

/// @desc The network this file was made for: "applovin", "unity", "google", "meta", "mintegral", "tiktok"... or "none".
function playable_network() { return __playable_on_web() ? string(__playable_get("network")) : "none"; }

/// @desc Call once when the player can play: everything is loaded and the first picture is there.
function playable_ready() {
    if (__playable_on_web()) return __playable_call("ready", 0, 0) > 0;
    var _s = __playable_state();
    if (_s.ready) return false;
    _s.ready = true;
    return true;
}

/// @desc Call when the game ends and the end card appears.
/// @param {Bool} [won]
function playable_finished(_won = true) {
    if (__playable_on_web()) return __playable_call("finished", _won ? 1 : 0, 0) > 0;
    var _s = __playable_state();
    if (_s.finished) return false;
    _s.finished = true;
    return true;
}

/// @desc Call when the player plays again after the end. False when the game wasn't finished.
function playable_retry() {
    if (__playable_on_web()) return __playable_call("retry", 0, 0) > 0;
    var _s = __playable_state();
    if (!_s.finished) return false;
    _s.finished = false;
    return true;
}

/// @desc Opens the app's page in the store. Call it only from a press on your button, never by itself.
/// Returns false when it didn't open; playable_last_error() says why.
function playable_open_store() {
    if (__playable_on_web()) return __playable_call("store", 0, 0) > 0;
    var _s = __playable_state(), _url = playable_store_url();
    if (_url == "") {
        _s.error = "NO_URL";
        return false;
    }
    if (current_time - _s.last_open < 700) {
        _s.error = "TWICE";
        return false;
    }
    _s.last_open = current_time;
    _s.error = "";
    url_open(_url);
    if (_s.callback != undefined) _s.callback({ type: "store", url: _url });
    return true;
}

/// @desc The links of your app, for builds that weren't packed with them. "" keeps the old one.
/// @param {String} ios
/// @param {String} android
function playable_set_store(_ios, _android) {
    if (__playable_on_web()) {
        __playable_call("set_store", string(_ios), string(_android));
        return;
    }
    var _s = __playable_state();
    if (_ios != "") _s.ios = string(_ios);
    if (_android != "") _s.android = string(_android);
}

/// @desc The link for this phone, "" without one. Some networks (Google, Meta, TikTok...) know it themselves.
function playable_store_url() {
    if (__playable_on_web()) return string(__playable_get("url"));
    var _s = __playable_state(), _apple = os_type == os_ios || os_type == os_macosx || os_type == os_tvos;
    if (_apple) return _s.ios != "" ? _s.ios : _s.android;
    return _s.android != "" ? _s.android : _s.ios;
}

/// @desc Reports your own event. Only Mintegral counts them (5 at most, named in the config's "events"); else false.
/// @param {String} name
function playable_event(_name) { return __playable_on_web() && __playable_call("event", string(_name), 0) > 0; }

/// @desc False while the ad is covered or the app is in the background. The packed ad also stops the game and its sound.
function playable_is_visible() { return __playable_on_web() ? __playable_get("visible") > 0 : window_has_focus(); }

/// @desc The volume of the ad's container, 0 to 1. The packed ad already applies it to your sounds.
function playable_volume() { return __playable_on_web() ? real(__playable_get("volume")) : 1; }

/// @desc True after the first touch, click or key. Before it there is no sound in an ad.
function playable_is_touched() { return __playable_on_web() ? __playable_get("touched") > 0 : __playable_state().touched; }

/// @desc Why the last playable_open_store() returned false: "NO_TAP", "FIRST_TAP", "TWICE", "NO_URL", "NO_CONTAINER", "CONTAINER_ERROR"; "" if it didn't.
function playable_last_error() { return __playable_on_web() ? string(__playable_get("error")) : __playable_state().error; }

/// @desc Call every Step: the picture fills the ad, also after the phone is turned. Returns { width, height, changed, landscape }.
/// @param {Real} [most]  the most pixels on the long side; fewer is faster on old phones
function playable_fit(_most = 1600) {
    static _last = { width: 0, height: 0 };
    var _w = window_get_width(), _h = window_get_height();
    if (__playable_on_web()) {
        var _now = json_parse(__playable_fit(_most));
        if (_now.width != _w || _now.height != _h) window_set_size(_now.width, _now.height);
        _w = _now.width;
        _h = _now.height;
    }
    var _changed = _w != _last.width || _h != _last.height;
    if (_changed && _w > 0 && _h > 0) {
        _last.width = _w;
        _last.height = _h;
        if (application_surface_is_enabled() && surface_exists(application_surface)) surface_resize(application_surface, _w, _h);
        display_set_gui_size(_w, _h);
    }
    return { width: _w, height: _h, changed: _changed, landscape: _w > _h };
}
