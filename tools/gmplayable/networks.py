"""The ad networks: what each one accepts. Every rule has its page and the day it was read in docs/NETWORKS.md.
Change a rule here when a network changes it; nothing else needs to know."""

MB = 1000 * 1000                       # networks write "5 MB"; the smaller meaning is the safe one

EXITAPI = "https://tpc.googlesyndication.com/pagead/gadgets/html5/api/exitapi.js"
TIKTOK_SDK = "https://sf16-muse-va.ibytedtos.com/obj/union-fe-nc-i18n/playable/sdk/playable-sdk.js"

# format       "html": one file.  "zip": <main> inside a ZIP.
# adapter      tools/gmplayable/adapters/<name>.js, and the stand-in for the container in mocks/<name>.js
# limit        bytes of the file that is uploaded; html_limit: of the page inside a ZIP
# split        the data goes to its own .js files in the ZIP, so the page stays small
# second_tap   the first tap of all may not open the store
# needs_url    the network wants the store link from the game
# head, body   the network's own script: the only thing that may come from outside
# calls        what the container must hear during a run: "ready", "finished" ("store" always)
# landscape    False: portrait only
NETWORKS = {
    "applovin": dict(title="AppLovin", adapter="mraid", format="html", limit=5 * MB, second_tap=True, needs_url=True),
    "unity": dict(title="Unity Ads", adapter="mraid", format="html", limit=5 * MB, second_tap=True, needs_url=True),
    "google": dict(title="Google Ads (App campaigns)", adapter="google", format="zip", main="index.html", limit=5 * MB, max_files=512,
                   head=EXITAPI, size_meta=True, types=(".css", ".js", ".html", ".gif", ".png", ".jpeg", ".svg"), sandbox=True),
    "meta": dict(title="Meta, one HTML file", adapter="fbplayable", format="html", limit=2 * MB, no_mraid=True, instead="meta-zip"),
    "meta-zip": dict(title="Meta, ZIP", adapter="fbplayable", format="zip", main="index.html", limit=5 * MB, html_limit=2 * MB, max_files=100, split=True, no_mraid=True),
    "mintegral": dict(title="Mintegral", adapter="mintegral", format="zip", main="{file}/{file}.html", limit=5 * MB, calls=("ready", "finished"), strict_names=True, events=True),
    "tiktok": dict(title="TikTok and TikTok Ad Network (Pangle)", adapter="tiktok", format="zip", main="index.html", limit=5 * MB, body=TIKTOK_SDK, tiktok_config=True, no_mraid=True),
    "liftoff": dict(title="Liftoff (formerly Vungle)", adapter="liftoff", format="zip", main="ad.html", limit=5 * MB, calls=("finished",), unconfirmed=True),
    "moloco": dict(title="Moloco", adapter="fbplayable", format="html", limit=5 * MB, no_mraid=True),
    "mraid": dict(title="any MRAID 2 or 3 container", adapter="mraid", format="html", limit=5 * MB, second_tap=True, needs_url=True, mraid_tag=True),
    "web": dict(title="a web page (no ad network)", adapter="web", format="html", limit=0, needs_url=True),
}
ALIASES = {"facebook": "meta", "pangle": "tiktok", "vungle": "liftoff", "axon": "applovin"}
CLOSED = {
    "ironsource": "ironSource Ads stopped serving advertisers on 2026-04-30 and the ironSource Exchange closes on 2026-12-31 "
                  "(https://unity.com/products/ironsource-ads-sunset). Use \"unity\".",
}
DEFAULT = ["applovin", "unity", "google", "meta", "meta-zip", "mintegral", "tiktok", "liftoff", "moloco"]


def pick(names):
    out = []
    for n in names or DEFAULT:
        n = ALIASES.get(n.strip().lower(), n.strip().lower())
        if n == "all":
            out += [x for x in NETWORKS if x not in out]
        elif n in CLOSED or n == "levelplay":
            raise SystemExit("playable: " + CLOSED["ironsource"])
        elif n not in NETWORKS:
            raise SystemExit("playable: no network \"%s\"; there are %s" % (n, ", ".join(NETWORKS)))
        elif n not in out:
            out.append(n)
    return out
