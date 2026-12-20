"""Turns a GameMaker HTML5 export into one file per ad network."""
import base64
import fnmatch
import glob
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import zlib

from . import networks, png

HERE = os.path.dirname(os.path.abspath(__file__))
TYPES = {".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json", ".wasm": "application/wasm", ".png": "image/png", ".jpg": "image/jpeg",
         ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml", ".ogg": "audio/ogg", ".mp3": "audio/mpeg",
         ".wav": "audio/wav", ".m4a": "audio/mp4", ".mp4": "video/mp4", ".webm": "video/webm", ".ttf": "font/ttf", ".otf": "font/otf",
         ".woff": "font/woff", ".woff2": "font/woff2", ".css": "text/css", ".txt": "text/plain", ".ini": "text/plain", ".csv": "text/csv",
         ".xml": "text/xml", ".html": "text/html"}
SOUNDS = (".ogg", ".mp3", ".wav", ".m4a")
NEVER = ["favicon.ico", "*/favicon.ico", "html5game/splash.png", "igor.output.manifest", "options.ini", "html5game/builtinfonts/*", "*.map"]
DEFAULTS = {
    "name": "", "title": "", "button": "Play now", "color": "#1b2440", "ios": "", "android": "", "orientation": "both",
    "networks": networks.DEFAULT, "out": "", "pictures": "256", "keep_pictures": [], "sound_kbps": 48, "sound_mono": True, "sound_rate": 32000,
    "keep_sounds": [], "ffmpeg": "", "drop": [], "strip_yoga": False, "events": [], "languages": [],
}


def say(*a):
    print(*a, flush=True)


def stop(text):
    raise SystemExit("playable: " + text)


def load_config(path, over):
    cfg = dict(DEFAULTS)
    if path:
        try:
            with open(path, encoding="utf-8-sig") as f:
                own = json.load(f)
        except (OSError, ValueError) as e:
            stop("can't read the config %s: %s" % (path, e))
        unknown = sorted(k for k in own if k not in DEFAULTS and not k.startswith("_"))
        if unknown:
            stop("the config has unknown keys: %s. Known: %s" % (", ".join(unknown), ", ".join(DEFAULTS)))
        cfg.update(own)
    cfg.update({k: v for k, v in over.items() if v is not None})
    if cfg["orientation"] not in ("both", "portrait", "landscape"):
        stop("orientation is \"both\", \"portrait\" or \"landscape\"")
    if len(cfg["events"]) > 5:
        stop("Mintegral counts at most 5 events")
    for k in ("ios", "android"):
        if cfg[k] and not re.match(r"https://[^\s\"'<>]+$", cfg[k]):
            stop("%s must be an https link to the store" % k)
    if not re.match(r"#[0-9a-fA-F]{6}$", cfg["color"]):
        stop("color is written like #1b2440")
    return cfg


def open_export(src, work):
    """A folder or a ZIP from GameMaker; gives the folder that holds the page."""
    if os.path.isfile(src):
        if not zipfile.is_zipfile(src):
            stop("%s is not a folder or a ZIP" % src)
        out = os.path.join(work, "export")
        with zipfile.ZipFile(src) as z:
            for n in z.namelist():
                if os.path.isabs(n) or ".." in n.replace("\\", "/").split("/"):
                    stop("the ZIP has an unsafe path: " + n)
            z.extractall(out)
        src = out
    if not os.path.isdir(src):
        stop("no export at " + src)
    for d, _, names in sorted(os.walk(src), key=lambda x: len(x[0])):
        pages = sorted((n for n in names if n.lower().endswith((".html", ".htm"))), key=lambda n: n != "index.html")
        for n in pages:
            with open(os.path.join(d, n), encoding="utf-8", errors="replace") as f:
                if "GameMaker_Init" in f.read():
                    return d, n
    stop("no page of a GameMaker HTML5 export in %s (a page that starts GameMaker_Init)" % src)


def read_files(root, page):
    files = {}
    for d, _, names in os.walk(root):
        for n in names:
            p = os.path.join(d, n)
            rel = os.path.relpath(p, root).replace("\\", "/")
            if rel != page:
                with open(p, "rb") as f:
                    files[rel] = f.read()
    return files


def matches(path, patterns):
    return any(fnmatch.fnmatch(path.lower(), p.lower()) for p in patterns)


