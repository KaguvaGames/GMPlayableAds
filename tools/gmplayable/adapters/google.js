// Google Ads (App campaigns): exitapi.js, loaded by the page's head, opens the store.
GMPlayable.init({
  store: function () {
    if (typeof ExitApi === "undefined") { console.warn("GMPlayableAds: ExitApi isn't here (no network?)"); return false; }
    ExitApi.exit();
  }
});
