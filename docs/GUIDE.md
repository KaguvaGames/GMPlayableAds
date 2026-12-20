# Guide

1. [Five minutes: from GameMaker to a file for the network](#five-minutes)
2. [The functions](#the-functions)
3. [The config file](#the-config-file)
4. [The checker](#the-checker)
5. [Making it small](#making-it-small)
6. [What you may change in GameMaker's files](#what-you-may-change)
7. [When something goes wrong](#when-something-goes-wrong)

## Five minutes

You need Python 3.8 or newer, and Chrome or Edge for the checker. Nothing to install with pip.

**1. Put the extension in your game.** In GameMaker: *Tools > Import Local Package*, or copy `extensions/GMPlayableAds` and
`scripts/GMPlayableAds_API` from this project. In *Game Options > HTML5*, set **WebGL** to *Required*.

**2. Add four calls.**

```gml
// Create of your controller
playable_init(function(_event) {
    show_debug_message(_event.type);
});

// Step
var _size = playable_fit();          // fills the ad, also when the phone is turned

// once, when the player can play
playable_ready();

// when the game ends and the end card appears
playable_finished(true);

// when the player presses your store button
playable_open_store();
```

**3. Export.** *Build > Create Executable* for HTML5, as a ZIP.

**4. Write `playable.json`** with your store links:

```json
{
  "name": "MyGame",
  "title": "MY GAME",
  "ios": "https://apps.apple.com/app/id0000000000",
  "android": "https://play.google.com/store/apps/details?id=com.example.mygame",
  "networks": ["applovin", "unity", "google", "meta", "mintegral", "tiktok"]
}
```

**5. Pack and check.**

```
python tools/playable.py pack MyGame.zip --config playable.json --out playables
python tools/playable.py check playables --shots pictures
```

The folder `playables` has one file per network. When the checker ends with `RESULT=PASS`, open the pictures, then upload each file to
the network's own preview tool ([NETWORKS.md](NETWORKS.md) has the links). [TESTING.md](../TESTING.md) lists what only they can tell.

## The functions

All of them work everywhere. Outside an ad (a normal web build, desktops, phones) they do the sensible thing, so one project serves both.

| Function | In an ad | Elsewhere |
|---|---|---|
| `playable_init([callback])` | starts; returns `true` | starts; returns `false` |
| `playable_in_ad()` | `true` | `false` |
| `playable_network()` | `"applovin"`, `"unity"`, `"google"`, `"meta"`, `"meta-zip"`, `"mintegral"`, `"tiktok"`, `"liftoff"`, `"moloco"`, `"mraid"` or `"web"` | `"none"` |
| `playable_ready()` | tells the network that the game can be played; once | `true` the first time |
| `playable_finished([won])` | tells the network that the game ended | `true` until it's finished |
| `playable_retry()` | tells the network that the player plays again; `false` before the end | the same |
| `playable_open_store()` | opens the store the network's way | opens the link |
| `playable_set_store(ios, android)` | changes the links; `""` keeps the old one | sets the links |
| `playable_store_url()` | the link for this phone, `""` without one | the same |
| `playable_event(name)` | your own event; only Mintegral counts them, else `false` | `false` |
| `playable_is_visible()` | `false` while the ad is covered | page visible, or window has the focus |
| `playable_volume()` | the container's volume, 0 to 1 | 1 |
| `playable_is_touched()` | `true` after the first touch, click or key | the same |
| `playable_last_error()` | why the store didn't open | the same |
| `playable_fit([most])` | call every Step: fills the ad's space | follows the window |

**Events.** `playable_init`'s callback gets a struct with `type`:

| `type` | When | Also has |
|---|---|---|
| `"start"` | the ad is on the screen; comes once | |
| `"touch"` | the first touch; sound is on from here | |
| `"hidden"`, `"visible"` | the ad is covered, or back | |
| `"size"` | the ad's space changed, for example the phone was turned | `width`, `height` in page pixels |
| `"volume"` | the container's volume changed | `volume` |
| `"store"` | the store was opened | `url` |
| `"play"` | Mintegral says that the player can start | |
| `"close"` | the ad is closing (Mintegral, Liftoff) | |

**What the packed ad does without your help:** the game starts only when the ad is visible. While it's hidden the game stands still
and is silent. There is no sound before the first touch. The container's volume is applied to your sounds. If the phone has no
WebGL, a still card with your title and a store button appears.

**`playable_open_store()`** returns `false` when nothing opened, and `playable_last_error()` says why:

| Code | Meaning |
|---|---|
| `NO_TAP` | the player didn't touch anything in the last 1.5 seconds; every network forbids opening the store by itself |
| `FIRST_TAP` | AppLovin and Unity: the very first tap may not open the store |
| `TWICE` | it was opened less than 0.7 seconds ago |
| `NO_URL` | no link in the config or from `playable_set_store` |
| `NO_CONTAINER` | the file runs outside its network |
| `CONTAINER_ERROR` | the network's own call failed |

**`playable_fit(most)`** sets the window, the GUI and the application surface to the ad's space and returns
`{ width, height, changed, landscape }`. `most` (1600) is the most pixels on the long side: a smaller number is faster on old phones.
Place things by `width` and `height`, as the demo does in `obj_stack`. If your game already adapts by itself, don't call it.
A game with a fixed size that does neither is cut off on phones; the checker says so ("the picture fits").

## The config file

A JSON file. Only the store links really need you; keys that start with `_` are comments, and an unknown key is an error.

| Key | Default | Meaning |
|---|---|---|
| `name` | the project's name | start of the file names; other characters than letters, numbers and `_` are replaced |
| `title`, `button`, `color` | name, `"Play now"`, `"#1b2440"` | page title and the still card for phones without WebGL |
| `ios`, `android` | `""` | store links, `https://`. AppLovin and Unity need them; the others know the link from your campaign |
| `orientation` | `"both"` | `"portrait"` or `"landscape"` for the networks that ask |
| `networks` | all but `mraid` and `web` | which files to make |
| `out` | `playables` | folder for the files |
| `pictures` | `"256"` | texture pages with 256 colours; `"keep"` leaves them |
| `keep_pictures` | `[]` | names of pictures to leave, `*` allowed: `["*_texture_1.png"]` |
| `sound_kbps`, `sound_mono`, `sound_rate` | `48`, `true`, `32000` | every sound becomes one MP3 like this; `0` leaves them |
| `keep_sounds` | `[]` | names of sounds to leave |
| `ffmpeg` | found by itself | GameMaker brings one |
| `drop` | `[]` | files to leave out, `*` allowed |
| `strip_yoga` | `false` | see [Making it small](#making-it-small) |
| `events` | `[]` | up to 5 names for `playable_event`, for Mintegral |
| `languages` | `[]` | TikTok's `playable_languages`, for example `["en", "es"]` |

`mraid` is a file for any other MRAID 2 or 3 container. `web` is for a web page or a client's preview.

`pack` ends with an error (exit code 1) when a file is over its network's limit.

## The checker

`check` plays every file in a headless browser that can't reach any network, inside a stand-in for the network's container. It taps around
by itself until the end card and the store button. Two long runs per file: a phone (390 x 844, touches, turned once, hidden once) and a window
with a mouse. It tests:

- size, file type, file names, the page's structure, and that nothing points outside;
- the store call can be read in the page, as the networks' scanners look for it;
- no request leaves the page, no errors in the console;
- the game starts, waits until the ad is visible, fits upright and turned;
- no sound before the first touch, while hidden, or after closing;
- the store doesn't open by itself or on the first tap, and does open from the button;
- the network hears "ready" and "finished", where it listens.

A third, short run starts a browser without WebGL and presses the still card's store button. On a computer without a usable graphics card
(a build server, SSH) the checker draws in software; the frames per second it notes are the computer's, not a phone's.

| Option | |
|---|---|
| `--browser edge` | Chrome is first choice; or give a path |
| `--networks applovin,unity` | only these files |
| `--shots folder` | pictures of every run; look at them |
| `--slow 4` | slows the processor, for weak phones |
| `--phone iphone` | says it's an iPhone |
| `--seconds 100` | how long it may take to reach the store |
| `--script taps.json` | your own taps when tapping around doesn't finish your game: `[{"wait": 1, "tap": [0.5, 0.8]}]`, as parts of the width and height |
| `--plain` | for a game without `playable_*` calls |
| `--autotest` | runs this project's self-test inside each ad |
| `--log folder`, `--json file` | console text; results for a build server |

## Making it small

The report of `pack` shows what takes the space. A GameMaker game starts at roughly 0.6 MB: that's the runner, squeezed and coded as text.

- **Texture pages** with 256 colours are the biggest win. Look at gradients; list a page in `keep_pictures` if it suffers.
- **Sounds**: 48 kbps mono is fine for most. Music of 30 seconds that loops is 180 KB. Sounds made in code cost nothing (see `scr_stack`).
- **One font**, the biggest size, only the letters you use; draw smaller text scaled down.
- **`strip_yoga`** removes the layout engine for UI layers and `flexpanel_*` from GameMaker's script, about 50 KB. Only when your game uses neither.
- Left out always: the favicon, the splash picture, GameMaker's built-in font files.

## What you may change

This is a summary, not legal advice.

- GameMaker's HTML5 runner is [published](https://github.com/YoYoGames/GameMaker-HTML5) by YoYo Games under the **Apache License 2.0**. It allows
  using, changing and giving it on, also commercially. You must keep its notices, and say that you changed it when you pass it on.
- The export also contains your game and parts that GameMaker's own licence covers. Its pages could not be opened on 2026-12-19 (error 404), so
  **read the terms that came with your GameMaker licence** and check that it allows HTML5 exports and commercial use.
- By default this tool doesn't change the runner's code. It puts it in another file and answers its requests from memory. Only
  `strip_yoga` takes a part out; leave it off if you aren't sure.

## When something goes wrong

| You see | Do this |
|---|---|
| `the page doesn't start the game with "window.onload = GameMaker_Init"` | your own index.html must keep GameMaker's last lines |
| `left out a script from the network` | an extension loads something from outside; a playable can't. Remove that extension from the export |
| the checker says `a tap reaches the store button` failed | the game needs better taps: write a `--script`, or make it easier; a real player also leaves after a minute |
| `the last refusal was NO_URL` | add `ios` and `android` to the config |
| a file "isn't in the ad" | it was in `drop`, or the game asks for a file that your export doesn't have |
| the still card appears | the game stopped at the start or the browser has no WebGL; `--log` shows why |
| `the browser stopped answering` | the computer was too busy; run `check` alone, without `--slow` first |
| saves are gone | an ad has no storage: `ini_*` and files work during the run only |
