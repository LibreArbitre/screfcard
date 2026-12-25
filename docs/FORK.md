# Keeping the fork in step with EDRefCard

screfcard follows [brammmers/edrefcard2](https://github.com/brammmers/edrefcard2). EDRefCard stays specific to Elite Dangerous; everything about other games lives here. The goal is that merging EDRefCard's `main` stays a routine operation.

## Remotes

```
origin    https://github.com/LibreArbitre/screfcard.git
upstream  https://github.com/brammmers/edrefcard2.git   (fetch only)
```

Pushing to `upstream` from this repository is disabled on purpose (`git remote set-url --push upstream no_push`). Changes meant for EDRefCard are made in an EDRefCard checkout and proposed there.

`README.md` is always ours: `.gitattributes` gives it the `ours` merge driver, which each clone has to declare once:

```
git config merge.ours.driver true
```

## Merging EDRefCard

A few times a year, or when EDRefCard fixes something this site needs. The two projects are not kept in lockstep: a gap between two alignments is accepted.

The merge is made on a branch cut from `main`, so that work still being tried on `dev` never reaches production with it. The same branch then goes to `dev` (staging), and to `main` once approved:

```
git fetch upstream
git switch -c align-edrefcard-<date> origin/main
git merge --no-ff upstream/main
python -m pytest
git switch dev && git merge --no-ff align-edrefcard-<date>
```

Last alignment: 2026-12-25, EDRefCard `6c31a6f`.

Then:

1. Run the whole test suite: the Elite Dangerous tests must stay green, they prove the shared engine still works.
2. Look at what EDRefCard changed in the templates this fork overrides (list below) and carry the change over if it applies.
3. Look for anything of EDRefCard that reads the uploaded file as text (`Device="..."`): a layout has no such attribute. That is what `GameProfile.hardware` is for.
4. Run `python tools/sc_theme_overrides.py` when `ed.css` changed.
5. Push `dev`, check the CI, deploy the staging.

## Rules

- Star Citizen code goes in its own folders: `www/sc/`, `tools/sc_*`, `tests/sc/`.
- A fix to the shared engine found while working on Star Citizen is made in EDRefCard first, then comes back with the next merge. It is never written straight into this repository.
- A shared file is only touched to plug in the game registry (`www/game.py`). Each such change is listed below with its reason, so the next merge conflict is expected.
- The uploaded file keeps the internal name `<id>.binds` whatever the game: storage, backups and the render cache rely on it.

## Shared files changed in this fork

| File | Change | Why |
|---|---|---|
| `README.md` | Replaced | This project's own presentation (merge driver `ours`) |
| `.gitattributes` | `README.md merge=ours` | Keeps our README on merges |
| `www/app.py` | Reads `GAME` at start-up through `game.current()` | An unknown game stops the start-up |
| `docker-compose.prod.yml` | Passes `GAME` (default `ed`) | The container only receives the variables listed there |
| `www/app.py` | Loads `game.templates` (`www/sc/templates`) before `www/templates` | The game's own pages |
| `www/app.py` | Runs `game.prepare(app)`, gives templates `game` | Colours of the game's groups; accepted file type on the form |
| `www/scripts/parser.py` | `parseBindings(..., catalogue=None)` | Another game's commands, read in the Elite Dangerous format |
| `www/web.py` | `generate` and `show_binds` read, title and validate through `_game()`; unbound commands and similar cards only when the game has them | One code path for every game |
| `www/api.py` | Same as `web.py` for `/api/v1/generate` | Same |
| `www/templates/index.html` | `accept` of the file field from `game.upload_suffixes` | `.xml` for Star Citizen |
| `www/file-upload.js` | Checks the file name against the field's `accept` | Same |
| `www/web.py`, `www/api.py` | `render_list_cards` after the legacy cards, when the game has `list_cards` | Star Citizen: unknown sticks and vJoy devices get a card |
| `www/game.py` | `namer` / `device_names(text)`; `list_cards` feature and `list_only` devices (mouse, gamepad) for Star Citizen | Controller names on the list cards; no notice for a mouse |
| `www/web.py` | `_unknown_warning` (listed-controller notice), `_catalogue_devices` (a listed controller stored under its name); the empty-file error also looks at the visual keyboard (now in EDRefCard too) | A keyboard drawn only as the visual keyboard was reported as an empty file |
| `www/notices.py` | Pattern of the listed-controller notice | Translated at display time |
| `www/web.py` | `_render_signature` asks the game for the hardware ids (`GameProfile.hardware_ids`), `_render_build` adds the game's own files (`GameProfile.drawing`) | A layout names its sticks by `Product`, not `Device`: without this, a new photo card or a change of the Star Citizen catalogue would leave the cached cards as they were |
| `www/web.py` | At most `_MAX_UNKNOWN_DEVICES` (8) list cards and unnamed controllers per file | A 500 KB layout can name 7,700 invented sticks, each with its image |
| `www/app.py` | Scheduler jobs of `command_popularity`, `unknown_report` and `card_search` removed when the game lacks the feature | They read Elite Dangerous files and find nothing in a layout |
| `www/contact.py` | Subject and sender name from `game.current().site_name`; `CARD_URLS` gives the Star Citizen card address | Both sites write to the same mailbox: `[SCRefCard]` in the subject, and `CONTACT_TO=support+sc@edrefcard.info` on this site, tell their mails apart |
| `www/templates/list.html`, `www/templates/refcard.html` | The search hint and the "New controller?" button only when the game has `card_search` / `transpose` | Star Citizen has neither (its pages answer 404, `sc.site.ELITE_ONLY_PAGES`) |

## Engine hooks now in EDRefCard

`www/scripts/renderer.py`, `www/i18n.py` and `tests/test_engine_hooks.py` are EDRefCard's own again (edrefcard2 `07e098e`, on its `dev` branch, 2026-12-14). Their hooks are off in EDRefCard and set by `sc.site.setup` / `sc.catalogue.register_styles` here:

| Hook | Set here to |
|---|---|
| `renderer.CARD_GAME_LABEL` | `'Star Citizen'`, written before the address on every card |
| `renderer.TEMPLATE_OVERRIDES` | `www/sc/titles.py`: legacy backgrounds without "Elite: Dangerous" in their title |
| `renderer.LEGEND_GROUPS` / `LEGEND_CATEGORIES` | The Star Citizen groups in the legend of the visual keyboard |
| `renderer.createDeviceListImage` | List cards, called by `web.render_list_cards` |
| `i18n.OVERLAYS` | `www/sc/translations`: French and German pages in Star Citizen words |

A change to these hooks is made in EDRefCard first, never here.

`www/game.py` and `tests/test_game.py` are new files, written so that they can be proposed to EDRefCard unchanged.

`tools/photo_cards.py` (copy of the published photo cards between two sites) is new too. The photo cards are data, not code: they are made once, on edrefcard.info (the source), and copied to sc.edrefcard.info every night at 05:15 UTC by `/usr/local/bin/screfcard-sync-cards.sh` on dp (`/etc/cron.d/screfcard-sync-cards`, log `/var/log/screfcard-sync-cards.log`). It runs `import --newer --validate`: new cards are added, cards retouched on edrefcard.info are updated, a card only screfcard has is never touched, and a card this site's engine cannot draw is refused and named in the mail. When something changed, or the copy failed, a `[SCRefCard]` mail goes to the contact mailbox. The script runs a copy of the tool, `/usr/local/lib/screfcard/photo_cards.py`: copy it again after changing `tools/photo_cards.py`. Not copied: a card unpublished or an alias removed on edrefcard.info. To copy at once, run the script by hand (`--dry-run` shows what would change), or the two commands:

```
# in the edrefcard.info container
python photo_cards.py export --db /app/www/configs/edrefcard.db --images /app/www/configs/controllers /tmp/cards.tar.gz
# in the screfcard container
python photo_cards.py import --db /app/www/configs/edrefcard.db --images /app/www/configs/controllers /tmp/cards.tar.gz
```

## Converter from Elite Dangerous

`/convert` (`www/sc/convert.py`, `www/sc/convert_site.py`, `www/sc/data/ed_to_sc.json`, templates `convert.html` and `convert_result.html`) turns an Elite Dangerous `.binds` file into a Star Citizen layout file. It touches no shared file, but leans on a few things of EDRefCard, each watched by `tests/sc/test_convert.py`:

| It uses | How | After a merge |
|---|---|---|
| `web.generate`, `web.show_binds` | The layout it writes is handed to the ordinary upload as the uploaded file (`convert_site._uploaded`), and the cards are read from the context of the `refcard.html` page those views render (`convert_site._rendered`) | `PageTests` fails when the upload form's fields or the page's context change |
| `web.show_binds` drawing on POST only | Images missing: the result page posts to its own address, `show_binds` draws and redirects back (`convert_site.result_page`) | `PageTests.test_missing_images_are_asked_for_by_the_page` |
| `www/templates/refcard.html` | `convert_result.html` shows the card images with the same addresses | `TemplateTests` fails when those addresses change |
| `scripts/transpose.keypads()` | Keypads that type keyboard keys and have no joystick of their own (Razer Tartarus V2): their joystick bindings are Elite's default preset, left out so that they do not take js1 from the real stick (`convert_site._keypads`). Those with a joystick of their own (Tartarus Pro) are converted after the real sticks | `KeypadTests`, `PageTests.test_a_keypad_that_types_keys_is_left_out_and_said_so` |
| `scripts/keyboardLayouts.py`, `scripts/controlsData.py`, `bindings/Defaults 3.3/` | Place of each key on French and German keyboards, names of Elite's commands, Elite's device names with their hardware ids, and Elite's presets as test files | `InputTests`, `TableTests`, `RoundTripTests` |

Next to a converted card's files, the configs volume holds `<id>-convert.json` (the report its result page shows) and `<id>-elite.xml` (the file that was sent). Neither is served; both are deleted with the card (`Config.ownedFiles`).

## Controllers by name, and keypads that type keyboard keys

`/list` and `/devices` name the controllers through EDRefCard's `scripts/controller_catalogue.py`, unchanged here. What a layout adds to it: a controller without a card is stored under its product name (`web._catalogue_devices`), so it is shown and found by that name; the mouse and the gamepad (`list_only`) are stored without a name and never shown. `tests/sc/test_controller_lists.py` checks this, and that the number on `/devices` is the number of cards its link opens.

A photo card with `reads_keyboard` (Razer Tartarus V2 and Pro) is filled with the keyboard bindings, which have the same key names in both games (`sc/inputs.py`). The card is drawn as soon as the layout names the keypad in `<options>` and binds one of the keys it types (`sc.parser.add_named_keypads`, `tests/sc/test_keypads.py`): a keypad seldom has a joystick binding of its own. Any other controller still needs a binding. The notice about inputs a controller does not have speaks of the order of the controllers (js1, js2...) here, not of a preset: `sc.site.EXTRA_INPUTS` in English, `sc/translations` in French and German. The nightly copy brings these cards here once `web.py` knows the field (`photo_cards.engine_reads_keyboard`).

## Templates overridden

In `www/sc/templates/`, loaded first when `GAME=sc`. After each merge, look at what EDRefCard changed in the original and carry it over when it applies.

| Template | Copied from | What differs |
|---|---|---|
| `index.html` | `www/templates/index.html` | Star Citizen texts, action groups instead of Elite's categories, no transpose or search tools, no game image yet, fan site notice |
| `base.html` | `www/templates/base.html` | Title, description, footer notice, `sc/static/sc-theme.css` after every page's styles |

`www/sc/titles.py` takes "Elite: Dangerous" out of the title drawn in 52 legacy card backgrounds (`www/res/*.jpg`), keeping the leader lines in place; the result is cached in `configs/sc-cache/templates`. `PREFIXES` pins each checked image by hash and `NO_PREFIX` lists the VIRPIL and Winwing ones whose title has no Elite: `tests/sc/test_titles.py` fails when EDRefCard adds or changes a template, look at its title then update the table.

`www/sc/translations/<lang>.po` translates the texts of the Star Citizen templates and the action groups, and replaces EDRefCard's translations that speak of Elite (`en.po` only for texts the page rewrite does not cover). `tests/sc/test_translations.py` fails when EDRefCard rewords one of them, or when a new text of the Star Citizen templates has no French or German. The fan site and trademark notices stay in English.

`www/sc/static/sc-theme.css` recolours EDRefCard's design (home.css, ed.css) in Star Citizen colours. `www/sc/static/sc-ed-overrides.css` recolours the orange that ed.css writes in full: it is generated, run `python tools/sc_theme_overrides.py` after a merge that changes ed.css.

The other shared pages are not copied: `www/sc/site.py` rewrites their few Elite Dangerous words in the HTML they produce (titles, the card page's download and share texts, the forum links...). `tests/sc/test_site.py` fails when EDRefCard changes one of those texts.
