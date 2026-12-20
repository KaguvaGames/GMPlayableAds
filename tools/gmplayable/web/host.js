/*
 * GMPlayableAds - the part that runs around a GameMaker HTML5 game inside a playable ad.
 * The packer (tools/playable.py) puts this file first in the page; the game talks to it through the playable_* functions.
 *
 * - Every file of the game is inside the page. Pictures, XMLHttpRequest, fetch, sounds, fonts, scripts and audio
 *   worklets that ask for one of them get it from memory. Nothing else is ever downloaded.
 * - The frame loop and the sound stop while the ad is hidden, and there is no sound before the first touch.
 * - An "adapter" (one small file per ad network) tells the network what happened and says when the ad is visible.
 */
window.GMPlayable = (function () {
  "use strict";
  var CFG = window.GMPLAYABLE_CONFIG || {}, FILES = {}, LOWER = {}, BLOB = {}, BIN = null;
  var H = {
    version: "1.0.0", network: CFG.network || "web", config: CFG, adapter: null,
    begun: false, visible: true, hiddenBy: {}, paused: false, closed: false, volume: 1, taps: 0, lastTap: -1e9, opened: 0, lastOpen: -1e9,
    isReady: false, finished: false, frames: 0, asked: {}, missing: {}, blocked: [], errors: [], failed: ""
  };
  var queue = [], listener = null, bootFn = null, booted = false;

  // ---- the files ---------------------------------------------------------------------------------------------------
  function fromBase64(parts) {
    var strs = parts.map(function (p) { return atob(p); }), n = 0, i, j, at = 0;
    for (i = 0; i < strs.length; i++) n += strs[i].length;
    var out = new Uint8Array(n);
    for (i = 0; i < strs.length; i++) { var s = strs[i]; strs[i] = null; for (j = 0; j < s.length; j++) out[at++] = s.charCodeAt(j); }
    return out;
  }
  // Raw DEFLATE (RFC 1951). Old phones have no DecompressionStream, and the game's script is needed at once.
  var inflate = (function () {
    var LB = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
    var LX = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
    var DB = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
    var OR = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];
    function table(len) {              // one lookup: (symbol << 4) | length
      var count = new Uint16Array(16), next = new Uint16Array(16), max = 1, i, code = 0;
      for (i = 0; i < len.length; i++) if (len[i]) { count[len[i]]++; if (len[i] > max) max = len[i]; }
      for (i = 1; i < 16; i++) { next[i] = code; code = (code + count[i]) << 1; }
      var t = new Uint16Array(1 << max);
      for (i = 0; i < len.length; i++) {
        var l = len[i]; if (!l) continue;
        var c = next[l]++, r = 0;
        for (var b = 0; b < l; b++) r = (r << 1) | ((c >> b) & 1);
        for (; r < t.length; r += 1 << l) t[r] = (i << 4) | l;
      }
      return t;
    }
    var FL = null, FD = null;
    return function (src, size) {
      var out = new Uint8Array(size), op = 0, ip = 0, hold = 0, have = 0, last = 0;
      function bad() { throw new Error("broken data in the playable"); }
      function need(n) { while (have < n) { if (ip > src.length + 4) bad(); hold |= (src[ip++] || 0) << have; have += 8; } }
      function bits(n) { if (!n) return 0; need(n); var v = hold & ((1 << n) - 1); hold >>>= n; have -= n; return v; }
      function sym(t) {
        need(15);
        var e = t[hold & (t.length - 1)], l = e & 15;
        if (!l) bad();
        hold >>>= l; have -= l; return e >> 4;
      }
      while (!last) {
        last = bits(1);
        var type = bits(2), lt, dt, i, n;
        if (type === 0) {
          ip -= have >> 3; hold = 0; have = 0;
          n = src[ip] | (src[ip + 1] << 8); ip += 4;
          if (op + n > size) bad();
          out.set(src.subarray(ip, ip + n), op); op += n; ip += n;
          continue;
        }
        if (type === 3) bad();
        if (type === 1) {
          if (!FL) {
            var fl = new Uint8Array(288); fl.fill(8, 0, 144); fl.fill(9, 144, 256); fl.fill(7, 256, 280); fl.fill(8, 280, 288);
            FL = table(fl); FD = table(new Uint8Array(32).fill(5));
          }
          lt = FL; dt = FD;
        } else {
          var nl = bits(5) + 257, nd = bits(5) + 1, nc = bits(4) + 4, cl = new Uint8Array(19), all = new Uint8Array(nl + nd), p = 0, prev = 0;
          for (i = 0; i < nc; i++) cl[OR[i]] = bits(3);
          var ct = table(cl);
          while (p < nl + nd) {
            var s = sym(ct), rep = 1, v = s;
            if (s === 16) { v = prev; rep = 3 + bits(2); } else if (s === 17) { v = 0; rep = 3 + bits(3); } else if (s === 18) { v = 0; rep = 11 + bits(7); }
            while (rep--) all[p++] = v;
            prev = v;
          }
          lt = table(all.subarray(0, nl)); dt = table(all.subarray(nl));
        }
        for (;;) {
          var c = sym(lt);
          if (c < 256) { out[op++] = c; continue; }
          if (c === 256) break;
          c -= 257;
          var len = LB[c] + bits(LX[c]), d = sym(dt), from = op - DB[d] - (d < 4 ? 0 : bits((d >> 1) - 1));
          if (from < 0 || op + len > size) bad();
          for (i = 0; i < len; i++) out[op++] = out[from++];
        }
      }
      if (op !== size) bad();
      return out;
    };
  })();
  H.inflate = inflate;

  function unpack() {
    BIN = fromBase64(window.GMPLAYABLE_DATA || []);
    window.GMPLAYABLE_DATA = null;
    if (!BIN.length) return;
    var n = BIN[0] | (BIN[1] << 8) | (BIN[2] << 16) | (BIN[3] << 24), at = 4 + n;
    var list = JSON.parse(new TextDecoder().decode(BIN.subarray(4, at)));
    list.forEach(function (e) {        // [path, type, size, packed size or 0, the path of the file it shares or ""]
      var f = e[4] ? FILES[e[4]] : { path: e[0], type: e[1], size: e[2], packed: e[3], at: at };
      if (!e[4]) at += e[3] || e[2];
      FILES[e[0]] = f; LOWER[e[0].toLowerCase()] = f;
    });
  }
  function clean(url) {
    url = String(url);
    if (/^(data|blob|about|javascript):/i.test(url)) return null;
    var dir = location.href.replace(/[?#].*$/, "").replace(/[^\/]*$/, "");
    if (url.indexOf(dir) === 0) url = url.slice(dir.length);
    if (/^[a-z][a-z0-9+.\-]*:/i.test(url) || url.indexOf("//") === 0) return null;
    url = url.replace(/[?#].*$/, "").replace(/^(\.?\/)+/, "").replace(/\/\.\//g, "/");
    try { url = decodeURIComponent(url); } catch (e) { }
    return url;
  }
  function find(url) {
    var p = clean(url);
    if (p === null) return null;
    var f = FILES[p] || LOWER[p.toLowerCase()];
    if (f) H.asked[f.path] = (H.asked[f.path] || 0) + 1;
    return f || null;
  }
  function bytes(f) {                  // always a fresh copy: decodeAudioData takes its buffer away
    var b = BIN.subarray(f.at, f.at + (f.packed || f.size));
    return f.packed ? inflate(b, f.size) : b.slice();
  }
  function text(f) { return new TextDecoder().decode(bytes(f)); }
  function blobUrl(f) { return BLOB[f.path] || (BLOB[f.path] = URL.createObjectURL(new Blob([bytes(f)], { type: f.type }))); }
  function refuse(url) {               // something that isn't inside the ad
    var own = clean(url);
    if (own !== null) { if (H.missing[own]) return; H.missing[own] = 1; }
    else { url = String(url); if (H.blocked.indexOf(url) >= 0) return; H.blocked.push(url); }
    console.warn("GMPlayableAds: " + (own !== null ? "this file isn't in the ad: " + own : "a playable can't load from the network: " + url));
  }
  H.has = function (url) { return !!find(url); };
  H.text = function (url) { var f = find(url); return f ? text(f) : null; };
  H.bytes = function (url) { var f = find(url); return f ? bytes(f) : null; };

  var PIXEL = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7";
  function inside(url) { return /^(data|blob|about|javascript):/i.test(String(url)) || String(url) === ""; }
  function mapped(url, picture) {
    if (inside(url)) return url;
    var f = find(url);
    if (f) return blobUrl(f);
    refuse(url);
    return picture ? PIXEL : "data:,";
  }

  // ---- what the game uses to load ----------------------------------------------------------------------------------
  function patchSource(proto, picture) {
    var d = proto && Object.getOwnPropertyDescriptor(proto, "src");
    if (!d || !d.set) return;
    Object.defineProperty(proto, "src", { configurable: true, enumerable: d.enumerable, get: d.get, set: function (v) { d.set.call(this, mapped(v, picture)); } });
  }
  function Request() {
    this.readyState = 0; this.status = 0; this.statusText = ""; this.responseType = ""; this.timeout = 0;
    this.withCredentials = false; this.responseURL = ""; this._on = {}; this._mime = ""; this._body = null;
    this.upload = { addEventListener: function () { }, removeEventListener: function () { } };
    this.onload = this.onerror = this.onloadend = this.onloadstart = this.onprogress = this.onreadystatechange = this.ontimeout = this.onabort = null;
  }
  Request.prototype = {
    constructor: Request, UNSENT: 0, OPENED: 1, HEADERS_RECEIVED: 2, LOADING: 3, DONE: 4,
    addEventListener: function (n, f) { (this._on[n] = this._on[n] || []).push(f); },
    removeEventListener: function (n, f) { this._on[n] = (this._on[n] || []).filter(function (x) { return x !== f; }); },
    _fire: function (n) {
      var me = this, size = this._body ? this._body.length : 0;
      var e = { type: n, target: me, currentTarget: me, srcElement: me, lengthComputable: true, loaded: size, total: size, preventDefault: function () { }, stopPropagation: function () { } };
      if (typeof this["on" + n] === "function") this["on" + n](e);
      (this._on[n] || []).slice().forEach(function (f) { if (typeof f === "function") f.call(me, e); else f.handleEvent(e); });
    },
    _state: function (n) { this.readyState = n; this._fire("readystatechange"); },
    open: function (method, url, async) {
      this._method = String(method).toUpperCase(); this._url = String(url); this._async = async !== false;
      this._gone = false; this._body = null; this._file = null; this._cache = undefined; this.status = 0; this._state(1);
    },
    setRequestHeader: function () { },
    overrideMimeType: function (m) { this._mime = String(m); },
    getResponseHeader: function (n) { return !this._file ? null : /^content-type$/i.test(n) ? this._file.type : /^content-length$/i.test(n) ? String(this._file.size) : null; },
    getAllResponseHeaders: function () { return this._file ? "content-type: " + this._file.type + "\r\ncontent-length: " + this._file.size + "\r\n" : ""; },
    abort: function () { this._gone = true; if (this.readyState > 1 && this.readyState < 4) this._fire("abort"); this.readyState = 0; },
    send: function () {
      var me = this, f = /^(GET|HEAD)$/.test(this._method) ? find(this._url) : null, m;
      if (!f && (m = /^data:([^,;]*)(?:;[^,;]*)*?(;base64)?,(.*)$/.exec(this._url))) {
        var raw = m[2] ? atob(m[3]) : decodeURIComponent(m[3]), b = new Uint8Array(raw.length);
        for (var i = 0; i < raw.length; i++) b[i] = raw.charCodeAt(i);
        f = { type: m[1] || "text/plain", size: b.length, own: b };
      }
      function answer() {
        if (me._gone) return;
        me._file = f; me.responseURL = me._url;
        if (!f) {
          refuse(me._url);
          if (clean(me._url) === null) { me._state(4); me._fire("error"); me._fire("loadend"); return; }
          me.status = 404; me.statusText = "Not Found"; me._body = new Uint8Array(0);
        } else {
          me.status = 200; me.statusText = "OK";
          me._body = me._method === "HEAD" ? new Uint8Array(0) : f.own || bytes(f);
        }
        if (me._async) { me._state(2); me._state(3); me._fire("progress"); }
        me._state(4); me._fire("load"); me._fire("loadend");
      }
      if (!this._async) { answer(); return; }
      this._fire("loadstart");
      setTimeout(answer, 0);
    },
    get responseText() {
      var b = this._body; if (!b) return "";
      if (!/x-user-defined/i.test(this._mime)) return new TextDecoder().decode(b);
      var s = "";
      for (var i = 0; i < b.length; i += 8192) s += String.fromCharCode.apply(null, Array.prototype.map.call(b.subarray(i, i + 8192), function (c) { return c > 127 ? 0xF700 + c : c; }));
      return s;
    },
    get response() {
      var t = this.responseType, r = null;
      if (t === "" || t === "text") return this.responseText;
      if (this.readyState !== 4 || !this._body || this.status !== 200) return null;
      if (this._cache !== undefined) return this._cache;
      if (t === "arraybuffer") r = this._body.buffer.slice(this._body.byteOffset, this._body.byteOffset + this._body.length);
      else if (t === "blob") r = new Blob([this._body], { type: this._file.type });
      else if (t === "json") { try { r = JSON.parse(this.responseText); } catch (e) { r = null; } }
      return (this._cache = r);
    },
    get responseXML() { return this._body ? new DOMParser().parseFromString(this.responseText, "text/xml") : null; }
  };
  ["UNSENT", "OPENED", "HEADERS_RECEIVED", "LOADING", "DONE"].forEach(function (k) { Request[k] = Request.prototype[k]; });

  function patchLoading() {
    window.XMLHttpRequest = Request;   // the browser's own one, which could reach the network, is gone from here on
    var nativeFetch = window.fetch;
    window.fetch = function (what) {
      var url = typeof what === "string" ? what : what && what.url ? what.url : String(what);
      if (/^(data|blob):/i.test(url)) return nativeFetch.apply(window, arguments);
      var f = find(url);
      if (f) return Promise.resolve(new Response(bytes(f), { status: 200, headers: { "Content-Type": f.type, "Content-Length": String(f.size) } }));
      refuse(url);
      return clean(url) !== null ? Promise.resolve(new Response("", { status: 404 })) : Promise.reject(new TypeError("a playable can't load from the network"));
    };
    try { navigator.sendBeacon = function (u) { refuse(u); return false; }; } catch (e) { }
    patchSource(window.HTMLImageElement && HTMLImageElement.prototype, true);
    patchSource(window.HTMLMediaElement && HTMLMediaElement.prototype);
    patchSource(window.HTMLSourceElement && HTMLSourceElement.prototype);
    patchSource(window.HTMLScriptElement && HTMLScriptElement.prototype);
    var set = Element.prototype.setAttribute;
    Element.prototype.setAttribute = function (n, v) {
      if (/^src$/i.test(n) && /^(IMG|SCRIPT|SOURCE|AUDIO|VIDEO)$/.test(this.tagName)) v = mapped(v, this.tagName === "IMG");
      return set.call(this, n, v);
    };
    window.Audio = function (u) { var a = document.createElement("audio"); a.preload = "auto"; if (u !== undefined) a.src = u; return a; };
    window.Audio.prototype = HTMLAudioElement.prototype;
    function css(s) { return String(s).replace(/url\(\s*(['"]?)([^'")]+)\1\s*\)/g, function (all, q, u) { var f = inside(u) ? null : find(u); return f ? 'url("' + blobUrl(f) + '")' : all; }); }
    var inner = Object.getOwnPropertyDescriptor(Element.prototype, "innerHTML");
    if (inner && inner.set) Object.defineProperty(HTMLStyleElement.prototype, "innerHTML", { configurable: true, get: inner.get, set: function (v) { inner.set.call(this, css(v)); } });
    if (window.FontFace) {
      var NF = window.FontFace;
      window.FontFace = function (n, s, d) { return new NF(n, typeof s === "string" ? css(s) : s, d || {}); };
      window.FontFace.prototype = NF.prototype;
    }
    if (window.Worklet && Worklet.prototype.addModule) {
      var add = Worklet.prototype.addModule;
      Worklet.prototype.addModule = function (u, o) {
        if (inside(u)) return add.call(this, u, o);
        var f = find(u); if (!f) { refuse(u); return Promise.reject(new Error("not in the ad: " + u)); }
        return add.call(this, blobUrl(f), o);
      };
    }
    if (window.Worker) {
      var NW = window.Worker;
      window.Worker = function (u, o) { return new NW(mapped(u), o); };
      window.Worker.prototype = NW.prototype;
    }
  }
  // A page in a frame may not take the keyboard before a touch; GameMaker tries at the start, and the browser logs an error.
  function patchFocus() {
    [window, window.HTMLElement && HTMLElement.prototype].forEach(function (o) {
      var f = o && o.focus;
      if (f) o.focus = function () { if (H.taps > 0) return f.apply(this, arguments); };
    });
  }
  // Ads run in frames where storage is forbidden or shared with other ads: saves live in memory, for this run only.
  function patchStorage() {
    function Store() { }
    function hide(n, d) { d.enumerable = false; d.configurable = true; Object.defineProperty(Store.prototype, n, d); }
    hide("getItem", { value: function (k) { return Object.prototype.hasOwnProperty.call(this, k) ? this[k] : null; } });
    hide("setItem", { value: function (k, v) { this[k] = String(v); } });
    hide("removeItem", { value: function (k) { delete this[k]; } });
    hide("clear", { value: function () { for (var k in this) delete this[k]; } });
    hide("key", { value: function (i) { var k = Object.keys(this); return i < k.length ? k[i] : null; } });
    hide("length", { get: function () { return Object.keys(this).length; } });
    ["localStorage", "sessionStorage"].forEach(function (n) { try { Object.defineProperty(window, n, { value: new Store(), configurable: true, writable: true }); } catch (e) { } });
    try { void document.cookie; } catch (e) { try { Object.defineProperty(document, "cookie", { configurable: true, get: function () { return ""; }, set: function () { } }); } catch (e2) { } }
  }

  // ---- the frame loop ----------------------------------------------------------------------------------------------
  window.alert = function (m) { console.warn("GMPlayableAds: the game wanted to show a dialog: " + String(m).slice(0, 200)); };     // a dialog stops an ad
  var nativeFrame = window.requestAnimationFrame.bind(window), held = [];
  function frame(cb) {
    return nativeFrame(function (t) {
      if (H.paused) { held.push(cb); return; }
      if (!H.frames++) H.firstFrame = performance.now();
      if (H.frames % 20 === 0) checkSize();
      H.flush();
      cb(t);
    });
  }
  function patchFrames() {
    ["requestAnimationFrame", "webkitRequestAnimationFrame"].forEach(function (n) { if (n in window) window[n] = frame; });
  }

  // ---- sound -------------------------------------------------------------------------------------------------------
  // Every context gets one volume knob before its loudspeaker: 0 until the first touch, then the ad's volume.
  var contexts = [], media = [];
  function level() { return H.taps > 0 && H.visible && !H.closed ? H.volume : 0; }
  function applySound() {
    var v = level();
    contexts.forEach(function (c) { try { c.gmpGain.gain.value = v; } catch (e) { } });
    media.forEach(function (m) { m.muted = v === 0; });
  }
  function patchSound() {
    ["AudioContext", "webkitAudioContext"].forEach(function (n) {
      var N = window[n];
      if (!N) return;
      window[n] = class extends N {
        constructor(o) {
          super(...(o === undefined ? [] : [o]));
          var g = this.createGain();
          g.gmpOut = true; g.gain.value = level(); g.connect(this.destination);
          this.gmpGain = g; contexts.push(this);
        }
        resume() { if (H.paused || H.closed) { this.gmpWake = true; return Promise.resolve(); } return super.resume(); }
      };
    });
    if (window.AudioNode) {
      var connect = AudioNode.prototype.connect;
      AudioNode.prototype.connect = function (to) {
        var a = Array.prototype.slice.call(arguments), c = this.context;
        if (!this.gmpOut && c && c.gmpGain && to === c.destination) { a[0] = c.gmpGain; connect.apply(this, a); return to; }
        return connect.apply(this, a);
      };
    }
    var play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () {
      if (media.indexOf(this) < 0) media.push(this);
      this.muted = level() === 0;
      if (H.paused) { this.gmpWake = true; return Promise.resolve(); }
      return play.apply(this, arguments);
    };
  }
  function holdSound(on) {
    contexts.forEach(function (c) {
      if (on) { c.gmpWake = c.state === "running"; if (c.gmpWake) c.suspend(); }
      else if (c.gmpWake) { c.gmpWake = false; c.resume(); }
    });
    media.forEach(function (m) {
      if (on) { m.gmpWake = !m.paused; m.pause(); }
      else if (m.gmpWake) { m.gmpWake = false; var p = m.play(); if (p && p.catch) p.catch(function () { }); }
    });
    applySound();
  }

  // ---- visible, hidden, touched, size ------------------------------------------------------------------------------
  function setVisible(why, on) {       // hidden when anyone says so: the page itself or the ad's container
    if (on) delete H.hiddenBy[why]; else H.hiddenBy[why] = 1;
    var v = Object.keys(H.hiddenBy).length === 0;
    if (v === H.visible) return;
    H.visible = v;
    if (H.closed || H.stuck) return;
    if (!v) {
      if (H.begun) emit({ type: "hidden" });
      if (booted) H.flush();
      H.paused = true;
      holdSound(true);
    } else {
      H.paused = false;
      holdSound(false);
      if (H.begun) emit({ type: "visible" });
      var h = held; held = [];
      h.forEach(frame);
    }
  }
  function touched(e) {
    if (e.isTrusted === false) return;
    var now = Date.now();
    if (/down|start/.test(e.type) && now - H.lastDown > 40) H.taps++;   // pointerdown, mousedown and touchstart are one press
    if (/down|start/.test(e.type)) H.lastDown = now;
    H.lastTap = now;
    if (H.taps === 1 && !H.sounded) { H.sounded = true; applySound(); emit({ type: "touch" }); }
    contexts.forEach(function (c) { if (c.state === "suspended" || c.state === "interrupted") { var p = c.resume(); if (p && p.catch) p.catch(function () { }); } });
  }
  H.lastDown = -1e9;
  function checkSize() {
    var w = Math.max(1, Math.round(window.innerWidth || document.documentElement.clientWidth)), h = Math.max(1, Math.round(window.innerHeight || document.documentElement.clientHeight));
    if (w === H.width && h === H.height) return;
    H.width = w; H.height = h;
    emit({ type: "size", width: w, height: h });
  }

  H.checkSize = checkSize;

  // ---- events to the game: they wait for the next frame ------------------------------------------------------------
  function emit(e) { if (queue.length < 200) queue.push(e); }
  H.flush = function () {
    while (listener && queue.length) {
      var e = queue.shift();
      try { listener(undefined, undefined, JSON.stringify(e)); } catch (x) { var t = String(x && x.message ? x.message : x); H.errors.push(t); console.error("GMPlayableAds: the event callback failed: " + t); }
    }
  };
  H.listen = function (f) { listener = f; };
  H.emit = emit;

  // ---- the store ---------------------------------------------------------------------------------------------------
  function fail(code, message) { H.failed = code; console.warn("GMPlayableAds: " + message); return false; }
  H.storeUrl = function () {
    var ios = CFG.ios || "", android = CFG.android || "", ua = navigator.userAgent;
    if (/android/i.test(ua)) return android || ios;
    if (/iphone|ipad|ipod/i.test(ua) || (/macintosh/i.test(ua) && navigator.maxTouchPoints > 1)) return ios || android;
    return android || ios;
  };
  H.setStore = function (ios, android) { if (ios) CFG.ios = String(ios); if (android) CFG.android = String(android); };
  H.openStore = function () {
    var now = Date.now(), url = H.storeUrl();
    if (now - H.lastTap > 1500) return fail("NO_TAP", "the store opens only after a tap; every network forbids the rest");
    if (CFG.secondTap && H.taps < 2) return fail("FIRST_TAP", H.network + " doesn't let the very first tap open the store");
    if (now - H.lastOpen < 700) return fail("TWICE", "the store was opened a moment ago");
    if (!url && CFG.needsUrl) return fail("NO_URL", "no store link: set \"ios\" and \"android\" in the config, or call playable_set_store");
    try {
      if (H.adapter.store(url) === false) return fail("NO_CONTAINER", "the store can't open here");
    } catch (e) { H.errors.push(String(e)); console.error("GMPlayableAds: the store call failed: " + e); H.failed = "CONTAINER_ERROR"; return false; }
    H.lastOpen = now; H.opened++; H.failed = "";
    emit({ type: "store", url: url });
    return true;
  };
  function tell(name, a) {
    var f = H.adapter && H.adapter[name];
    if (!f) return false;
    try { return f(a) !== false; } catch (e) { H.errors.push(String(e)); console.error("GMPlayableAds: " + name + " failed: " + e); return false; }
  }
  H.ready = function () { if (H.isReady) return false; H.isReady = true; clearTimeout(slow); tell("ready"); return true; };
  H.finish = function (won) { if (H.finished) return false; H.finished = true; tell("finished", !!won); return true; };
  H.retry = function () { if (!H.finished) return false; H.finished = false; tell("retry"); return true; };
  H.custom = function (name) { return tell("custom", String(name)); };

  // ---- starting ----------------------------------------------------------------------------------------------------
  var slow = 0, loaded = false;
  function glWorks() {
    try {
      var g = document.createElement("canvas").getContext("webgl"), x = g && g.getExtension("WEBGL_lose_context");
      if (x) x.loseContext();
      return !!g;
    } catch (e) { return false; }
  }
  function go() {
    if (booted || !H.begun || !loaded || !bootFn) return;
    booted = true;
    checkSize();
    if (!glWorks()) { H.fallback("this phone has no WebGL"); return; }
    var c = document.getElementById("canvas");
    if (c) c.addEventListener("webglcontextlost", function (e) { e.preventDefault(); H.fallback("the phone took the picture's memory away"); });
    slow = setTimeout(function () { console.warn("GMPlayableAds: 15 s without playable_ready()"); }, 15000);
    try { bootFn(); } catch (e) { H.errors.push(String(e)); console.error(e); H.fallback("the game didn't start"); }
  }
  // Adapters call this when the ad is on the screen; only then does the game start.
  H.begin = function () { if (H.begun) return; H.begun = true; emit({ type: "start" }); go(); };
  H.setVisible = function (on) { setVisible("container", !!on); };
  H.setVolume = function (v) { v = Math.min(1, Math.max(0, Number(v))); if (isNaN(v) || v === H.volume) return; H.volume = v; applySound(); emit({ type: "volume", volume: v }); };
  H.close = function () { if (H.closed) return; emit({ type: "close" }); if (booted) H.flush(); H.closed = true; H.paused = true; holdSound(true); };
  H.start = function (f) { bootFn = f; go(); };
  H.run = function (path) {
    var f = find(path);
    if (!f) { console.error("GMPlayableAds: the script isn't in the ad: " + path); return; }
    var s = document.createElement("script");
    s.text = text(f) + "\n//# sourceURL=" + f.path;
    document.body.appendChild(s);
  };
  // A still end card for phones without WebGL, or when the game can't start: a store button and nothing else.
  H.fallback = function (why) {
    if (H.stuck || H.closed) return;
    H.stuck = why; H.paused = true; holdSound(true);
    console.warn("GMPlayableAds: showing the still card: " + why);
    var d = document.createElement("div"), t = document.createElement("div"), b = document.createElement("div");
    d.id = "gmp_fallback"; b.id = "gmp_button";
    d.style.cssText = "position:fixed;left:0;top:0;right:0;bottom:0;z-index:99;display:flex;flex-direction:column;align-items:center;justify-content:center;font-family:sans-serif;font-weight:bold;text-align:center;color:#fff;background:" + (CFG.color || "#1b2440");
    t.style.cssText = "font-size:9vmin;margin:0 6vmin 8vmin"; t.textContent = CFG.title || "";
    b.style.cssText = "font-size:7vmin;padding:4vmin 10vmin;border-radius:99px;background:#ffc533;color:#222;cursor:pointer"; b.textContent = CFG.button || "Play now";
    b.addEventListener("click", function () { H.taps = Math.max(H.taps, 2); H.lastTap = Date.now(); H.openStore(); });
    d.appendChild(t); d.appendChild(b); document.body.appendChild(d);
    H.ready(); H.finish(false);
  };
  H.init = function (adapter) {
    H.adapter = adapter;
    unpack(); patchLoading(); patchStorage(); patchFocus(); patchFrames(); patchSound();
    ["pointerdown", "pointerup", "touchstart", "touchend", "mousedown", "mouseup", "keydown"].forEach(function (n) { window.addEventListener(n, touched, { capture: true, passive: true }); });
    window.addEventListener("resize", checkSize);
    window.addEventListener("orientationchange", function () { setTimeout(checkSize, 60); });
    document.addEventListener("visibilitychange", function () { setVisible("page", !document.hidden); });
    if (document.hidden) setVisible("page", false);
    window.addEventListener("error", function (e) { H.errors.push(e.message || "error"); });
    window.addEventListener("load", function () { loaded = true; go(); });
    if (adapter.init) adapter.init(H); else H.begin();
  };
  return H;
})();
