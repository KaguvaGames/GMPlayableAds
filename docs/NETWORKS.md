# The ad networks' rules

Read on **2026-12-19**. Networks change their rules without notice: open the link before you upload. The tool's copy of
these rules is one table, `tools/gmplayable/networks.py`.

| Network | `--networks` | File | Limit | Store button | Confirmed on an official page |
|---|---|---|---|---|---|
| AppLovin | `applovin` | one HTML | 5 MB | `mraid.open(url)` | yes |
| Unity Ads | `unity` | one HTML | 5 MB | `mraid.open(url)` | yes |
| Google Ads, App campaigns | `google` | ZIP | 5 MB, 512 files | `ExitApi.exit()` | yes |
| Meta | `meta` | one HTML | 2 MB (see below) | `FbPlayableAd.onCTAClick()` | yes, but two pages disagree |
| Meta | `meta-zip` | ZIP | 5 MB, 100 files, page 2 MB | `FbPlayableAd.onCTAClick()` | yes, but two pages disagree |
| Mintegral | `mintegral` | ZIP | 5 MB | `window.install()` | yes |
| TikTok and TikTok Ad Network (Pangle) | `tiktok` | ZIP | 5 MB | `window.openAppStore()` | yes |
| Liftoff (formerly Vungle) | `liftoff` | ZIP with `ad.html` | 5 MB | `Liftoff.open()` or `mraid.open()` | **no** |
| Moloco | `moloco` | one HTML | 5 MB | `FbPlayableAd.onCTAClick()` | **no** |
| ironSource | none | | | | the network has closed |

"5 MB" is counted as 5,000,000 bytes, the smaller meaning.

## AppLovin

