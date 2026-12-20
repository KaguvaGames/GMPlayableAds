#!/usr/bin/env python3
"""GMPlayableAds: turns a GameMaker HTML5 export into playable ads, and checks them.

    python tools/playable.py pack  <export folder or zip> --config playable.json [--networks applovin,unity] [--out folder]
    python tools/playable.py check <file or folder of files> [--browser chrome|edge] [--slow 4] [--shots folder]
    python tools/playable.py networks

Only Python 3.8 or newer is needed; "check" also needs Chrome or Edge. Guide: docs/GUIDE.md."""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    p = sub.add_parser("pack", help="make one file per ad network")
    p.add_argument("export")
    p.add_argument("--config", help="a JSON file; every key is in docs/GUIDE.md")
    p.add_argument("--networks", help="names with commas, or all")
    p.add_argument("--out")
    p.add_argument("--name")
    p.add_argument("--keep-pictures", action="store_true", help="don't reduce the pictures to 256 colours")
    c = sub.add_parser("check", help="play the files in a browser without network and test each network's rules")
    c.add_argument("files", nargs="+")
    c.add_argument("--browser", default="", help="chrome, edge, or the path of one")
    c.add_argument("--slow", type=float, default=1, help="slow the processor down this many times")
    c.add_argument("--shots", help="folder for pictures of every run")
    c.add_argument("--seconds", type=float, default=100, help="how long a run may take to reach the end card and the store")
    c.add_argument("--networks", help="only these")
    c.add_argument("--script", help="a JSON file with the taps of one run; otherwise the checker taps around by itself")
    c.add_argument("--phone", choices=["android", "iphone"], default="android", help="which phone the browser says it is")
    c.add_argument("--autotest", action="store_true", help="run the project's own self-test (?autotest=1) inside each ad instead")
    c.add_argument("--plain", action="store_true", help="for a game that doesn't call playable_*: skip ready, end and store")
    c.add_argument("--log", help="folder for the console text of every run")
    c.add_argument("--json", help="write the results to this file")
    sub.add_parser("networks", help="list the ad networks and their limits")
    a = ap.parse_args()
    if a.do == "pack":
        from gmplayable import pack
        return pack.main_pack(a)
    if a.do == "check":
        from gmplayable import check
        return check.main_check(a)
    from gmplayable import networks
    for k, n in networks.NETWORKS.items():
        print("%-10s %-40s %-5s %s" % (k, n["title"], n["format"], "%d MB" % (n["limit"] // networks.MB) if n["limit"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
