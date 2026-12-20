window.__mock = { calls: [], t0: performance.now() };
function __note(name, arg) { __mock.calls.push({ name: name, arg: arg === undefined ? null : String(arg), t: Math.round(performance.now() - __mock.t0), tap: performance.now() - (__mock.tap || -1e9) }); console.log("[container] " + name + (arg === undefined ? "" : " " + arg)); }
["pointerdown", "mousedown", "touchstart", "pointerup", "click"].forEach(function (n) { window.addEventListener(n, function () { __mock.tap = performance.now(); }, true); });
// Mintegral: gives install and friends, waits for gameReady, then calls the page's gameStart; gameClose at the end.
window.install = function () { __note("store"); };
window.gameReady = function () { __note("ready"); if (__mock.shown) { __note("ERROR: gameReady twice"); return; } __mock.shown = true; setTimeout(function () { if (typeof window.gameStart !== "function") __note("ERROR: no gameStart"); else { __note("gameStart called"); window.gameStart(); } }, 100); };
window.gameEnd = function () { __note("finished"); };
window.gameRetry = function () { __note("retry"); };
window.HttpAPI = { sendPoint: function (s) { __note("event", s); } };
__mock.close = function () { if (typeof window.gameClose !== "function") __note("ERROR: no gameClose"); else window.gameClose(); };
