# GMPlayableAds

Playable ads from GameMaker games: a tool that turns an HTML5 export into one file per ad network, and a small extension with the same
`playable_*` functions for all of them.

- **One command, every network**: AppLovin, Unity Ads, Google Ads, Meta, Mintegral, TikTok (Pangle), Liftoff and Moloco, each with the right kind
  of file and the right call for the store button.
- **Everything inside**: pictures, sounds, streamed music, fonts, included files and WebAssembly load from the file itself. Nothing is asked from the network.
- **Small**: 256-colour pictures, lighter sounds, unused files left out, and a list of what takes the space against each network's limit.
- **The networks' rules are built in**: silent before the first touch, still and silent while hidden, no store without a tap.
- **A checker** plays each file in a browser without network, inside a stand-in for the network, and tests its rules.
- Only Python's standard library. Nothing to install.

The demo, *Sky Stack*, is a one-minute playable drawn and played from code: about 615 KB as one HTML file, 454 KB as a ZIP.

![Sky Stack upright: the start, the game and the end card](docs/skystack.png)

[Guide](docs/GUIDE.md): from GameMaker to a file for the network in five minutes, every function and every setting.
[The networks' rules](docs/NETWORKS.md) with links and dates. [Tests](TESTING.md).

## When to use it

**A good choice for:**

- Turning a short GameMaker game into a playable ad: one command makes the right file for each of eight ad networks.
- Finding mistakes before you upload: a checker plays each file offline and tests the network's rules.

**Better with something else:**

- Publishing a whole game on the web: GameMaker's normal HTML5 export is what portals and your own site need.
- Showing ads inside your game: that is GMAdMediation. This one makes ads that bring players to it.
- Showing a big or slow game in seconds: a recorded video is easier. A playable must stay small, and starts at about 0.6 MB.

## Platforms and tests

Tested on 2026-12-19 with GameMaker runtime 2024.14.4.268, Chrome 159 and Edge, without a window, on a Windows PC.

| What | Result |
|---|---|
| *Sky Stack* played in the stand-ins for all networks, `mraid` and `web` (11 files), Chrome | all pass |
| The same in Edge | all pass |
| Self-test inside the ads of the 8 networks, `meta-zip` and `mraid`, Edge | all pass: 48 checks each, 51 for AppLovin |
| *Sky Stack* with the processor slowed 4 times, as an iPhone (AppLovin and Google), Chrome | pass. When the computer was busy with other work, the browser stopped answering and this run failed |
| A second, ready-made export without `playable_*` calls (an extension's demo with WebAssembly and included music; 4 networks in Chrome, AppLovin in Edge) | it runs, with nothing asked from the network and no errors, but 4 checks fail per file: its fixed 1280 x 720 window is cut off on phones. Such a game needs `playable_fit` |
| Self-test on a normal web page, Chrome | passes: 51 checks |
| Self-test as a Windows game | passes: 42 checks |
| The packer's own tests, Windows and Linux | pass: 46 and 45 checks |
| macOS, Android and iOS builds; the checker on macOS | not tried. The functions are plain GML there and answer as outside an ad |

**Not tried:** no file was uploaded to any network, and no network's own preview tool or app was used. No real phone.
Liftoff's and Moloco's rules could not be confirmed on their own pages. [TESTING.md](TESTING.md) lists what only a real upload can tell.

## Support

GMPlayableAds is free, also in games that you sell (see the licence). If it helps your game, you can support Kaguva Games
on Ko-fi: https://ko-fi.com/kaguva. Tips pay for new extensions and test devices. They are never required.

## Licence

Free to use, also for ads and games you sell: put "Uses GMPlayableAds by Kaguva Games" in the credits. See [LICENSE](LICENSE) and
[LICENSE-THIRD-PARTY.txt](LICENSE-THIRD-PARTY.txt); the [guide](docs/GUIDE.md#what-you-may-change) says what GameMaker's own licence allows.
This project isn't made or approved by GameMaker or any ad network.
