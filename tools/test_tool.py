#!/usr/bin/env python3
"""Tests of the packer with made-up exports, good and broken; no browser needed.   python tools/test_tool.py"""
import contextlib
import io
import json
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gmplayable import check, networks, pack, png  # noqa: E402

PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"/><link rel="shortcut icon" href="favicon.ico"/><style>canvas{margin:0}</style></head>
<body><div class="gm4html5_div_class"><canvas id="canvas" width="64" height="64"></canvas></div>
<script type="text/javascript" src="html5game/Game.js?ABC=123"></script>%s<script>window.onload = GameMaker_Init;</script></body></html>"""
good = bad = 0


def ok(cond, what):
    global good, bad
    good, bad = good + bool(cond), bad + (not cond)
    print(("ok    " if cond else "FAIL  ") + what)


def picture(w, h, f, kind=6):
    """A PNG from f(x, y) -> its bytes."""
    rows = b"".join(b"\0" + b"".join(bytes(f(x, y)) for x in range(w)) for y in range(h))

    def part(n, d):
        return struct.pack(">I", len(d)) + n + d + struct.pack(">I", zlib.crc32(n + d))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, kind, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b"")


def export(root, extra="", files=None, page=None):
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(os.path.join(root, "html5game"))
    rnd = random.Random(1)
    all_files = {"index.html": (page or PAGE % extra).encode(), "favicon.ico": b"icon", "html5game/splash.png": b"x" * 900,
                 "html5game/Game.js": ("function GameMaker_Init(){/*</script>*/}\n" * 40).encode(),
                 "html5game/Game_texture_0.png": picture(64, 64, lambda x, y: (x * 4, y * 4, rnd.randrange(256), 255)),
                 "words ñ.txt": "hola".encode()}
    all_files.update(files or {})
    for n, b in all_files.items():
        p = os.path.join(root, n)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(b)
    return root


def run(src, **cfg):
    """(results, number too big, text) or the message it stopped with"""
    c = dict(pack.DEFAULTS, ios="https://a.b/c", android="https://a.b/d", **cfg)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            r = pack.pack(src, c)
        except SystemExit as e:
            return None, 0, str(e)
    return r[0], r[1], out.getvalue()


def config(text, work):
    p = os.path.join(work, "c.json")
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    try:
        return pack.load_config(p, {})
    except SystemExit as e:
        return str(e)


def main():
    work = tempfile.mkdtemp(prefix="gmplayable_test")
    try:
        src, out = os.path.join(work, "e"), os.path.join(work, "o")
        r, big, text = run(export(src), out=out, networks=["all"])
        ok(r and len(r) == len(networks.NETWORKS) and big == 0, "a small export gives a file for every network")
        quiet = io.StringIO()
        for x in r or []:
            with contextlib.redirect_stdout(quiet):
                rep = check.Report(x["network"])
                check.check_files(x["path"], x["network"], rep)
            ok(rep.bad == 0, "its file passes the checks: " + x["network"] + "".join(" [%s %s]" % (b, c) for a, b, c in rep.lines if a is False))
        first = {x["path"]: open(x["path"], "rb").read() for x in r or []}
        run(src, out=out, networks=["all"])
        ok(all(open(p, "rb").read() == b for p, b in first.items()), "the same export gives the same files")
        with open(next(x["path"] for x in r if x["network"] == "applovin"), encoding="utf-8") as f:
            html = f.read()
        ok("favicon" not in html and "splash" not in html, "favicon and splash are left out")
        ok(html.count("</script>") == html.count("<script"), "a </script> in the game's code doesn't end the page's script")

        z = os.path.join(work, "e.zip")
        with zipfile.ZipFile(z, "w") as f:
            for d, _, names in os.walk(src):
                for n in names:
                    f.write(os.path.join(d, n), "folder/" + os.path.relpath(os.path.join(d, n), src))
        ok(run(z, out=out, networks=["unity"])[0], "an export as a ZIP, inside a folder")
        with zipfile.ZipFile(z, "a") as f:
            f.writestr("../evil.txt", "x")
        ok("unsafe path" in run(z, out=out)[2] and not os.path.exists(os.path.join(work, "evil.txt")), "a ZIP that writes outside its folder is refused")

        # broken exports
        ok("no export at" in run(os.path.join(work, "nothing"))[2], "a folder that isn't there")
        with open(os.path.join(work, "x.zip"), "wb") as f:
            f.write(b"PK\x03\x04 not really")
        ok("not a folder or a ZIP" in run(os.path.join(work, "x.zip"))[2], "a ZIP that isn't one")
        ok("no page" in run(export(src, page="<html><body>hi</body></html>"))[2], "a page that isn't GameMaker's")
        ok("window.onload" in run(export(src, page=(PAGE % "").replace("window.onload = GameMaker_Init", "setTimeout(GameMaker_Init, 9)")))[2], "a page that starts the game in its own way")
        os.remove(os.path.join(export(src), "html5game", "Game.js"))
        ok("isn't in the export" in run(src)[2], "the game's script is missing")
        ok("left out a script from the network: https://x.y/z.js" in run(export(src, '<script src="https://x.y/z.js"></script>'), out=out)[2], "a script from outside is left out, and said")
        r, big, text = run(export(src, files={"html5game/Game_texture_0.png": b"\x89PNG broken" * 400, "a.ogg": b"OggS broken" * 99}), out=out, networks=["web"])
        ok(r and "kept" in text, "a broken picture and a broken sound are kept as they are, and said")
        ok(run(export(src, files={"empty.txt": b""}), out=out, networks=["web"])[0], "an empty file")

        # too big
        noise = random.Random(2)
        r, big, text = run(export(src, files={"big.bin": noise.randbytes(2600000)}), out=out, networks=["meta", "meta-zip", "applovin"])
        got = {x["network"]: x["ok"] for x in r}
        ok(got == {"meta": False, "meta-zip": True, "applovin": True} and big == 0 and "use meta-zip" in text, "2.6 MB: too big for Meta's HTML, and meta-zip is named")
        r, big, text = run(export(src, files={"big.bin": noise.randbytes(5500000)}), out=out, networks=["google", "unity"])
        ok(big == 2 and text.count("TOO BIG") == 2, "5.5 MB: too big for everyone")
        with contextlib.redirect_stdout(quiet):
            rep = check.Report("big")
            check.check_files(r[0]["path"], "google", rep)
        ok(rep.bad >= 1, "the checker says it too")
        shutil.rmtree(src)

        # the config
        ok("can't read the config" in str(config("{ nope", work)), "a config that isn't JSON")
        ok("unknown keys: colour" in str(config('{"colour": "#ffffff"}', work)), "an unknown key")
        ok("https link" in str(config('{"ios": "http://a.b"}', work)), "a link without https")
        ok("https link" in str(config('{"android": "https://a.b/\\"><script>"}', work)), "a link with quotes")
        ok("orientation" in str(config('{"orientation": "up"}', work)), "a wrong orientation")
        ok("at most 5" in str(config('{"events": ["1","2","3","4","5","6"]}', work)), "six events")
        ok("written like" in str(config('{"color": "red"}', work)), "a wrong colour")
        ok(isinstance(config('{"_note": "hi", "ios": "https://a.b"}', work), dict), "a comment key")
        ok(re.search("no network", run(export(src), networks=["moon"])[2]), "an unknown network")
        ok("ironSource" in run(src, networks=["ironsource"])[2], "ironSource is explained")
        r, _, _ = run(src, out=out, networks=["web"], title="</script><b>\"'\u2028")
        with open(r[0]["path"], encoding="utf-8") as f:
            page = f.read()
        ok("</script><b>" not in page, "a title with tags and quotes")
        r, _, _ = run(src, out=out, networks=["mintegral"], name="Mi Juego! 2", events=["jump"])
        ok(os.path.basename(r[0]["path"]) == "Mi_Juego_2_mintegral.zip" and "Mi_Juego_2_mintegral/action.json" in zipfile.ZipFile(r[0]["path"]).namelist(), "a name with spaces; Mintegral's events")

        # pictures
        for kind, n in ((0, 1), (2, 3), (4, 2), (6, 4)):
            data = picture(40, 30, lambda x, y: [(x * 6 + i * 40) % 256 for i in range(n)], kind)
            w, h, px = png.decode(data)
            small = png.to_256(data)
            same = small and png.decode(small[0])
            ok((w, h, len(px)) == (40, 30, 4800) and same and bytes(same[2]) == bytes(px), "a PNG of kind %d with few colours stays exactly the same" % kind)
        clear = picture(64, 64, lambda x, y: (x * 4, y * 4, (x * y) % 256, 0 if x < 32 else 255))
        _, _, px = png.decode(png.to_256(clear)[0])
        ok(all(px[(y * 64 + x) * 4 + 3] == (0 if x < 32 else 255) for y in range(64) for x in range(64)), "256 colours keep clear and solid pixels clear and solid")

        # the unpacker in the page against Python's deflate
        node = shutil.which("node")
        if node:
            code = "var window=globalThis;window.requestAnimationFrame=function(){};" + pack.template("web/host.js").replace("window.GMPlayable = (", "var G = (") + \
                ";var z=require('zlib'),n=0;for(var s of [0,1,300,70000,900000])for(var l of [1,6,9])for(var k=0;k<3;k++){var b=Buffer.alloc(s);for(var i=0;i<s;i++)b[i]=k==0?i%7:k==1?(i*i>>5)&255:Math.random()*256;" \
                "var o=G.inflate(new Uint8Array(z.deflateRawSync(b,{level:l})),s);if(Buffer.compare(Buffer.from(o),b))throw 1;n++}" \
                "try{G.inflate(new Uint8Array([7,7,7]),50);console.log('no error')}catch(e){console.log(n)}"
            p = os.path.join(work, "t.js")
            with open(p, "w", encoding="utf-8") as f:
                f.write(code)
            q = subprocess.run([node, p], capture_output=True, text=True)
            ok(q.stdout.strip() == "45", "the page's unpacker: 45 round trips, and broken data is refused %s" % q.stderr[:300])
        else:
            print("skip  the page's unpacker (needs node)")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("RESULT=%s passed %d failed %d" % ("FAIL" if bad else "PASS", good, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
