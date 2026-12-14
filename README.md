# screfcard

**Status: early work, nothing usable yet.**

screfcard makes a printable reference card of your Star Citizen bindings: you upload the control profile you export from the game, and get your controllers drawn with each action written next to the button it is on.

It is a downstream fork of [EDRefCard](https://github.com/brammmers/edrefcard2) ([edrefcard.info](https://edrefcard.info/)), which does the same for Elite Dangerous. The card engine, the controller pictures and the button positions all come from there.

## Plan

1. Read the layout file Star Citizen exports (`layout_<name>_exported.xml`) and draw the cards of the controllers EDRefCard already supports.
2. Cover every Star Citizen action, the game's default bindings and the keyboard.
3. Give the site its own look, then open it at `sc.edrefcard.info`.
4. Bring over the rest of EDRefCard: search, unbound commands, controller swap.
5. Convert Elite Dangerous bindings into a Star Citizen profile, for people who play both.

Feedback and testers are welcome: open an issue, or say which controllers you fly with.

## How it relates to EDRefCard

EDRefCard stays specific to Elite Dangerous. This repository follows its `main` branch and adds the Star Citizen part in its own folders. Improvements useful to both, such as new controllers or rendering fixes, go to EDRefCard first and come back here with the next merge. [docs/FORK.md](docs/FORK.md) explains how the fork is kept in step.

Running, testing and deploying work as in EDRefCard: see [its README](https://github.com/brammmers/edrefcard2#readme). The game an instance serves is chosen with the `GAME` environment variable (`ed` by default).

## Credits

- EDRefCard was created by Richard Buckle in 2017, and is maintained by brammmers and its contributors.
- The Star Citizen test profiles in `tests/fixtures/sc/` come from [SC Profile Editor](https://github.com/Osiris-DevWorks/sc-profile-editor) by Osiris DevWorks (MIT, see the licence file next to them).

## Licence

MIT, as EDRefCard: see [LICENSE](LICENSE).

This is an unofficial fan project, not affiliated with the Cloud Imperium group of companies or with Frontier Developments. Star Citizen and Elite Dangerous are trademarks of their respective owners.
