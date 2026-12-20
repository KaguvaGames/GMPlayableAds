/*
 * GMPlayableAds 1.0.0 - the browser side of the playable_* functions.
 * Inside a packed ad, window.GMPlayable (tools/gmplayable/web/host.js) does the work. In a normal web build there is no
 * ad around the game: a small stand-in below opens the store in a new tab and reports the page's size and visibility.
 */
function __playable_host() {
  if (window.GMPlayable) return window.GMPlayable;
  var queue = [], listener = null, lastTap = -1e9, lastOpen = -1e9;
  var H = window.GMPlayable = {
    version: "1.0.0", network: "none", config: {}, taps: 0, opened: 0, volume: 1, visible: !document.hidden, isReady: false, finished: false, failed: "", errors: [], plain: true
  };
  function emit(e) { if (queue.length < 200) queue.push(e); }
  function size() { var w = window.innerWidth, h = window.innerHeight; if (w === H.width && h === H.height) return; H.width = w; H.height = h; emit({ type: "size", width: w, height: h }); }
  H.emit = emit;
  H.listen = function (f) { listener = f; };
  H.flush = function () {
    while (listener && queue.length) {
      var e = queue.shift();
      try { listener(undefined, undefined, JSON.stringify(e)); } catch (x) { H.errors.push(String(x)); console.error("GMPlayableAds: the event callback failed: " + (x && x.message ? x.message : x)); }
    }
  };
  H.storeUrl = function () {
    var ios = H.config.ios || "", android = H.config.android || "", ua = navigator.userAgent;
    if (/iphone|ipad|ipod/i.test(ua) || (/macintosh/i.test(ua) && navigator.maxTouchPoints > 1)) return ios || android;
    return android || ios;
  };
  H.setStore = function (ios, android) { if (ios) H.config.ios = String(ios); if (android) H.config.android = String(android); };
  function fail(c) { H.failed = c; return false; }
  H.openStore = function () {
    var now = Date.now(), url = H.storeUrl();
    if (now - lastTap > 1500) return fail("NO_TAP");
    if (now - lastOpen < 700) return fail("TWICE");
    if (!url) return fail("NO_URL");
    lastOpen = now; H.opened++; H.failed = "";
    window.open(url, "_blank");
    emit({ type: "store", url: url });
    return true;
  };
  H.ready = function () { if (H.isReady) return false; return (H.isReady = true); };
  H.finish = function () { if (H.finished) return false; return (H.finished = true); };
  H.retry = function () { if (!H.finished) return false; H.finished = false; return true; };
  H.custom = function () { return false; };
  var down = -1e9;
  ["pointerdown", "mousedown", "touchstart", "pointerup", "touchend", "mouseup", "keydown"].forEach(function (n) {
    window.addEventListener(n, function (e) {
      if (!e.isTrusted) return;
      var now = Date.now();
      if (/down|start/.test(n)) { if (now - down > 40) { H.taps++; if (H.taps === 1) emit({ type: "touch" }); } down = now; }
      lastTap = now;
    }, { capture: true, passive: true });
  });
  window.addEventListener("resize", size);
  document.addEventListener("visibilitychange", function () { H.visible = !document.hidden; emit({ type: H.visible ? "visible" : "hidden" }); });
  size();
  emit({ type: "start" });
  (function loop() { H.flush(); window.requestAnimationFrame(loop); })();
  return H;
}
/* GameMaker looks at the finger once per game step. On a slow phone a quick tap goes down and up between two steps, or the next tap
   starts before the step that should see the last one end, and the game misses it. Here the changes wait in line: one per step. */