def find_ffmpeg(own):
    if own:
        return own if os.path.isfile(own) else stop("no ffmpeg at " + own)
    p = shutil.which("ffmpeg")
    if p:
        return p
    where = [r"C:\ProgramData\GameMakerStudio2*\Cache\runtimes\*\bin\ffmpeg\windows\ffmpeg.exe",
             "/Users/Shared/GameMakerStudio2*/Cache/runtimes/*/bin/ffmpeg/*/ffmpeg", os.path.expanduser("~/.local/share/GameMakerStudio2*/Cache/runtimes/*/bin/ffmpeg/*/ffmpeg")]
    found = [f for w in where for f in glob.glob(w)]
    return sorted(found)[-1] if found else None      # GameMaker brings one


def shrink_sounds(files, cfg, work, notes):
    """One MP3 for each sound: every phone plays it. GameMaker's .ogg + .mp3 pairs become one file with two names."""
    alias, groups = {}, {}
    for p in files:
        stem, ext = os.path.splitext(p)
        if ext.lower() in SOUNDS:
            groups.setdefault(stem, []).append(p)
    ffmpeg = find_ffmpeg(cfg["ffmpeg"]) if groups and cfg["sound_kbps"] else None
    if groups and cfg["sound_kbps"] and not ffmpeg:
        notes.append("no ffmpeg found (GameMaker brings one; or set \"ffmpeg\"): the sounds keep their quality and size")
    for stem, group in sorted(groups.items()):
        if any(matches(p, cfg["keep_sounds"]) for p in group):
            continue
        mp3 = next((p for p in group if p.lower().endswith(".mp3")), None)
        keep = mp3 or group[0]
        if ffmpeg:
            src = max(group, key=lambda p: len(files[p]))
            a, b = os.path.join(work, "in" + os.path.splitext(src)[1]), os.path.join(work, "out.mp3")
            with open(a, "wb") as f:
                f.write(files[src])
            if os.path.exists(b):
                os.remove(b)
            r = subprocess.run([ffmpeg, "-y", "-v", "error", "-i", a, "-map_metadata", "-1", "-vn"] + (["-ac", "1"] if cfg["sound_mono"] else []) +
                               ["-ar", str(cfg["sound_rate"]), "-c:a", "libmp3lame", "-b:a", "%dk" % cfg["sound_kbps"], "-id3v2_version", "0", b], capture_output=True, text=True)
            if r.returncode or not os.path.exists(b):
                notes.append("ffmpeg could not read %s: kept as it is" % src)
            else:
                with open(b, "rb") as f:
                    new = f.read()
                if mp3 is None or len(new) < len(files[mp3]):
                    keep = mp3 or stem + ".mp3"
                    files[keep] = new
        if not keep.lower().endswith(".mp3"):
            notes.append("%s has no .mp3: iPhones older than iOS 18.4 can't play .ogg" % keep)
        for p in group:
            if p != keep:
                del files[p]
                alias[p] = keep
        if keep.lower().endswith(".mp3") and stem + ".ogg" not in files:
            alias[stem + ".ogg"] = keep                   # the runner asks for .ogg first where the browser plays it
    return alias


def shrink_pictures(files, cfg, notes):
    for p in sorted(files):
        if not p.lower().endswith(".png") or len(files[p]) < 2048 or matches(p, cfg["keep_pictures"]):
            continue
        old = files[p]
        got = png.to_256(old)
        if not got:
            notes.append("%s: not a kind of PNG this tool reads; kept" % p)
        elif len(got[0]) < len(old):
            files[p] = got[0]
            if got[1] > 6:
                notes.append("%s: 256 colours change it visibly (mean error %.1f of 255); look at it, or list it in \"keep_pictures\"" % (p, got[1]))


def strip_yoga(js, notes):
    """Takes out Yoga, the layout engine (a WebAssembly blob) behind UI layers and flexpanel_*."""
    end = js.find("///NO_OBFUSCATE_END", max(0, js.find("base64,AGFzb")))
    use = re.search(r"const (\w+)\s*=\s*require\('/yoga-wasm-base64-csm\.js'\);", js)
    start = js.rfind("require=(function(){", 0, end) if end > 0 else -1
    call = re.search(r"(async function \w+\(\)\s*\{)(\w+\s*=\s*await %s\(\);)" % re.escape(use.group(1)), js) if use else None
    if start < 0 or not call or end - start > 400000:
        notes.append("strip_yoga: this runner looks different; nothing was taken out")
        return js
    js = js[:call.start(2)] + "if(!%s)return;" % use.group(1) + js[call.start(2):]
    js = js[:use.start()] + "const %s=null;" % use.group(1) + js[use.end():]
    return js[:start] + js[end:]


