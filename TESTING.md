# Testing GMPlayableAds

You need Python 3.8 or newer and Chrome or Edge; to build the project, GameMaker with runtime 2024.14.4.268. Node is optional.

| Command | What it tests |
|---|---|
| `python tools/test_tool.py` | the packer with good and broken exports, configs, pictures and sizes; no browser |
| `powershell -ExecutionPolicy Bypass -File tools\web\build.ps1 -Out C:\work` | builds the demo for HTML5 into `C:\work\site` |
| `python tools/playable.py pack C:\work\site --config samples/skystack.json --out C:\work\ads --networks all` | one file per network |
| `python tools/playable.py check C:\work\ads --shots C:\work\pictures` | a player's run in each network's stand-in |
| `python tools/playable.py check C:\work\ads --autotest` | the project's self-test inside each ad |
| `powershell -ExecutionPolicy Bypass -File tools\windows\test.ps1 -Out C:\work\win` | the self-test as a Windows game, outside any ad |

Every command ends with `RESULT=PASS` or `RESULT=FAIL`, and the checker's exit code is 1 when something failed.

The stand-ins (`tools/gmplayable/mocks`) are written from the networks' public pages. They are strict: an MRAID call before `ready`, an
unknown event or an unsupported function counts as a failure.

## What only a real upload can tell

Nothing was uploaded and no account was made. For each network, with your own account:

- [ ] The network's validator accepts the file (links in [docs/NETWORKS.md](docs/NETWORKS.md)), above all:
  - [ ] **Meta**: 2 MB or 5 MB for the HTML, and whether it warns about the word XMLHttpRequest
  - [ ] **Mintegral**: whether data in the page instead of in files passes the automatic scan
  - [ ] **Google**: whether your account may upload HTML5 at all
  - [ ] **Liftoff** and **Moloco**: everything; their own rules could not be read
- [ ] The store opens, on the right page, from the network's preview app.
- [ ] On a real iPhone and a real Android phone: the time until the first picture, sound after the touch, turning the phone, 60 frames per second.
- [ ] The phone's silent switch and the network's own mute button.
- [ ] Coming back from the store: the game goes on.
- [ ] An old phone (Android 8, iOS 13): the checker's browser is a new one.
- [ ] The people who review the ad accept it.
