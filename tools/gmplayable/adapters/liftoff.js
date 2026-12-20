// Liftoff (formerly Vungle). Their own pages could not be read (docs/NETWORKS.md): this uses the first way it finds.
GMPlayable.init({
  init: function (H) {
    window.addEventListener("message", function (e) {
      if (e.data === "ad-event-pause") H.setVisible(false);
      if (e.data === "ad-event-resume") H.setVisible(true);
      if (e.data === "ad-event-close") H.close();
    });
    H.begin();
  },
  store: function () {
    if (window.Liftoff && window.Liftoff.open) window.Liftoff.open();
    else if (window.mraid) window.mraid.open();
    else parent.postMessage("download", "*");
  },
  finished: function () { parent.postMessage("complete", "*"); }
});
