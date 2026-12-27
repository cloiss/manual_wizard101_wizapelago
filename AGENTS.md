# Wizapelago — Agent Guide

## Purpose

Wizapelago is a **Manual Archipelago apworld** that randomizes the first world
(Wizard City) of the MMORPG **Wizard101**. A player starts a fresh character on a
free-to-play account, plays through Wizard City quests, and must only use abilities
the Archipelago server says they have received (areas, buildings/instances, equipment
slots, vendors, teleports, spells, item cards, treasure cards, school). Completing a
quest check in the Manual client sends the item placed there to another player (or
back to yourself in solo). Default goal: defeat Lord Nightshade; module/short goals
end at earlier bosses (Akilles, Harvest Lord, Roberto, Alicane, Melweena, Foulgaze).
A solo game is roughly 2–5 hours.

This is an **honor-system** game: nothing reads Wizard101 memory or enforces rules
in-game. Logic in this repo is a promise between generator, tracker, and player.

## Architecture at a glance

```text
Archipelago (generator + server, external install)
  └─ Manual apworld code (vendored here, upstream ManualForArchipelago/Manual)
       ├─ data/*.json        ← this project's game definition (items/locations/…)
       └─ hooks/*.py         ← this project's custom generation logic
            │  packaged as manual_wizard101_wizapelago.apworld (zip of the folder)
            ▼
  Player yaml (yamls/) ──► generated .zip ──► hosted ──► Manual Client
                                                           ▲            │
                    Wizard101 (played manually) ───────────┘            │
                    Auto von WizMark (optional client, second apworld) ─┘
                    Universal Tracker (optional, shows logic-green locations)
```

- **Game name** registered with Archipelago: `Manual_Wizard101_Wizapelago`
  (`data/game.json`: game `Wizard101` + creator `Wizapelago`).
- **Honor/manual checking**: locations are checked by clicking in the Manual
  client, except locations Auto von WizMark detects from the game log (below).

## Repository layout

| Path | What it is |
|---|---|
| `manual_wizard101_wizapelago/` | The apworld. Zipped as `manual_wizard101_wizapelago.apworld`. |
| `manual_wizard101_wizapelago/data/` | **Authoritative game data** — edit here (see Data files). |
| `manual_wizard101_wizapelago/hooks/` | **Project customisations** to the Manual framework (see Hooks). |
| `manual_wizard101_wizapelago/*.py` (top level) | **Vendored upstream Manual framework** (`ManualWorld` in `__init__.py`, `Rules.py`, `Regions.py`, `Items.py`, `Locations.py`, `Options.py`, `ManualClient.py`, `Data.py`, …). Treat as upstream: don't hand-edit casually; sync deliberately from Manual. |
| `manual_wizard101_wizapelago/test/manual_test.py` | Minimal `WorldTestBase` placeholder. There is no comprehensive test suite. |
| `auto_von_wizmark/` | Second apworld: `Auto von WizMark`, an auto-marker client (`WizClient.py`). |
| `.opencode/skills/wizard404-query/` | Project skill for querying the Wizard404 API. `SKILL.md` (workflow, ID semantics, rate limits, Wizapelago field mapping) + `scripts/wizard404.py` (stdlib-only client). Load skill `wizard404-query` before looking up game data on Wizard404. |
| `yamls/` | Six player templates: `01-Beginner`, `02-Recommended`, `03-Insane`, `04-Module-Short`, `05-Module-Medium`, `06-Module-Long`. **Always start from one of these** — e.g. the recommended `exclude_locations` are load-bearing. |
| `docs/` | Player-facing docs: `Items.md`, `Locations.md`, `Modules.md`, `Options.md`. Keep in sync with data/options changes. |
| `scripts/` | `add_sort_keys.py` (regenerates `sort-key` in items/locations), `make_creatures_json.py` (regenerates `creatures.json` from game files; needs `katsuba`/`wiztype`, `Root.wad`, and a running/extracted Wizard101 — Windows paths). |
| `Makefile` | **Windows/PowerShell-only**, hard-coded paths (`D:\ProgramData\Archipelago`, `C:\Program Files (x86)\…\Wizard101\Bin`). Targets: `package`, `install`, `generate`/`gen`, `host`, `client`, `package-automark`, `add-sort-keys`, `follow-log`. Won't run as-is on Linux/macOS. |
| `README.md` | Player setup guide (software versions, first-time flow). |