def pack_data(files, alias):
    """4 bytes: length of the list; the list as JSON; then each file, squeezed when that helps."""
    table, body = [], []
    sizes = {}
    for p in sorted(files):
        raw = files[p]
        z = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
        small = z.compress(raw) + z.flush()
        use = small if len(small) < len(raw) * 0.97 else None
        table.append([p, TYPES.get(os.path.splitext(p)[1].lower(), "application/octet-stream"), len(raw), len(use) if use else 0, ""])
        body.append(use or raw)
        sizes[p] = len(use or raw)
    for a in sorted(alias):
        table.append([a, "", 0, 0, alias[a]])
    head = json.dumps(table, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return len(head).to_bytes(4, "little") + head + b"".join(body), sizes


def js_string(v):
    return json.dumps(v, ensure_ascii=False).replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def slim(js):
    return "\n".join(x for x in re.sub(r"^/\*.*?\*/\n", "", js, flags=re.S).split("\n") if x.strip() and not x.lstrip().startswith("//"))


def template(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return f.read()


class Page:
    """GameMaker's page without its scripts, and the scripts in their order."""

    def __init__(self, root, page, files, notes):
        with open(os.path.join(root, page), encoding="utf-8-sig", errors="replace") as f:
            t = f.read()
        self.scripts, self.first = [], None
        started = False
        for m in re.finditer(r"<script\b([^>]*)>(.*?)</script\s*>", t, re.S | re.I):
            src = re.search(r"""\bsrc\s*=\s*["']?([^"'\s>]+)""", m.group(1), re.I)
            if src:
                u = re.sub(r"[?#].*$", "", html.unescape(src.group(1)))
                if re.match(r"([a-z]+:)?//", u, re.I):
                    notes.append("left out a script from the network: " + u)
                    continue
                u = re.sub(r"^(\./)+", "", u)
                if u not in files:
                    stop("the page wants %s, which isn't in the export" % u)
                self.scripts.append("GMPlayable.run(%s);" % js_string(u))
                self.first = self.first or u
            else:
                code = m.group(2).strip()
                new = re.sub(r"window\.onload\s*=\s*GameMaker_Init\s*;?", "GMPlayable.start(function () { GameMaker_Init(); });", code)
                started = started or new != code
                if new:
                    self.scripts.append(new.replace("</script", "<\\/script"))
        if not started:
            stop("the page doesn't start the game with \"window.onload = GameMaker_Init\"; a custom index.html must keep that line")
        self.mains = [re.search(r'"(.*)"', s).group(1) for s in self.scripts if s.startswith("GMPlayable.run(")]
        t = re.sub(r"<script\b[^>]*>.*?</script\s*>", "", t, flags=re.S | re.I)
        t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
        t = re.sub(r"<link\b[^>]*\bicon\b[^>]*>", "", t, flags=re.I)

        def sheet(m):
            u = re.search(r"""href\s*=\s*["']?([^"'\s>]+)""", m.group(0), re.I)
            f = re.sub(r"[?#].*$", "", u.group(1)) if u else ""
            if "stylesheet" in m.group(0).lower() and f in files:
                return "<style>%s</style>" % files.pop(f).decode("utf-8", "replace")
            notes.append("left out a <link> to " + f)
            return ""
        t = re.sub(r"<link\b[^>]*>", sheet, t, flags=re.I)

        def picture(m):
            f = re.sub(r"[?#].*$", "", m.group(2))
            if f not in files:
                return m.group(0)
            return m.group(1) + "data:%s;base64,%s" % (TYPES.get(os.path.splitext(f)[1].lower(), "image/png"), base64.b64encode(files[f]).decode())
        t = re.sub(r"""(<img\b[^>]*\bsrc\s*=\s*["'])([^"']+)""", picture, t, flags=re.I)
        head = re.search(r"<head\b[^>]*>(.*?)</head>", t, re.S | re.I)
        body = re.search(r"<body\b([^>]*)>(.*)</body>", t, re.S | re.I)
        if not head or not body:
            stop("the page has no <head> or <body>")
        self.styles = "".join(re.findall(r"<style\b[^>]*>.*?</style>", head.group(1), re.S | re.I))
        self.styles = re.sub(r"/\*.*?\*/", "", self.styles, flags=re.S)
        self.styles = re.sub(r"\s+", " ", self.styles)
        self.body_tag, self.body = body.group(1), re.sub(r"\n\s*\n+", "\n", re.sub(r"\s*/>", ">", body.group(2))).strip()
        for u in set(re.findall(r"""(?:src|href|url)\s*[=(]\s*["']?((?:https?:)?//[^"'\s)>]+)""", self.styles + self.body, re.I)):
            notes.append("the page still points to the network: " + u)


def build_page(page, net, cfg, blob, file):
    n = networks.NETWORKS[net]
    side = cfg["orientation"]
    web = {"network": net, "title": cfg["title"], "button": cfg["button"], "color": cfg["color"]}
    if n.get("needs_url"):
        web.update(ios=cfg["ios"], android=cfg["android"], needsUrl=True)
    if n.get("second_tap"):
        web["secondTap"] = True
    if cfg["events"]:
        web["events"] = cfg["events"]
    head = ['<meta charset="utf-8">', '<meta name="viewport" content="width=device-width,user-scalable=no,initial-scale=1.0,minimum-scale=1.0,maximum-scale=1.0">']
    if n.get("size_meta"):
        head.append('<meta name="ad.orientation" content="%s">' % {"both": "portrait,landscape"}.get(side, side))
        head.append('<meta name="ad.size" content="%s">' % ("width=480,height=320" if side == "landscape" else "width=320,height=480"))
    if n.get("head"):
        head.append('<script type="text/javascript" src="%s"></script>' % n["head"])
    if n.get("mraid_tag"):
        head.append('<script src="mraid.js"></script>')
    head.append("<title>%s</title>" % html.escape(cfg["title"] or cfg["name"]))
    head.append(page.styles)
    head.append("<style>html,body{width:100%;height:100%;overflow:hidden;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none}canvas{display:block}</style>")
    tail, extra = [], {}
    if n.get("body"):
        tail.append('<script src="%s"></script>' % n["body"])
    step = 3 * 256 * 1024                                     # whole base64 groups
    parts = [base64.b64encode(blob[i:i + step]).decode() for i in range(0, len(blob), step)]
    tail.append("<script>window.GMPLAYABLE_CONFIG=%s;window.GMPLAYABLE_DATA=[];</script>" % js_string(web))
    for i, part in enumerate(parts):
        line = 'GMPLAYABLE_DATA.push("%s");' % part
        if n.get("split"):
            extra["game%d.js" % (i + 1)] = line.encode()
            tail.append('<script src="game%d.js"></script>' % (i + 1))
        else:
            tail.append("<script>%s</script>" % line)
    tail.append("<script>%s\n</script>" % slim(template("web/host.js")))
    tail.append("<script>%s\n</script>" % slim(template("adapters/%s.js" % n["adapter"])))
    tail += ["<script>%s</script>" % s for s in page.scripts]
    text = "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n%s\n</head>\n<body%s>\n%s\n%s\n</body>\n</html>\n" % ("\n".join(head), page.body_tag, page.body, "\n".join(tail))
    main = n.get("main", "").format(file=file)
    out = {main or file + ".html": text.encode("utf-8")}
    out.update(extra)
    if n.get("tiktok_config"):
        c = {"playable_orientation": {"both": 0, "portrait": 1, "landscape": 2}[side]}
        if cfg["languages"]:
            c["playable_languages"] = cfg["languages"]
        out["config.json"] = json.dumps(c).encode()
    if n.get("events") and cfg["events"]:
        out[os.path.dirname(main) + "/action.json"] = json.dumps({"action%d" % (i + 1): e for i, e in enumerate(cfg["events"])}, indent=1).encode()
    return out


def write_zip(path, files):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for n in sorted(files):
            i = zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0))     # the same input gives the same file
            i.compress_type = zipfile.ZIP_DEFLATED
            i.external_attr = 0o644 << 16
            z.writestr(i, files[n])


