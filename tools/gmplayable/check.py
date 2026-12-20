"""Plays each finished ad in a headless browser that has no network, inside a stand-in for the network's container,
and tests the network's rules. What only the real network can tell is listed in TESTING.md."""
import json
import os
import pathlib
import random
import re
import shutil
import tempfile
import time
import zipfile

from . import networks, png
from .browser import Browser, Server, find_browser, open_browser

HERE = os.path.dirname(os.path.abspath(__file__))
AGENTS = {"android": "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Mobile Safari/537.36",
          "iphone": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1"}
# listens behind everything that reaches the loudspeaker
PROBE = r"""(function () {
  if (!window.AudioNode) return;
  var connect = AudioNode.prototype.connect, all = [];
  AudioNode.prototype.connect = function (to) {
    var c = this.context;
    if (c && to === c.destination) {
      if (!c.__probe) { c.__probe = c.createAnalyser(); c.__probe.fftSize = 2048; all.push(c.__probe); }
      connect.call(this, c.__probe);
    }
    return connect.apply(this, arguments);
  };
  window.__loud = function () { var m = 0; all.forEach(function (a) { if (a.context.state !== "running") return; var d = new Float32Array(a.fftSize); a.getFloatTimeDomainData(d); for (var i = 0; i < d.length; i++) m = Math.max(m, Math.abs(d[i])); }); return m; };
  window.__soundStates = function () { return all.map(function (a) { return a.context.state; }).join(","); };
})();"""


class Report:
    def __init__(self, title):
        self.title, self.lines, self.bad = title, [], 0

    def check(self, ok, text, detail=""):
        self.lines.append((bool(ok), text, detail))
        if not ok:
            self.bad += 1
        print("  %s %s%s" % ("ok  " if ok else "FAIL", text, (": " + str(detail)) if detail not in ("", None) else ""), flush=True)
        return ok

    def note(self, text):
        self.lines.append((None, text, ""))
        print("  note " + text, flush=True)


def which_network(path, wanted=None):
    stem = os.path.splitext(os.path.basename(path))[0].replace("-", "_")
    kinds = [k for k in networks.NETWORKS if stem == k.replace("-", "_") or stem.endswith("_" + k.replace("-", "_"))]
    return max(kinds, key=len) if kinds else None


def load(path, net, r):
    """{name: bytes}, name of the page"""
    n = networks.NETWORKS[net]
    if n["format"] == "html":
        with open(path, "rb") as f:
            return {"ad.html": f.read()}, "ad.html"
    with zipfile.ZipFile(path) as z:
        r.check(z.testzip() is None, "the ZIP is whole")
        files = {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}
    main = n["main"].format(file=os.path.splitext(os.path.basename(path))[0])
    return files, main if main in files else None


def check_files(path, net, r):
    n = networks.NETWORKS[net]
    size = os.path.getsize(path)
    if n["limit"]:
        r.check(size <= n["limit"], "size %.2f MB, at most %d MB" % (size / 1e6, n["limit"] // networks.MB))
    r.check(path.lower().endswith("." + n["format"]), "it is a ." + n["format"])
    files, main = load(path, net, r)
    if n["format"] == "zip":
        if not r.check(main, "the page is %s" % n["main"].format(file=os.path.splitext(os.path.basename(path))[0])):
            return None, None, ""
        if n.get("max_files"):
            r.check(len(files) <= n["max_files"], "%d files, at most %d" % (len(files), n["max_files"]))
        odd = [p for p in files if not re.match(r"^[A-Za-z0-9_./-]+$" if not n.get("strict_names") else r"^[A-Za-z0-9_./]+$", p)]
        r.check(not odd, "file names have only plain letters", ", ".join(odd[:3]))
        if n.get("types"):
            odd = [p for p in files if os.path.splitext(p)[1].lower() not in n["types"]]
            r.check(not odd, "only file types that the network takes", ", ".join(odd[:3]))
        if n.get("html_limit"):
            r.check(len(files[main]) <= n["html_limit"], "the page itself is %.2f MB, at most %d MB" % (len(files[main]) / 1e6, n["html_limit"] // networks.MB))
        pages = [p for p in files if p.lower().endswith((".html", ".htm"))]
        r.check(len(pages) == 1, "one page only")
    if n.get("tiktok_config"):
        try:
            c = json.loads(files.get("config.json", b""))
            r.check(c.get("playable_orientation") in (0, 1, 2), "config.json has playable_orientation", c.get("playable_orientation"))
        except ValueError:
            r.check(False, "config.json can be read")
    text = files[main].decode("utf-8", "replace")
    plain = re.sub(r'GMPLAYABLE_DATA\.push\("[^"]*"\);', "", text)
    r.check(re.match(r"\s*<!DOCTYPE html>", text, re.I) and all(re.search(t, text, re.I) for t in (r"<html\b", r"<head\b", r"</head>", r"<body\b", r"</body>")), "doctype, html, head and body are there")
    r.check('charset="utf-8"' in text, "the page says UTF-8")
    r.check("viewport" in text, "the page has a viewport")
    own = [u for u in (n.get("head"), n.get("body")) if u]
    outside = [u for u in re.findall(r"""(?:src|href|url)\s*[=(]\s*["']?((?:https?:)?//[^"'\s)>]+)""", plain, re.I) if u not in own]
    r.check(not outside, "nothing points outside", ", ".join(outside[:3]))
    for u in own:
        r.check('src="%s"' % u in plain, "the network's own script is in the page")
    if n.get("no_mraid"):
        r.check("mraid" not in plain.lower(), "no mraid in the page")
    if n.get("size_meta"):
        r.check('name="ad.orientation"' in plain and 'name="ad.size"' in plain, "ad.orientation and ad.size are there")
    call = {"mraid": "mraid.open(", "fbplayable": "FbPlayableAd.onCTAClick()", "google": "ExitApi.exit()", "tiktok": "window.openAppStore()", "mintegral": "window.install()"}.get(n["adapter"])
    if call:
        r.check(call in plain, "the store call can be read in the page: " + call)
    r.check(not re.search(r"(?:window|document|top|parent)\.location(?:\.href)?\s*=[^=]|location\.(?:assign|replace)\(", plain), "no redirects in the page")
    return files, main, text


class Run:
    """One visit to the ad."""

    def __init__(self, browser, files, main, net, opt, size, touch, as_file=None):
        n = networks.NETWORKS[net]
        self.n, self.net, self.opt, self.touch, self.inner = n, net, opt, touch, bool(n.get("sandbox"))
        served = dict(files)
        if n.get("mraid_tag"):
            served[(os.path.dirname(main) + "/" if "/" in main else "") + "mraid.js"] = b""
        query = "?autotest=1" if opt.get("autotest") else ""
        url = main + query
        if self.inner:
            url = "__container.html"
            served[url] = ('<!DOCTYPE html><html><head><link rel="icon" href="data:,"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body style="margin:0;overflow:hidden"><iframe sandbox="allow-scripts" src="%s%s" '
                           'style="position:fixed;left:0;top:0;width:100%%;height:100%%;border:0"></iframe></body></html>' % (main, query)).encode()
        self.served, self.main, self.size = served, main, size
        self.server = Server(served)
        self.url = pathlib.Path(as_file).as_uri() if as_file else self.server.url + url
        self.local = bool(as_file)
        t = self.tab = browser.page()
        for m in ("Runtime", "Page", "Log", "Network"):
            t.send(m + ".enable")
        own = [u for u in (n.get("head"), n.get("body")) if u]
        if own:
            t.send("Fetch.enable", patterns=[{"urlPattern": u} for u in own])
        self.own = own
        self.resize(*size)
        if touch:
            t.send("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)
            t.send("Emulation.setUserAgentOverride", userAgent=AGENTS[opt.get("phone") or "android"])
        with open(os.path.join(HERE, "mocks", n["adapter"] + ".js"), encoding="utf-8") as f:
            mock = f.read()
        if net == "mraid":
            mock = 'window.__mraidVersion="2.0";' + mock      # AppLovin asks for 2.0 and Unity gives 3.0: both are played
        # only in the ad's own page, not in the container around it
        guard = "if (window !== window.top) {%s}" if self.inner else "%s"
        t.send("Page.addScriptToEvaluateOnNewDocument", source=PROBE + guard % ("\n" + mock + "\n"))
        if opt.get("slow", 1) > 1:
            t.send("Emulation.setCPUThrottlingRate", rate=opt["slow"])
        self.began = time.time()
        t.send("Page.navigate", url=self.url)

    def resize(self, w, h):
        self.size = (w, h)
        self.tab.send("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2 if self.touch else 1, mobile=self.touch,
                      screenOrientation={"type": "landscapePrimary" if w > h else "portraitPrimary", "angle": 90 if w > h else 0})

    def js(self, code):
        try:
            return self.tab.eval(code, self.inner)
        except RuntimeError as e:
            if "in the page" in str(e):
                return None
            raise

    def until(self, code, seconds):
        end = time.time() + seconds
        while time.time() < end:
            if self.js("!!(%s)" % code):
                return True
            time.sleep(0.1)
        return False

    def tap(self, x, y, hold=0.06):
        t = self.tab
        if self.touch:
            t.send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
            time.sleep(hold)
            t.send("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
        else:
            t.send("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
            t.send("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", clickCount=1)
            time.sleep(hold)
            t.send("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", clickCount=1)

    def calls(self, name=None):
        c = self.js("window.__mock ? __mock.calls : []") or []
        return [x for x in c if name is None or x["name"] == name]

    def frames(self):
        return self.js("GMPlayable.frames") or 0

    def shot(self, name):
        data = self.tab.shot()
        if self.opt.get("shots"):
            os.makedirs(self.opt["shots"], exist_ok=True)
            with open(os.path.join(self.opt["shots"], "%s_%s.png" % (self.net, name)), "wb") as f:
                f.write(data)
        return data

    def fits(self):
        b = self.js("""(function () { var r = document.getElementById("canvas").getBoundingClientRect(), d = document.documentElement;
            return [r.left, r.top, r.right, r.bottom, innerWidth, innerHeight, Math.max(d.scrollWidth, document.body.scrollWidth), Math.max(d.scrollHeight, document.body.scrollHeight)]; })()""")
        if not b:
            return False, "no canvas"
        left, top, right, bottom, w, h, sw, sh = b
        inside = left >= -1 and top >= -1 and right <= w + 1 and bottom <= h + 1
        return inside and (right - left) * (bottom - top) >= 0.4 * w * h, "canvas %d x %d in %d x %d" % (right - left, bottom - top, w, h)

    def finish(self, r, what):
        """The checks every visit ends with."""
        t = self.tab
        ours = tuple([self.server.url, "file:"] if self.local else [self.server.url])
        out = sorted({u for u in t.requests if u not in self.own and not u.startswith(ours)} | set(self.js("GMPlayable.blocked") or []))
        r.check(not out, "%s: no request to the outside" % what, ", ".join(out[:3]))
        lost = sorted({p for p, ok in self.server.log if not ok})
        r.check(not lost, "%s: no request for a file that isn't there" % what, ", ".join(lost[:3]))
        errors = list(dict.fromkeys(t.errors + (self.js("GMPlayable.errors") or [])))
        r.check(not errors, "%s: no errors in the console" % what, " | ".join(e[:200] for e in errors[:3]))
        wrong = [c["name"] + " " + (c["arg"] or "") for c in self.calls() if c["name"].startswith("ERROR")]
        r.check(not wrong, "%s: the container has no complaints" % what, "; ".join(wrong[:3]))
        missing = sorted((self.js("GMPlayable.missing") or {}).keys())
        if missing:
            r.note("the game asked for files that aren't in the ad: " + ", ".join(missing[:8]))
        if self.opt.get("log"):
            os.makedirs(self.opt["log"], exist_ok=True)
            with open(os.path.join(self.opt["log"], "%s_%s.txt" % (self.net, what.replace(" ", "_"))), "w", encoding="utf-8") as f:
                f.write("\n".join("[%s] %s" % c for c in t.console))

    def close(self):
        self.tab.close()
        self.server.close()


def blank(data):
    got = png.decode(data)
    if not got:
        return False
    w, h, rgba = got
    return len(set(memoryview(rgba).cast("I")[::97])) < 12


def phone_run(browser, files, main, net, opt, r):
    """A phone, upright first, with touches: from loading to the store button."""
    n = networks.NETWORKS[net]
    side = opt.get("orientation", "both")
    tall, wide = (390, 844), (844, 390)
    run = Run(browser, files, main, net, opt, wide if side == "landscape" else tall, True)
    rnd = random.Random(7)
    what = "phone"
    try:
        if not r.check(run.until("window.GMPlayable && GMPlayable.begun", 20), "phone: the ad starts"):
            run.shot("phone_0")
            return
        ready = run.until("GMPlayable.frames > 120" if opt.get("plain") else "GMPlayable.isReady", 60)
        sec = time.time() - run.began
        if opt.get("plain"):
            r.check(ready, "phone: the game runs")
        else:
            r.check(ready, "phone: playable_ready() after %.1f s" % sec if ready else "phone: playable_ready() is called")
        r.check(not run.js("GMPlayable.stuck"), "phone: the game runs, not the still card", run.js("GMPlayable.stuck"))
        if n["adapter"] == "mraid":
            run.until("GMPlayable.firstFrame && __mock.shownAt", 5)
            r.check(run.js("GMPlayable.firstFrame >= __mock.shownAt"), "phone: it waits until the ad is visible")
        time.sleep(1.5)
        r.check(not blank(run.shot("phone_1_start")), "phone: there is a picture")
        ok, text = run.fits()
        r.check(ok, "phone: the picture fits", text)
        loud = run.js("window.__loud ? __loud() : 0") or 0
        r.check(loud < 1e-4, "phone: silent before the first touch", "" if loud < 1e-4 else "level %.3f" % loud)
        r.check(not run.calls("store"), "phone: the store doesn't open by itself")
        # taps: from the config's script, or by itself
        script = opt.get("script")
        seconds, played, louder, spot = opt.get("seconds", 100), False, 0, 0
        start, hidden_done, turned = time.time(), False, False
        f0, t0 = run.frames(), time.time()
        steps = list(script or [])
        while time.time() - start < seconds:
            w, h = run.size
            finished = run.js("GMPlayable.finished")
            if steps:
                s = steps.pop(0)
                time.sleep(s.get("wait", 0))
                if "tap" in s:
                    run.tap(s["tap"][0] * w, s["tap"][1] * h)
            elif finished:             # the end card: look for the button, middle first
                if not played:
                    played = True
                    time.sleep(1.2)
                    run.shot("phone_4_end")
                rows = [0.5, 0.6, 0.7, 0.8, 0.4, 0.9, 0.3, 0.2, 0.1]
                cols = [0.5, 0.3, 0.7, 0.15, 0.85]
                k = spot % (len(rows) * len(cols))
                spot += 1
                run.tap(cols[k // len(rows)] * w, rows[k % len(rows)] * h)
                time.sleep(0.25)
            else:
                run.tap(rnd.uniform(0.2, 0.8) * w, rnd.uniform(0.35, 0.75) * h)
                time.sleep(rnd.uniform(0.25, 0.7))
            louder = max(louder, run.js("window.__loud ? __loud() : 0") or 0)
            if run.js("GMPlayable.taps") == 1 and n.get("second_tap"):
                r.check(not run.calls("store"), "phone: the first tap doesn't open the store")
            age = time.time() - start
            if not hidden_done and age > 3 and not finished:
                hidden_done = True
                run.shot("phone_2_play")
                fps = (run.frames() - f0) / (time.time() - t0)
                r.note("about %.0f frames per second%s (a software-drawn picture on this computer, not a phone)" % (fps, ", processor slowed %gx" % opt["slow"] if opt.get("slow", 1) > 1 else ""))
                if run.js("typeof __mock.hide === 'function'"):
                    run.js("__mock.hide()")
                    time.sleep(0.4)
                    a = run.frames()
                    time.sleep(0.8)
                    r.check(run.frames() == a, "phone: the game stands still while the ad is hidden")
                    loud = run.js("window.__loud ? __loud() : 0") or 0
                    r.check(loud < 1e-4, "phone: silent while hidden")
                    run.js("__mock.show()")
                    r.check(run.until("GMPlayable.frames > %d" % (a + 3), 5), "phone: it goes on when the ad is back")
            if not turned and age > 6 and not finished and side == "both":
                turned = True
                run.resize(*wide)
                time.sleep(1.2)
                run.shot("phone_3_turned")
                ok, text = run.fits()
                r.check(ok, "phone: turned, the picture still fits", text)
                run.resize(*tall)
                time.sleep(0.8)
                ok, text = run.fits()
                r.check(ok, "phone: turned back, it fits again", text)
            if run.calls("store") and (finished or not n.get("calls")) and (finished or age > 12):
                break
        if not played:
            run.shot("phone_4_last")
            r.note("%d taps and %.0f frames per second over the whole run" % (run.js("GMPlayable.taps") or 0, (run.frames() - f0) / (time.time() - t0)))
        store = run.calls("store")
        if opt.get("plain"):
            run.finish(r, what)
            return
        r.check(store, "phone: the store button works" if store else "phone: a tap reaches the store button")
        if store:
            r.check(all(c["tap"] < 1600 for c in store), "phone: the store opened right after a tap")
            if n.get("needs_url"):
                r.check(re.match(r"https://", store[0]["arg"] or ""), "phone: with a link", store[0]["arg"])
        else:
            why = run.js("GMPlayable.failed")
            if why:
                r.note("the last refusal was " + why)
        fin = run.js("GMPlayable.finished")
        if "finished" in n.get("calls", ()):
            r.check(run.calls("finished"), "phone: the container hears the end of the game")
        elif not fin:
            r.note("playable_finished() was not called in %d s" % seconds)
        if "ready" in n.get("calls", ()):
            r.check(len(run.calls("ready")) == 1, "phone: the container hears ready once")
        if louder > 0.001:
            r.note("sound after the touch: yes (peak %.2f%s)" % (louder, "; above 1 it distorts, make the sounds softer" if louder > 1 else ""))
        else:
            r.note("no sound was heard in this run")
        if run.js("typeof __mock.close === 'function'"):
            run.js("__mock.close()")
            time.sleep(0.5)
            a = run.frames()
            time.sleep(0.6)
            r.check(run.frames() == a and (run.js("window.__loud ? __loud() : 0") or 0) < 1e-4, "phone: still and silent after the container closes it")
        run.finish(r, what)
    finally:
        run.close()


def self_test(browser, files, main, net, opt, r):
    """The project's own test, inside the ad: its "TEST please ..." lines ask for a tap or for hiding the ad."""
    run = Run(browser, files, main, net, opt, (390, 844), True)
    try:
        done, end, result = 0, time.time() + 120, ""
        while time.time() < end and not result:
            lines = [x for _, x in run.tab.console]
            for x in lines[done:]:
                if "TEST please tap" in x:
                    time.sleep(0.3)
                    run.tap(195, 600)
                elif "TEST please hide" in x:
                    run.js("__mock.hide()")
                    time.sleep(0.5)
                    run.js("__mock.show()")
                elif "TEST FAIL" in x:
                    r.check(False, "self-test", x)
                elif x.startswith("RESULT="):
                    result = x
            done = len(lines)
            time.sleep(0.1)
        stuck = run.js("GMPlayable.stuck")
        r.check(result.startswith("RESULT=PASS"), "self-test in the ad", result or ("the still card came: " + stuck if stuck else "no result"))
        run.shot("selftest")
        run.finish(r, "self-test")
    finally:
        run.close()


def still_run(browser, files, main, net, opt, r):
    """A phone without WebGL: the still card and its store button."""
    run = Run(browser, files, main, net, opt, (390, 844), True)
    try:
        r.check(run.until("document.getElementById('gmp_fallback')", 25), "no WebGL: the still card appears")
        run.shot("still")
        b = run.js("(function () { var r = document.getElementById('gmp_button').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        if b:
            run.tap(*b)
            r.check(run.until("__mock.calls.some(function (c) { return c.name === 'store'; })", 3), "no WebGL: its button opens the store")
        run.finish(r, "no WebGL")
    finally:
        run.close()


def desktop_run(browser, files, main, net, opt, r, as_file):
    """A wide window and a mouse; the networks' reviewers look at it this way. Mintegral's page must also open as a local file."""
    run = Run(browser, files, main, net, opt, (1100, 700), False, as_file)
    what = "local file" if as_file else "desktop"
    try:
        r.check(run.until("window.GMPlayable && " + ("GMPlayable.frames > 120" if opt.get("plain") else "GMPlayable.isReady"), 60), "%s: it starts" % what)
        time.sleep(1)
        for _ in range(4):
            run.tap(550, 400)
            time.sleep(0.5)
        r.check((run.js("GMPlayable.taps") or 0) >= 4, "%s: the mouse works" % what)
        r.check(not blank(run.shot("desktop")), "%s: there is a picture" % what)
        ok, text = run.fits()
        r.check(ok, "%s: the picture fits" % what, text)
        run.finish(r, what)
    finally:
        run.close()


def check_file(path, opt, browser_path):
    net = opt.get("network") or which_network(path)
    if not net:
        raise SystemExit("playable: %s: the file name must end with the network, as \"pack\" writes it" % os.path.basename(path))
    print("\n%s (%s)" % (os.path.basename(path), networks.NETWORKS[net]["title"]), flush=True)
    r = Report(os.path.basename(path))
    files, main, _ = check_files(path, net, r)
    if not files:
        return r
    if networks.NETWORKS[net].get("unconfirmed"):
        r.note("this network's rules could not be confirmed (docs/NETWORKS.md)")
    folder = None
    browser = open_browser(browser_path)
    r.browser = browser.version
    try:
        if opt.get("autotest"):
            self_test(browser, files, main, net, opt, r)
            return r
        phone_run(browser, files, main, net, opt, r)
        if net == "mintegral":
            folder = tempfile.mkdtemp(prefix="gmplayable_file")
            for p, b in files.items():
                os.makedirs(os.path.dirname(os.path.join(folder, p)), exist_ok=True)
                with open(os.path.join(folder, p), "wb") as f:
                    f.write(b)
        desktop_run(browser, files, main, net, opt, r, os.path.join(folder, main) if folder else None)
        browser.close()
        browser = Browser(browser_path, webgl=False)
        still_run(browser, files, main, net, opt, r)
    except (RuntimeError, OSError) as e:
        r.check(False, "the run ended early", e)
    finally:
        browser.close()
        if folder:
            shutil.rmtree(folder, ignore_errors=True)
    return r


def main_check(a):
    paths = []
    for p in a.files:
        if os.path.isdir(p):
            paths += [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.lower().endswith((".html", ".zip")) and which_network(f)]
        else:
            paths.append(p)
    if a.networks:
        want = networks.pick(a.networks.split(","))
        paths = [p for p in paths if which_network(p) in want]
    if not paths:
        raise SystemExit("playable: no files to check")
    where = find_browser(a.browser)
    script = None
    if a.script:
        with open(a.script, encoding="utf-8-sig") as f:
            script = json.load(f)
    results = []
    for p in paths:
        side = "both"
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(p)), "playables.json"), encoding="utf-8") as f:
                side = json.load(f).get("orientation", "both")
        except (OSError, ValueError):
            pass
        results.append(check_file(p, {"slow": a.slow, "shots": a.shots, "seconds": a.seconds, "script": script, "orientation": side, "phone": a.phone, "log": a.log, "plain": a.plain, "autotest": a.autotest}, where))
    print("")
    bad = 0
    for r in results:
        bad += r.bad
        good = sum(1 for x in r.lines if x[0])
        print("%-6s %-36s %d checks, %d failed" % ("PASS" if not r.bad else "FAIL", r.title, good + r.bad, r.bad))
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump([{"file": r.title, "browser": getattr(r, "browser", ""), "failed": r.bad, "checks": r.lines} for r in results], f, indent=1)
    print("RESULT=" + ("FAIL" if bad else "PASS"))
    return 1 if bad else 0
