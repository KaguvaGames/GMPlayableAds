window.__mock = { calls: [], t0: performance.now() };
function __note(name, arg) { __mock.calls.push({ name: name, arg: arg === undefined ? null : String(arg), t: Math.round(performance.now() - __mock.t0), tap: performance.now() - (__mock.tap || -1e9) }); console.log("[container] " + name + (arg === undefined ? "" : " " + arg)); }
["pointerdown", "mousedown", "touchstart", "pointerup", "click"].forEach(function (n) { window.addEventListener(n, function () { __mock.tap = performance.now(); }, true); });
// Liftoff: the messages that playables are known to send. Not confirmed by a page of Liftoff's own.
window.addEventListener("message", function (e) { if (e.data === "download") __note("store"); if (e.data === "complete") __note("finished"); });
__mock.hide = function () { window.postMessage("ad-event-pause", "*"); }; __mock.show = function () { window.postMessage("ad-event-resume", "*"); };
__mock.close = function () { window.postMessage("ad-event-close", "*"); };
window.addEventListener("load", function () { __mock.shown = true; });
