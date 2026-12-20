// TikTok and TikTok Ad Network (Pangle): their SDK, loaded by the page, opens the store.
GMPlayable.init({
  store: function () {
    if (typeof window.openAppStore !== "function") { console.warn("GMPlayableAds: openAppStore isn't here (no network?)"); return false; }
    window.openAppStore();
  }
});