## Data files (`manual_wizard101_wizapelago/data/`)

Each JSON carries a `$schema` URL to the upstream Manual schema — check it before
changing a file's shape. `Data.py` loads these into `game_table`, `item_table`,
`location_table`, `region_table`, `category_table`, `option_table`, `meta_table`,
`event_table` (passed through the no-op hooks in `hooks/Data.py`).

- **`items.json`** (~260 items). Fields: `name` (`Area-…`, `Building-…`, `Slot-…`,
  `Teleport-…`, `SpellCard-…`, `ItemCard-…`, `TreasureCard-…`, `Vendor-…`,
  `School-…`), `category` (e.g. `05 SpellCard`, `School-Storm`, `SpellCard-Rank 1`),
  `progression`/`useful`/`trap`, `count`, `value` (`damage`, `rank`, `level`,
  `training_points` — consumed by logic in `hooks/Rules.py`: `advDamage`,
  `canTrainSpell`), `sort-key`. TreasureCard filler is mostly **generated at
  generation time** (`generate_tc_pool` in `hooks/World.py`); don't expect every TC
  in the pool to be a static entry.
- **`locations.json`** (~211 locations/checks). Fields: `name`
  (`Questgiver: Quest Name (Clarifier)`, or `MAIN: …`), `category` (region category
  + `Quest`), `region`, `requires` (logic DSL string, see below), `xp` (drives level
  gating), `log_msg` (exact Wizard101 sound/dialogue log line Auto von WizMark
  tails, format `|Sound_Dialogue_001|WorldData|Sound/Dialogue/….mp3`), `sort-key`,
  optional `module` (see Modules/goals), `_comment` (human notes, e.g. XP breakdown).
  Only quest-category locations with `xp` feed the XP/level system.
- **`regions.json`** (~32 regions). DAG: `connects_to`, `requires`, `starting: true`
  on `Start`, optional `module`. Region names are CamelCase (`UnicornWay`,
  `Triton-HarvestLord`, …) distinct from item names (`Area-Triton Avenue`).
- **`options.json`** — core overrides (`goal`, `death_link: false`,
  `filler_traps`) + user options (school, special item locations, starting
  inventory, logic toggles, check-location toggles, modules). **Option keys are
  referenced by name** in yamls, `game.json` `starting_items.yaml_option`s, and
  hooks (`get_option_value(…, "primary_school")`). Renaming a key breaks all three.
  Names starting with `_` are disabled examples.
- **`game.json`** — `game`, `creator`, `filler_item_name` (`Filler TC`), and
  `starting_items` blocks (item/category + optional `yaml_option` gate).
  Hook-added blocks use `"_comment": "REMOVE"` so they're stripped per-player.
- **`categories.json`** — hidden grouping categories (`UsefulFiller`, `FillerItem`,
  `School-…`, `Reagents`, `Smiths`, `Books`, …) used by hooks and location groups.
- **`events.json`** — 3 mirror events (`Event-CompletedCyclops/Triton/Firecat` via
  `copy_location`). Distinct from the `[QI]`/`[QL]` fake-event system in hooks.
- **`creatures.json`** (~7,000 mobs: name, health, boosts/resists) — generated by
  `scripts/make_creatures_json.py` from `Root.wad`. **Reference data only**: nothing
  loads it at generation time today. Regenerate rather than hand-edit.
- **`meta.json`** — webworld/docs blurb shown on the Archipelago host.
- **`docs/setup_en.md`** — shipped inside the apworld as the setup tutorial.