[Best practices and guidelines](https://support.applovin.com/en/growth/promoting-your-apps/creatives/best-practices-and-guidelines)

- One HTML file of 5 MB or less with everything inside. Portrait and landscape.
- MRAID 2.0: wait for `ready`, open the store with `mraid.open()`.
- No sound before the first touch; silent while hidden and after closing.
- The first tap may not open the store, and it may never open by itself. No requests to the outside.
- It must show something useful when WebGL fails. (GMPlayableAds shows a still card with the store button. On that card
  the first tap does open the store, because the button is all there is.)
- Try it: [Playable Preview](https://p.applov.in/playablePreview?create=1), and their preview apps for iPhone and Android.

## Unity Ads

[Playable specifications](https://docs.unity.com/en-us/grow/acquire/creatives/playable/specifications) (updated 2026-10-28) and
[the exchange's playable ads](https://docs.unity.com/en-us/grow/programmatic/unity-exchange/playable-ads.md) (2026-04-27)

- One HTML file under 5 MB with everything inside. Android 5 and iOS 13 or newer.
- Portrait and landscape in the same file; files for one orientation only are "marked for deprecation".
- MRAID 3.0, put there by Unity: the page has no mraid script tag. Start after `ready` and when visible; stand still while hidden.
- The first tap may not open the store. No XMLHttpRequest to the network.
- Not supported: expand, resize, own close button, SMS, phone calls, calendar, storing pictures.
- Try it: the app "Ad Testing" ([how](https://docs.unity.com/en-us/grow/acquire/creatives/creative-packs/test)).

## Google Ads (App campaigns)

[Specifications](https://support.google.com/google-ads/answer/9981650),
[uploading](https://support.google.com/google-ads/answer/7584219),
[problems with HTML5 files](https://support.google.com/google-ads/answer/12771973)

- A ZIP of 5 MB or less (one page says the upload is refused over 5.2 MB), at most 512 files.
- File types: .css .js .html .gif .png .jpeg .svg. Names: letters, numbers, `.`, `-` and `_`.
- The page names its orientation and size (`ad.orientation`, `ad.size`) and loads Google's `exitapi.js`.
  It is the only thing a Google file asks from the network.
- It runs in a closed frame with scripts only: no storage, no sound before a touch.
- Not every account may upload HTML5: a [page about display ads](https://support.google.com/google-ads/answer/6335679) asks for an account
  more than 90 days old and 9,000 US dollars spent.
- Try it: [HTML5 validator](https://h5validator.appspot.com/adwords/asset).

## Meta

[Help page](https://www.facebook.com/business/help/412951382532338),
[developer page](https://developers.facebook.com/docs/app-ads/formats/playable-ad)

- The two pages disagree. The help page allows one HTML of 5 MB, or a ZIP of 5 MB with 100 files. The developer page says the HTML
  file, or `index.html` in the ZIP, must be under **2 MB**. The tool keeps to 2 MB for the page; if yours is bigger use `meta-zip`,
  where the game's data is in separate .js files.
- `FbPlayableAd.onCTAClick()` opens the store; Meta knows the link. No `mraid.js`, no redirects, no XMLHttpRequest.
- Portrait, and it must adapt to the screen.
- GameMaker's own script has the word XMLHttpRequest in it. GMPlayableAds replaces that object, so nothing reaches the network, and
  squeezes the script, so the word isn't readable. The word does stand in the small part around the game. PlayCanvas
  [reports](https://developer.playcanvas.com/user-manual/editor/publishing/playable-ads/fb-playable-ads/) that Meta's uploader may show a
  warning about it that can be ignored. Not tried here.

## Mintegral

[Review guide](https://www.playturbo.com/review/doc), [asset specifications](https://helpcenter.mintegral.com/en/docs/asset-specs) (2026-09-10)

- A ZIP of 5 MB or less. The ZIP, the folder in it and the HTML have the same name: letters, numbers and underscores. (The help centre
  speaks of one HTML file; the review guide, which describes the test, wants the ZIP.)
- The page must also start when opened as a local file. Everything except JS and HTML is inside as text.
- The game calls `gameReady()`, `gameEnd()`, `gameRetry()` and `install()`; Mintegral calls the page's `gameStart()` and `gameClose()`.
- Up to 5 events of your own, described in `action.json`.
- The store button is visible the whole time; the one on the end card moves or shines. No close button of your own, no loading
  page, no opening of the store by itself. It must work with a mouse: the reviewers use one. A review takes 3 to 5 working days.
- Try it: [test tool](https://www.playturbo.com/review).

## TikTok and TikTok Ad Network (Pangle)

[Playable ads](https://ads.tiktok.com/help/article/playable-ads),
[how to create them](https://ads.tiktok.com/help/article/how-to-create-tiktok-pangle-playable-ads) (both September 2026)

- A ZIP under 5 MB with `index.html` and `config.json` (`playable_orientation`: 0 both, 1 portrait, 2 landscape) at its root.
- The page loads TikTok's script at the end of the body, before its own; `window.openAppStore()` opens the store.
- No `mraid.js`, no requests, no redirects. Their preview doesn't open the store.
- The pages say nothing about sound or the number of files.

## Liftoff (formerly Vungle): not confirmed

Their support pages refuse automated reading, so nothing here comes from Liftoff itself. Guides by other companies (Luna, Admiral, Segwise)
say: `ad.html` alone or in a ZIP, 5 MB, `Liftoff.open()` or `mraid.open()`, and a test tool called Creative Verifier. The messages
`download` and `complete` to the parent page and `ad-event-pause` / `-resume` / `-close` from it are how Vungle's playables used to work; no page confirmed it.
**Ask Liftoff for their current guide before you use this file.**

## Moloco: not confirmed

Their help centre refuses automated reading too. A search engine's excerpt of it and Segwise's guide say: one HTML under 5 MB, no ZIP,
no `mraid.js`, `FbPlayableAd.onCTAClick()` without parameters, both orientations. **Check with Moloco before you use this file.**

## ironSource: closed

ironSource Ads stopped for advertisers on 2026-04-30, and the ironSource Exchange closes on 2026-12-31
([Unity's announcement](https://unity.com/products/ironsource-ads-sunset), updated 2026-11-16). LevelPlay is a mediation service: it shows other networks' ads
and takes no playables itself. Asking the tool for `ironsource` prints this and points to `unity`.