var __playable_taps = false, __playable_steps = 0, __playable_frames = 0, __playable_fitted = -1e9;
function __playable_keep_taps() {
  if (__playable_taps || !window.PointerEvent) return;
  __playable_taps = true;
  var line = [], last = -1, skip = {}, M = MouseEvent.prototype;
  var pageX = Object.getOwnPropertyDescriptor(M, "clientX").get, pageY = Object.getOwnPropertyDescriptor(M, "clientY").get;     // before __playable_scale
  function next() { while (line.length && __playable_steps > last) { var n = line.shift(); last = __playable_steps; n.to.dispatchEvent(new PointerEvent(n.type, n.how)); } }
  (function count() {
    __playable_frames++;
    // playable_fit counts the steps; a game that doesn't call it has surely made one step in three frames
    if (__playable_frames - __playable_fitted > 10 && __playable_frames % 3 === 0) __playable_steps++;
    next();
    window.requestAnimationFrame(count);
  })();
  ["pointerdown", "pointerup", "pointerout", "pointerleave"].forEach(function (n) {
    window.addEventListener(n, function (e) {
      if (!e.isTrusted) return;
      var id = e.pointerId;
      if (n === "pointerout" || n === "pointerleave") { if (line.length) e.stopImmediatePropagation(); return; }                // it follows "up", which is in the line
      if (!line.length && __playable_steps > last) { if (!(n === "pointerup" && skip[id])) { last = __playable_steps; return; } }
      e.stopImmediatePropagation();
      if (n === "pointerup" && skip[id]) { delete skip[id]; return; }
      if (n === "pointerdown" && line.length > 3) { skip[id] = true; return; }                                                // too far behind: no old taps played late
      line.push({ type: n, to: e.target, how: { bubbles: true, cancelable: true, pointerId: id, pointerType: e.pointerType, isPrimary: e.isPrimary, button: e.button, buttons: e.buttons, clientX: pageX.call(e), clientY: pageY.call(e) } });
    }, true);
  });
}
function __playable_init(callback) { var H = __playable_host(); __playable_keep_taps(); H.listen(callback); return H.plain ? 0 : 1; }
function __playable_call(what, a, b) {
  var H = __playable_host();
  switch (what) {
    case "ready": return H.ready() ? 1 : 0;
    case "finished": return H.finish(!!a) ? 1 : 0;
    case "retry": return H.retry() ? 1 : 0;
    case "store": return H.openStore() ? 1 : 0;
    case "event": return H.custom(String(a)) ? 1 : 0;
    case "set_store": H.setStore(a, b); return 1;
  }
  return 0;
}
function __playable_get(what) {
  var H = __playable_host();
  switch (what) {
    case "network": return H.network;
    case "in_ad": return H.plain ? 0 : 1;
    case "url": return H.storeUrl();
    case "visible": return H.visible ? 1 : 0;
    case "volume": return H.volume;
    case "touched": return H.taps > 0 ? 1 : 0;
    case "width": return window.innerWidth;
    case "height": return window.innerHeight;
    case "ratio": return window.devicePixelRatio || 1;
    case "error": return H.failed;
    case "finished": return H.finished ? 1 : 0;
    case "has_finished": return H.finished ? 1 : 0;
    case "callback_errors": return H.errors.length;
  }
  return 0;
}
/* GameMaker takes touches in page pixels, also when the canvas has more pixels than its place on the page (every sharp phone
   screen): on-screen buttons would miss. From the first playable_fit on, the events' positions are in canvas pixels. */
var __playable_scaled = false;
function __playable_scale() {
  if (__playable_scaled) return;
  __playable_scaled = true;
  [[window.MouseEvent, ["clientX", "pageX", "movementX"], ["clientY", "pageY", "movementY"]], [window.Touch, ["clientX", "pageX"], ["clientY", "pageY"]]].forEach(function (k) {
    if (!k[0]) return;
    [1, 2].forEach(function (axis) {
      k[axis].forEach(function (n) {
        var d = Object.getOwnPropertyDescriptor(k[0].prototype, n);
        if (!d || !d.get) return;
        Object.defineProperty(k[0].prototype, n, { configurable: true, enumerable: true, get: function () {
          var v = d.get.call(this), c = document.getElementById("canvas");
          if (!c || (this.target && this.target !== c && this.target.tagName !== "BODY" && this.target.tagName !== "HTML")) return v;
          return axis === 1 ? v * c.width / (c.clientWidth || c.width) : v * c.height / (c.clientHeight || c.height);
        } });
      });
    });
  });
}
/* Canvas pixels and size on the page: the page's whole window, with at most <most> pixels on the long side. */
function __playable_fit(most) {
  __playable_steps++; __playable_fitted = __playable_frames;
  var c = document.getElementById("canvas"), w = Math.max(1, window.innerWidth), h = Math.max(1, window.innerHeight);
  var k = Math.min(window.devicePixelRatio || 1, most / Math.max(w, h));
  if (c) {
    __playable_scale();
    c.style.position = "absolute"; c.style.left = "0px"; c.style.top = "0px";
    c.style.width = w + "px"; c.style.height = h + "px";
  }
  return JSON.stringify({ width: Math.max(16, Math.round(w * k)), height: Math.max(16, Math.round(h * k)) });
}