## Hooks (`manual_wizard101_wizapelago/hooks/`) — where the real logic lives

Upstream Manual calls these at fixed generation stages
(`create_regions → create_items → set_rules → generate_basic → pre_fill`).
`hooks/Data.py` and `hooks/Options.py` are currently pass-through stubs.

**`hooks/World.py`** — main customisation:
- `before_create_regions`: resolves Random/Any primary+secondary school (and drops
  secondary == primary); forces street/post-streets modules to match the goal boss.
- `checkModuleStringForArea`: evaluates `module` strings — `#Module:count#` keeps an
  entry only if that module setting ≥ count; `$Goal$` *removes* entries at/after
  the chosen goal; supports `{customFunc(args)}` calls.
- `after_create_regions`: strips locations/regions by module, by check-location
  options (reagents/chests/smiths/books — with alias renames like
  `Zeke: Find the Smiths (5/10 Smiths)`), and by non-primary school; prunes
  locations whose required level is unreachable given total location XP; adds
  `[QI]<quest>` item + `[QL]<quest>` location fake events for every Quest location
  (this is how quest XP enters the collection state).
- `before_create_items_starting`: adds only primary+secondary school spells to the
  pool; injects starting-inventory blocks (mark/mount location, random rank-1 item
  cards, primary rank 1/2 spell); warns if the player starts with no damage.
- `before_create_items_filler`: removes items excluded by modules or whose spell
  `value.level` exceeds the max level reachable from total XP; caches
  `world.final_total_xp` / `final_max_level`.
- `after_create_items` + `generate_tc_pool`: replaces generic filler with a curated
  treasure-card pool (quest-reward TCs always included, e.g. Kraken/Ghoul when their
  modules are on) plus occasional useful filler.
- `after_set_rules`: copies access rules onto `[QL]` mirrors; special-cases Smiths
  (needs all enabled street areas) and Books (needs region + boss `Building-` item,
  but *not* boss-kill damage).
- `after_collect_item`/`after_remove_item`: `[QI]` items add/subtract their
  location's `xp` in `state.prog_items` under the `VALUE/xp` key (see Helpers).

**`hooks/Rules.py`** — callable from `requires` strings:
- `wizReach(loc)`: named composite reachability (`PostUW`, `To Muldoon`,
  `Golem Court`, `Shopping District`, `Apples`, `Fodder`, `Ravenwood`, …).
