// Meta and Moloco: one call for the store button; the network knows the link.
GMPlayable.init({
  store: function () {
    if (typeof FbPlayableAd === "undefined") { console.warn("GMPlayableAds: FbPlayableAd isn't here (it exists only inside the network's ad)"); return false; }
    FbPlayableAd.onCTAClick();
  }
});
