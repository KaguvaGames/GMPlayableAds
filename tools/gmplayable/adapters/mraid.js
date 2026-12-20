// MRAID 2 and 3: AppLovin, Unity Ads and every other container that gives the page an "mraid" object.
GMPlayable.init((function () {
  var H, m, tries = 0;
  function see(on) { H.setVisible(on); if (on) H.begin(); }
  function ready() {
    function on(n, f) { try { m.addEventListener(n, f); } catch (e) { } }
    on("viewableChange", function (v) { see(v === true || v === "true"); });
    on("stateChange", function (s) { if (s === "hidden") H.setVisible(false); });
    on("sizeChange", function () { H.checkSize(); });
    var v3 = false, now = true;
    try { v3 = parseFloat(m.getVersion()) >= 3; } catch (e) { }
    if (v3) {
      on("exposureChange", function (p) { see(p > 0); });
      on("audioVolumeChange", function (p) { H.setVolume(p === null || p === undefined ? 1 : p / 100); });
    }
    try { now = m.isViewable(); } catch (e) { }
    if (now) see(true);
  }
  function look() {
    m = window.mraid;
    if (!m) { if (++tries < 30) setTimeout(look, 100); else { console.warn("GMPlayableAds: no mraid object here; the game starts without an ad container"); H.begin(); } return; }
    var s = "default"; try { s = m.getState(); } catch (e) { }
    if (s === "loading") m.addEventListener("ready", ready); else ready();
  }
  return {
    init: function (h) { H = h; look(); },
    store: function (url) { if (window.mraid) mraid.open(url); else window.open(url, "_blank"); }
  };
})());
