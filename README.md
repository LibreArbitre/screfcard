# SCRefCard

Printable reference cards for your Star Citizen bindings: **[sc.edrefcard.info](https://sc.edrefcard.info/)**

Save your control profile in the game, upload it, and get one card per controller: a photo of your stick, throttle or pedals with each action written next to the button it is on, plus your keyboard. Print it, or keep it on a second screen.

The site has been open since 14 December 2026, in English, French and German.

## What it does

- Reads the layout file Star Citizen writes when you save a control profile (*Options › Keybindings › Control Profiles*): `StarCitizen\LIVE\user\client\0\controls\mappings\layout_<name>_exported.xml`.
- Draws a photo card for each controller on the [supported devices](https://sc.edrefcard.info/devices) page, and the older templates (X52, X56, T.16000M, Warthog...).
- Keypads that type keyboard keys (Razer Tartarus V2 and Pro) get a photo card too, filled with the keyboard bindings of the keys they send.
- Any other controller, vJoy devices included, gets a text card that lists its bindings by action group.
- Keyboard as a picture (QWERTY, QWERTZ, AZERTY) or as a text list.
- Colours by action group or by modifier, a choice of the groups to print, PDF in A4 or Letter, card text in English, French or German.
- A [public catalogue](https://sc.edrefcard.info/list) of the cards players chose to share, to borrow ideas from, searchable by controller name. A card can also stay unlisted, seen only by people who have its link.
- A controller without a photo card? The button on the card page reports it, and the card is made from the player's own profile.

## Coming next

- A converter from an Elite Dangerous `.binds` file to a Star Citizen profile, for people who play both. It works on the test site and waits for a check in the game.
- Reading Joystick Gremlin profiles, so that players who go through vJoy get cards of their real hardware.
- The search by command and the unbound commands of EDRefCard, which need Star Citizen's own data first.

Feedback is welcome: [open an issue](https://github.com/LibreArbitre/screfcard/issues), or use the [contact form](https://sc.edrefcard.info/contact).

## How it relates to EDRefCard

SCRefCard is the Star Citizen version of [EDRefCard](https://github.com/brammmers/edrefcard2) ([edrefcard.info](https://edrefcard.info/)), which does the same for Elite Dangerous. The two sites share their card engine and their controller cards:

- **Code**: this repository takes EDRefCard's `main` branch a few times a year and keeps the Star Citizen part in its own folders (`www/sc/`, `tools/sc_*`, `tests/sc/`). EDRefCard stays specific to Elite Dangerous. [docs/FORK.md](docs/FORK.md) explains how the two are kept in step and lists the shared files this fork changes.
- **Controller cards**: a photo card is made once, on edrefcard.info, and copied to sc.edrefcard.info every night. A controller added for one game serves both.

`ChangeLog.md`, `CONTROLLER_MAPPING_GUIDE.md` and `docs/TESTING.md` come from EDRefCard and describe the shared engine.

## Running it

Running, testing and deploying work as in EDRefCard: see [its README](https://github.com/brammmers/edrefcard2#readme). The game an instance serves is chosen with the `GAME` environment variable: `sc` for this site, `ed` (the default) for Elite Dangerous. The Star Citizen tests are in `tests/sc/`.

## Credits

- EDRefCard was created by Richard Buckle in 2017, and is maintained by brammmers and its contributors.
- The ship pictures on the home page come from the RSI Fankit, shown as its terms ask.
- The Star Citizen test profiles in `tests/fixtures/sc/` come from [SC Profile Editor](https://github.com/Osiris-DevWorks/sc-profile-editor) by Osiris DevWorks (MIT, see the licence file next to them).

## Licence

MIT, as EDRefCard: see [LICENSE](LICENSE).

This is an unofficial fan project, not affiliated with the Cloud Imperium group of companies or with Frontier Developments. Star Citizen and Elite Dangerous are trademarks of their respective owners.