def kb(n):
    return "%.0f KB" % (n / 1000) if n < 1000000 else "%.2f MB" % (n / 1000000)


def pack(src, cfg):
    names = networks.pick(cfg["networks"])
    notes = []
    with tempfile.TemporaryDirectory(prefix="gmplayable") as work:
        root, index = open_export(src, work)
        files = read_files(root, index)
        before = {p: len(b) for p, b in files.items()}
        page = Page(root, index, files, notes)
        cfg["name"] = cfg["name"] or os.path.splitext(os.path.basename(page.mains[-1] if page.mains else "game"))[0]
        cfg["title"] = cfg["title"] or cfg["name"]
        out = cfg["out"] or os.path.join(os.getcwd(), "playables")
        drop = [p for p in files if matches(p, NEVER + cfg["drop"])]
        for p in drop:
            del files[p]
        if cfg["strip_yoga"]:
            for m in page.mains:
                if m in files and b"base64,AGFzb" in files[m]:
                    files[m] = strip_yoga(files[m].decode("utf-8-sig"), notes).encode("utf-8")
        for p in files:
            if p.lower().endswith(".js") and files[p][:3] == b"\xef\xbb\xbf":
                files[p] = files[p][3:]
        alias = shrink_sounds(files, cfg, work, notes)
        if str(cfg["pictures"]) == "256":
            shrink_pictures(files, cfg, notes)
        blob, packed = pack_data(files, alias)
    if not (cfg["ios"] or cfg["android"]):
        notes.append("no store links: set \"ios\" and \"android\"; AppLovin and Unity need them to open the store")
    say("\nWhat takes the space (inside the ad, before the text coding that adds a third):")
    say("  %-46s %10s %10s" % ("file", "export", "in the ad"))
    rows = sorted(packed, key=lambda p: -packed[p])
    for p in rows[:14]:
        was = before.get(p, 0) or max((before.get(a, 0) for a in alias if alias[a] == p), default=0)
        say("  %-46s %10s %10s" % (p[-46:], kb(was), kb(packed[p])))
    if len(rows) > 14:
        say("  %-46s %10s %10s" % ("%d smaller files" % (len(rows) - 14), kb(sum(before.get(p, 0) for p in rows[14:])), kb(sum(packed[p] for p in rows[14:]))))
    if drop:
        say("  %-46s %10s %10s" % ("left out: " + ", ".join(sorted(os.path.basename(p) for p in drop))[:36], kb(sum(before[p] for p in drop)), "0"))
    say("  %-46s %10s %10s" % ("all", kb(sum(before.values())), kb(len(blob))))
    os.makedirs(out, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_]+", "_", cfg["name"]).strip("_") or "playable"
    results, bad = [], 0
    say("\nFiles for the networks, in %s:" % out)
    for net in names:
        n = networks.NETWORKS[net]
        file = "%s_%s" % (safe, net.replace("-", "_"))
        made = build_page(page, net, cfg, blob, file)
        path = os.path.join(out, file + (".zip" if n["format"] == "zip" else ".html"))
        if n["format"] == "zip":
            write_zip(path, made)
        else:
            with open(path, "wb") as f:
                f.write(next(iter(made.values())))
        size, limit = os.path.getsize(path), n["limit"]
        main = len(made[n.get("main", "").format(file=file) or file + ".html"])
        wrong = ""
        if limit and size > limit:
            wrong = "TOO BIG by " + kb(size - limit)
        if n.get("html_limit") and main > n["html_limit"]:
            wrong = "the page inside is TOO BIG: " + kb(main)
        if wrong and n.get("instead") in names:
            wrong += " (use %s)" % n["instead"]
        elif wrong:
            bad += 1
        say("  %-34s %9s of %-8s %s" % (os.path.basename(path), kb(size), kb(limit) if limit else "any", wrong or "ok"))
        results.append({"network": net, "path": path, "size": size, "limit": limit, "ok": not wrong})
    for x in notes:
        say("  note: " + x)
    with open(os.path.join(out, "playables.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"name": cfg["name"], "orientation": cfg["orientation"], "files": [dict(r, path=os.path.basename(r["path"])) for r in results], "notes": notes}, f, indent=1)
    return results, bad


def main_pack(args):
    over = {"out": args.out, "name": args.name, "networks": args.networks.split(",") if args.networks else None}
    cfg = load_config(args.config, over)
    if args.keep_pictures:
        cfg["pictures"] = "keep"
    results, bad = pack(args.export, cfg)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit("run tools/playable.py")
