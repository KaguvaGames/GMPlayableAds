// No ad network: to show the playable on a web page or to a client.
GMPlayable.init({ store: function (url) { if (!url) return false; window.open(url, "_blank"); } });
