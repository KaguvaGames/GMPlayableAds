// Mintegral: the container calls gameStart and gameClose; the game calls install, gameReady, gameEnd and gameRetry.
function gameStart() { GMPlayable.emit({ type: "play" }); }
function gameClose() { GMPlayable.close(); }
GMPlayable.init({
  store: function () {
    if (!window.install) { console.warn("GMPlayableAds: window.install isn't here (it exists only inside Mintegral's ad)"); return false; }
    window.install && window.install();
  },
  ready: function () { window.gameReady && window.gameReady(); },
  finished: function () { window.gameEnd && window.gameEnd(); },
  retry: function () { window.gameRetry && window.gameRetry(); },
  custom: function (name) {            // at most 5, described in action.json (the config's "events")
    var n = (GMPlayable.config.events || []).indexOf(name) + 1;
    if (!n || !window.HttpAPI) return false;
    window.HttpAPI.sendPoint("action&action=" + n);
  }
});
