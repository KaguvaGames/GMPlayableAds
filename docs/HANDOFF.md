# Hand-over notes

## Where things are

- `tools/playable.py`: the command line. `tools/gmplayable/`: `pack.py` makes the files, `check.py` plays them, `browser.py` drives Chrome
  or Edge through DevTools, `networks.py` is the table of rules, `png.py` the 256-colour step. Standard library only.
- `tools/gmplayable/web/host.js` runs around the game in every ad: files, sound, frames, store, still card.
- `tools/gmplayable/adapters/<name>.js`: the few lines that differ per network; they stay readable in the page, because networks scan for
  the store call. `mocks/<name>.js` is the matching stand-in.
- `extensions/GMPlayableAds/GMPlayableAds.js` talks to `window.GMPlayable`, or makes a small one in a normal web page.
  `scripts/GMPlayableAds_API` is what games call. Project files are written by `tools/gen_project.py`, never by hand.

## A new network

1. A line in `networks.py`. 2. An adapter, or an existing one. 3. A stand-in with the same name. 4. Its rules, link and date in `NETWORKS.md`.

## How a packed file works

- The data is one block: a list in JSON, then each file squeezed with raw DEFLATE, as base64 text. `host.js` has its own unpacker, because old
  phones have no `DecompressionStream` and the game's script is needed at once.
- `Image.src`, `XMLHttpRequest`, `fetch`, `Audio`, script tags, `FontFace`, style sheets, audio worklets and workers ask that block. The browser's own
  `XMLHttpRequest` is replaced, so nothing can reach the network by mistake.
- `window.onload = GameMaker_Init` becomes `GMPlayable.start(...)`: the game starts when the container says that the ad is visible.

## Traps

- **GML callbacks from JavaScript** are called as `callback(undefined, undefined, value)`: self, other, then the arguments.
- **Touches on sharp screens.** When the canvas has more pixels than its place on the page, GameMaker's GUI positions are wrong: buttons miss by the
  screen's pixel ratio. `playable_fit` corrects the events' positions.
- **Quick taps.** GameMaker looks at the finger once per game step. A press and release between two steps is never seen, and a release followed
  at once by the next press looks like one long press. The extension puts these changes in a line and lets one through per step;
  `playable_fit` counts the steps, without it three frames count as one. The runner also takes `pointerout` as a release.
- **Dialogs.** GameMaker's runner shows an `alert` when it's opened as a local file, as Mintegral's reviewers do. `host.js` writes dialogs to
  the console instead.
- **MRAID `sizeChange` must not fire a `resize` event**: a container that answers `resize` with `sizeChange` goes round for ever.
- **Focus.** GameMaker calls `focus()` at the start; in a frame the browser logs an error for that before the first touch. `host.js` waits for it.
- **Google's frame** has no origin: no storage (touching it throws), and blob links work only inside the frame.
- `strip_yoga` looks for marks in the runner's script. With another runtime it may find nothing; then it says so and changes nothing.
- The sound test listens behind everything that goes to the loudspeaker: "silent" means measured silence.

## Open

- A real upload to each network, see [TESTING.md](../TESTING.md). Real phones.
- Liftoff's and Moloco's own documents.
- `networks.py` was right on 2026-12-19; look again every few months.