- `specialItemCheck(player, checkpoint)`: enforces `mark_location` /
  `mount_location` / `rank_2_spell_location` / `teleport_button_location` options
  at `Rattlebones` / `Muldoon` / `Mid-Streets` checkpoints (bypassed for Universal
  Tracker's fake generation).
- `advDamage(n)`: sums `value.damage` over *usable* spell/item cards (checks level,
  Ravenwood access, and training points via `canTrainSpell`/`hasTrainingPoints`).
- `hasLevel(n)` / `hasXP(n)`: XP from `[QI]` items vs `level_xp_requirements`
  (levels 1–15 table). `hasXP` **fails open** if the world's total XP is below the
  threshold, so unreachable-by-XP requirements don't strand generation.
- `hasTrainingPoints(n)`: 1 TP per 4 levels (4–20) then per 5 (25–170), capped at
  `final_max_level`, +1 for `MAIN: To Ravenwood!`.

### Quest fake-events: `[QI]` items and `[QL]` locations

- **Auto-generated, never hand-written**: at the end of `after_create_regions`
  (after module/option/school/level pruning), every surviving location whose
  `category` includes `Quest` gets a `[QL]<name>` mirror location in the same
  region, holding a locked progression `[QI]<name>` item. Pruned locations get
  neither, and their XP stops counting. Don't add `[QI]`/`[QL]` entries to
  `data/*.json` — the prefixes are reserved, and creation failures are silently
  swallowed (`except: pass`), so a missing mirror usually means the quest was
  pruned or lacks the `Quest` category.
- **Rules**: `[QL]` locations aren't in `location_table`, so vendored `set_rules`
  gives them no rule; `after_set_rules` copies the original location's
  `access_rule` (own `requires` + region `requires`) onto the mirror. A `[QL]`
  is therefore reachable exactly when its quest is.
- **XP flow**: collecting a `[QI]` item (`after_collect_item`) adds the quest's
  `xp` to `state.prog_items` under `VALUE/xp`; `after_remove_item` subtracts it —
  keep the pair symmetric. This is what `hasLevel`/`hasXP`/`hasTrainingPoints`
  read (XP is derived from the `[QL]` location name, so it must match a
  `locations.json` entry). No `xp` → mirror still created, adds 0. `[QL]`s are
  generation/tracker-internal only: not Manual-client checks, and they don't
  affect Auto von WizMark's positional IDs (those are over `locations.json`).
- **Feeding the XP economy**: a location joins it via `Quest` in `category`
  (that's the trigger — not its name or region) plus an integer `xp`.
  `get_locations_total_xp` sums `xp` over locations still present after pruning
  and groups level-gated XP by the `required_level` field; the guard there
  raises if total XP reaches the highest level in `level_xp_requirements`.
- **Referencing quest completion from logic**: `[QI]` names contain `:` (the
  quest name), so `|[QI]Quest Name|` in a `requires` string is misparsed as
  `item:count` by the vendored parser — use a hook function doing
  `state.has("[QI]" + name, player)` instead. Precedent:
  `hasTrainingPoints` hardcodes `[QI]MAIN: To Ravenwood!`, so renaming that
  quest must update `hooks/Rules.py`. Note generation/UT sweeps are transitive:
  gating B on A's `[QI]` orders fill spheres, but both can still display
  in-logic in the same sweep.
- Distinct from `events.json` mirror events (`Event-Completed…` via
  `copy_location`): those are real events other `requires` strings reference,
  and QL creation explicitly skips them.

## Generation flow (what a change affects where)

1. `stage_assert_generate` validates data tables (`DataValidation.py`).
2. `before_create_regions` fixes schools/modules from options.
3. Regions + locations are created from JSON, then `after_create_regions` prunes
   by module/goal/options/school/level and mirrors quests as `[QI]`/`[QL]` events.
4. Item pool built from `items.json` counts, filtered to primary/secondary schools,
   starting inventory pulled out, module/level-ineligible items removed, filler
   replaced by the TC pool.
5. `set_rules` compiles `requires` strings (Manual DSL + hook functions above).
6. Fill places items at checks; `fill_slot_data` ships option values to the client
   (and to Universal Tracker, which re-generates via `re_gen_passthrough`).

## Auto von WizMark (`auto_von_wizmark/`)

A separate Archipelago client apworld. It tails `WizardClient.log` next to the
running `WizardGraphicalClient.exe` (found via PowerShell `Get-Process`) and, when a
line contains a location's `log_msg`, sends a `LocationChecks` for that numeric id.
Consequences:

- **Wizard101 must be opened before the client**, and **sound must be on** (the log
  lines are sound events). It exits immediately if the game isn't running.
- Only locations with a `log_msg` auto-mark (~140/211). Reagents, chests, housing
  items, smiths, and some books are manual — by design, not a bug.
- ID mapping is positional over `locations.json` `"data"` order, so **reordering
  that array breaks already-generated seeds' auto-marking**. `make package-automark`
  copies `locations.json` into the folder temporarily for packaging.
- Login game string is hard-coded `Manual_Wizard101_Wizapelago` in `WizClient.py`.

## Resources

Read these before changing data or logic — they are the sources of truth outside
this repo:

| Resource | Use it for |
|---|---|
| [Manual (upstream)](https://github.com/ManualForArchipelago/Manual) — start with `docs/manual/overview.md` | The framework this repo vendors. Data JSON formats (see the `$schema` link at the top of each `data/*.json`), hook APIs, `requires`-string DSL, client behaviour. Check upstream before editing vendored top-level `.py` files or `hooks/` signatures. |
| [Archipelago](https://github.com/ArchipelagoMW/Archipelago) / [archipelago.gg](https://archipelago.gg) | Generator/server this apworld plugs into. Pinned versions in `README.md`/yamls: Archipelago 0.6.7, Manual stable 20260319, Universal Tracker v0.2.32. `archipelago.gg/check` validates yamls; [world API docs](https://github.com/ArchipelagoMW/Archipelago/blob/main/docs/world%20api.md) for `World`/`CollectionState` concepts. |
| [Wizard404](https://wizard404.com/) — **use the `wizard404-query` skill** (`.opencode/skills/wizard404-query/`, script `scripts/wizard404.py`) | Automated Wizard101 wiki parsed from game files, with a public API ([docs](https://wizard404.com/api-docs) · [OpenAPI spec](https://wizard404.com/api/v1/openapi.json)). Best first stop to verify a spell's `value` fields or a mob's stats: load the skill / run its script for targeted lookups (spells, mobs incl. drops/deck/cheats/combat-stats, quests, zones incl. lookup by internal path, NPCs, items, talents, events) instead of scraping pages. **robots.txt: `search=yes, ai-train=no, use=reference`** — single-purpose lookups only, no bulk harvesting, no training use; respect the API rate limits (script backs off on 429). Key trap: detail endpoints take `template_id` (`parsed_data.template_id`/`promoted_template_id`, `templateId` in slim lists), **not** `item_id`/`item_version_id`; duplicates exist (PvP/heroic/treasure variants) — disambiguate by `object_name`/level. **Beta** — quest pages/endpoints and some cheats/drops are incomplete, so cross-check quest endpoints on the Central Wiki. |
| [Wizard101 Central Wiki](https://wiki.wizard101central.com/wiki/Wizard101_Wiki) | Long-running community wiki. Cross-check exact quest names, objectives, **where a quest actually ends** (some end in unexpected areas — see README's Foulgaze/Haunted Cave note), spell training prerequisites, vendor inventories, reagent/chest/book locations. Location names in `locations.json` must match in-game quest names exactly. |
| Wizard101 game files + client log | `WizardClient.log` is ground truth for `log_msg` strings (use `make follow-log`). `Root.wad` via `scripts/make_creatures_json.py` (`katsuba`/`wiztype`) is ground truth for mob health/resists in `creatures.json`. |
| In-repo docs | `README.md` (player setup), `docs/Items.md` / `docs/Locations.md` / `docs/Modules.md` / `docs/Options.md` (player-facing rules), the six `yamls/` templates (recommended option values). Prefer these over guessing option semantics. |

## Conventions & gotchas

- **Edit `data/*.json` + `hooks/`; leave vendored framework files alone** unless
  deliberately syncing upstream Manual (the top-level `.py` files in
  `manual_wizard101_wizapelago/`).
- **Names are API**: location names (`Questgiver: Quest Name (Clarifier)`), item
  names, option keys, region names, and category names are string-referenced from
  hooks, yamls (`exclude_locations`, `start_location_hints`), `game.json`
  starting items, and `wizReach`. Renames must search the whole repo.
- Adding a **location**: set `region`, `category` (include `Quest` if it's a quest —
  that plus `xp` is what generates its `[QI]`/`[QL]` pair, see Hooks),
  `requires`, `xp` if it's a quest, `log_msg` if Auto von WizMark should detect it,
  `module` if module/goal-gated — then run `scripts/add_sort_keys.py` and check
  `docs/Locations.md`.
- Adding a **spell/item card**: set `category` school/rank groups and, if it should
  count for combat logic, `value: {damage, rank, level, training_points}`.
  Primary-only spells need the `PrimaryOnly` category handling in
  `before_create_items_starting`.
- Adding an **option**: define it in `data/options.json`, wire it in hooks
  (`get_option_value` / `is_item_enabled` / `resolve_yaml_option`), update all six
  yamls if players should see it, and document it in `docs/Options.md`.
- **Modules/goals**: `module` strings use `#Name:count#` (keep if setting ≥ count)
  and `$Goal$` (drop if this goal is chosen). Three files must agree: `options.json`
  module/goal values, `hooks/World.py` `module_values`/`goal_values` +
  `before_create_regions` goal adjustments, and `docs/Modules.md`.
- **XP/level economy is delicate**: total quest XP determines reachable level,
  which prunes both locations (`after_create_regions`) and items
  (`before_create_items_filler`). Changing `xp`, `level_xp_requirements`, or adding
  many quests can silently drop content — or trip the guard that raises if total XP
  reaches the highest defined level.
- **Logic composition & DSL traps**: a location's effective rule is its own
  `requires` *and* its region's `requires` (vendored `checkBothLocationAndRegion`),
  so a region-level gate blocks everything in the region — prefer per-quest gates
  (the Olde Town level-5 pattern). In `|Item|` form the parser splits on the first
  `:` as a count, so item/quest names containing `:` can't be used that way (see
  `[QI]` under Hooks); `{func(...)}` args split on commas, and one level of
  parentheses inside an arg is OK.
- **Damage-proxy philosophy**: sequential quests are deliberately not chain-gated
  on completion; `advDamage` thresholds (≈ mob HP) plus XP growth approximate
  in-game order. A follow-on quest showing in-logic at the same threshold as its
  predecessor (e.g. Ceren→Oriel / Monsters and Mazes at 80, same as Skeleton Crew)
  is accepted design — a bug report to that effect was false. Don't add completion
  prerequisites without play evidence.
- **PostOneStreet vs PostStreets**: `before_create_regions` forces
  `module_poststreets` on only for Nightshade and off for
  Akilles/HarvestLord/Alicane; Melweena/Roberto/Foulgaze goals keep the yaml
  value. A region gated on a street-completion event must not also carry the
  `#PostStreets#` module or it vanishes in `none` seeds (the PostOneStreet bug;
  the Foulgaze region is the precedent). Whether an `Event-Completed…` exists for
  a goal depends on `$Goal$` stripping of its `copy_location` source (e.g. the
  Firecat event exists under Melweena because Alicane's location isn't
  `$Melweena$`-stripped). `$Goal$` tokens are equality-only ("chosen goal is
  not X"), not ordering comparisons, despite the `goal_values` numbering.
  PostOneStreet itself carries `$Alicane$ and $HarvestLord$ and $Akilles$`, so
  first-boss (short) goals exclude the side systems entirely — even if another
  enabled street could complete its event — while Roberto/Melweena/Foulgaze/
  Nightshade keep them.
- **Sort-key contiguity**: numbering runs per contiguous `category[0]` block in
  array order (manual/book entries are `000 …` and don't reset the counter), so
  keep reordering moves within a category block or numbering restarts.
  `add_sort_keys.py` dumps with `indent=4, ensure_ascii=False`, byte-identical to
  the current files, so scripted reordering is diff-safe.
- `sort-key`: regenerated by `scripts/add_sort_keys.py` (manual/book locations sort
  first as `000 <type-letter> …`: A Reagents, B WoodenChests, C SilverChests,
  D HousingItems, E Books (incl. the Boris book counter), F everything else —
  Smiths, Apprentice Tower, the Zeke counter — alphabetical within each letter).
  Run it after adding/reordering items or locations; don't hand-maintain.
- **Packaging**: an `.apworld` is just a zip of the folder (`make package`).
  `*.apworld`, `.vscode/`, `poptracker/`, `scripts/*.wad`, `scripts/types.json` are
  gitignored — don't commit them. Testing generation requires an Archipelago +
  Manual install (not vendored here); the in-repo test is only a stub.
- **Dev environment is Windows-centric**: Makefile, Auto von WizMark's process
  lookup, and the creatures script all assume Windows paths/PowerShell. Assume
  Linux agents can edit data/hooks and validate JSON, but can't run the full
  generate/host/play loop without that setup.
