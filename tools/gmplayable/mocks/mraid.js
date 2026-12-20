window.__mock = { calls: [], t0: performance.now() };
function __note(name, arg) { __mock.calls.push({ name: name, arg: arg === undefined ? null : String(arg), t: Math.round(performance.now() - __mock.t0), tap: performance.now() - (__mock.tap || -1e9) }); console.log("[container] " + name + (arg === undefined ? "" : " " + arg)); }
["pointerdown", "mousedown", "touchstart", "pointerup", "click"].forEach(function (n) { window.addEventListener(n, function () { __mock.tap = performance.now(); }, true); });
// MRAID 3: "loading" first, then "ready", then on the screen. Unknown events and methods are errors, as in real containers.
window.mraid = (function () {
  var on = {}, state = "loading", seen = false, V = window.__mraidVersion || "3.0";
  var EVENTS = ["error", "ready", "sizeChange", "stateChange", "viewableChange"].concat(V >= "3" ? ["exposureChange", "audioVolumeChange"] : []);
  function fire(n) { var a = Array.prototype.slice.call(arguments, 1); (on[n] || []).slice().forEach(function (f) { f.apply(null, a); }); }
  function early(n) { if (state === "loading") __note("ERROR: " + n + " before ready"); }
  var M = {
    addEventListener: function (n, f) { if (EVENTS.indexOf(n) < 0) { __note("ERROR: unknown event " + n); return; } (on[n] = on[n] || []).push(f); if (n === "exposureChange" && state !== "loading") setTimeout(function () { fire(n, seen ? 100 : 0, null, null); }, 0); },
    removeEventListener: function (n, f) { on[n] = (on[n] || []).filter(function (x) { return f && x !== f; }); },
    getState: function () { return state; }, getVersion: function () { return V; },
    isViewable: function () { early("isViewable"); return seen; }, getPlacementType: function () { return "interstitial"; },
    getScreenSize: function () { return { width: innerWidth, height: innerHeight }; }, getMaxSize: function () { return { width: innerWidth, height: innerHeight }; },
    getCurrentPosition: function () { return { x: 0, y: 0, width: innerWidth, height: innerHeight }; }, getDefaultPosition: function () { return M.getCurrentPosition(); },
    getCurrentAppOrientation: function () { return { orientation: innerWidth > innerHeight ? "landscape" : "portrait", locked: false }; },
    supports: function () { return false; },
    open: function (u) { early("open"); __note("store", u); if (!/^https?:/.test(u)) __note("ERROR: mraid.open without a link"); },
    close: function () { __note("close"); }
  };
  ["expand", "resize", "useCustomClose", "playVideo", "storePicture", "createCalendarEvent", "setResizeProperties", "setExpandProperties"].forEach(function (n) { M[n] = function () { __note("ERROR: not supported here: " + n); }; });
  function see(v) { seen = v; fire("viewableChange", v); if (V >= "3") fire("exposureChange", v ? 100 : 0, null, null); }
  __mock.hide = function () { see(false); }; __mock.show = function () { see(true); };
  __mock.volume = function (v) { fire("audioVolumeChange", v === null ? null : v * 100); };
  window.addEventListener("resize", function () { fire("sizeChange", innerWidth, innerHeight); });
  window.addEventListener("load", function () { setTimeout(function () { state = "default"; fire("stateChange", state); fire("ready"); setTimeout(function () { __mock.shown = true; __mock.shownAt = performance.now(); see(true); }, 300); }, 200); });
  return M;
})();
