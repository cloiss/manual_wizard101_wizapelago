---
name: wizard404-query
description: Query the Wizard404 Wizard101 wiki API (spells, mobs, quests, zones, NPCs, items/gear, talents, events; mob drops, decks, cheats and combat stats; zone lookup by internal path). Use whenever you need game-data facts — spell damage/level/trainer/school, mob health/level/resists, quest names/objectives/endpoints, zone internal names, vendor or item data — instead of guessing or scraping wiki pages.
---

# Wizard404 Query

Wizard404 (https://wizard404.com) is a Wizard101 wiki/database parsed largely
directly from game files. Its public JSON API is documented at
https://wizard404.com/api-docs with the OpenAPI spec at
https://wizard404.com/api/v1/openapi.json. Use the bundled script — do not
hand-roll requests or scrape HTML pages.

## Compliance (robots.txt) — non-negotiable

Wizard404's robots.txt declares: `Content-Signal: search=yes,ai-train=no,use=reference`.

- **Targeted reference lookups only.** Query for the specific spell/mob/quest/zone
  you are working on, then stop. No bulk downloads, no mirroring a corpus, no
  iterating list endpoints to harvest the database.
- **Never use responses to train models** or as a training corpus.
- Respect rate limits (below); the script paces and backs off, and so should you.
- No account, auth, mutation, or Wikimaster-only endpoints (see Exclusions).

## Quick start

Run the script that sits beside this file (`scripts/wizard404.py`, stdlib-only
Python 3, no dependencies). Resolve the path relative to this skill's directory:

```bash
python3 .opencode/skills/wizard404-query/scripts/wizard404.py search spells "Thunder Snake"
python3 .opencode/skills/wizard404-query/scripts/wizard404.py search mobs "Rattlebones" --limit 3
python3 .opencode/skills/wizard404-query/scripts/wizard404.py get spells 1488915959
python3 .opencode/skills/wizard404-query/scripts/wizard404.py combat-stats 35311,1340311
python3 .opencode/skills/wizard404-query/scripts/wizard404.py zone-lookup "WizardCity/WC_Streets/Interiors/WC_Unicorn_T1"
```

Output is JSON on stdout (compact summaries by default; `--full` for the raw
payload). Errors go to stderr with a non-zero exit.

## Workflow

1. **Pick the type**: `items`, `spells`, `mobs`, `zones`, `npcs`, `quests`,
   `talents`, `events` (recipes only support `preview`).
2. **Search first**: `search <type> "<name>"` (sends `?q=…`; `q` is required —
   without it the API returns `400 Search query required`). Default prints
   `--limit 5` summarized hits.
3. **Disambiguate duplicates.** The same display name recurs (e.g. three
   "Rattlebones": level 1/7/14; PvP/base/treasure variants of spells). Match on
   `object_name`, level, health, school, or `is_treasure_card` before using a hit.
4. **Get detail**: `get <type> <template_id>` for the full `parsed_data`.
   For lightweight hover-tooltip data use `preview <type> <template_id>`
   (items/mobs/zones/npcs only).
5. **Mob extras** (by template_id): `mob-drops`, `mob-deck`, `mob-cheats`
   (`--markdown` for text only), and bulk `combat-stats <id,id,…>`
   (effective health/level/school + resist/boost stats; unknown ids omitted).
6. **Zone by internal path**: `zone-lookup "<object_name>"` — exact,
   case-sensitive path as clients log it (from a search hit's `object_name`).
7. ** anything else**: `raw <path> [--param k=v]` for GETs inside the allowlist
   (the script refuses everything else).

## ID semantics — the trap

- Search/detail objects carry **three different ids**: `item_id`,
  `item_version_id`, and `parsed_data.template_id` (also `promoted_template_id`).
- **Detail/preview/combat-stats/deck/drops/cheats endpoints take `template_id`**
  (i.e. `parsed_data.template_id` / `promoted_template_id`). Passing `item_id` or
  `item_version_id` returns `404 … not found`.
- Slim list results (`list` command, `/api/v1/items`, `/api/v1/spells`, …) are flat
  objects whose id field is `templateId`. Their other fields are already parsed
  fields, not a nested `parsed_data`.
- List pagination params are `page` and `per_page` (default 20); the envelope has
  `data.items` plus `data.pagination {total,total_pages,page,…}`. A `limit` param
  is silently ignored. **Do not page through large lists** (robots: reference, not
  harvesting) — search instead.
- Search envelopes differ per type: `data.items` (spells/mobs/items), `data.zones`,
  `data.quests`, `data.npcs`, … The script normalizes this.

## Endpoint map (GET only)

| Type | List/search | Detail | Extras |
|---|---|---|---|
| items | `GET /api/v1/items?q=` | `GET /items/{template_id}` | `preview`, `nif` |
| spells | `GET /spells/search?q=` | `GET /spells/{template_id}` | — |
| mobs | `GET /mobs/search?q=` | `GET /mobs/{template_id}` (incl. resolved `drops`) | `drops`, `deck`, `cheats`, `cheats/markdown`, `combat-stats?ids=`, `preview` |
| zones | `GET /zones/search?q=` | `GET /zones/{template_id}` | `preview`, `lookup?object_name=` |
| npcs | `GET /npcs/search?q=` | `GET /npcs/{template_id}` | `preview` (trainer/shops/crafting chips) |
| quests | `GET /quests/search?q=` | `GET /quests/{template_id}` | — |
| talents | `GET /talents/search?q=` | `GET /talents/{template_id}` | list supports filtering |
| events | `GET /events/search?q=` | `GET /events/{template_id}` | `activity-mobs` |
| recipes | — | — | `preview` only |

Full spec, response schemas, and error envelopes:
https://wizard404.com/api/v1/openapi.json — fetch it when an endpoint's shape is
unclear; most list/search **query params are undocumented** there, so rely on the
probed behaviour recorded here (`q`, `page`, `per_page`, `ids`, `object_name`).

## Mapping Wizard404 data into this repo (Wizapelago)

- **Spells → `items.json`**: `parsed_data.school` / `required_school_name` →
  `School-<X>` category; `pip_cost[0].pips` (sum across school pips) → rank;
  `level_restriction` → `value.level`; `accuracy`, `description` /
  `advanced_spell_description` lines carry the damage numbers (there is no clean
  `damage` field — read them, hedging PvP variants via `adjectives`);
  `training_cost` and trainer sales in `acquisition.sold_by` → trainability.
  Cross-check `value: {damage, rank, level, training_points}` before editing.
- **Mobs → `creatures.json` / logic**: search `parsed_data.health`, `level`,
  `object_name`; `combat-stats` gives effective `Canonical*` resist/boost values.
  `creatures.json` boosts are derived as resist × −1 — compare, don't blind-copy.
  Disambiguate heroic/elite variants by level + `object_name` prefix.
- **Quests → `locations.json`**: exact `display_name`/`quest_name`, `goals`,
  `associated_worlds`, level — but the quest **endpoint/turn-in location** is a
  known Wizard404 gap (beta). Verify where a quest actually ends on the
  Wizard101 Central Wiki before writing `requires`/`region`.
- **Zones → `regions.json`**: `zone-lookup` by the client's logged internal path;
  `display_name`/`world_display_name` map to the human area name.

## Rate limits & errors

- Shared: 50 requests/10s and 120/min per client; per-endpoint: detail 60/min,
  list/search 120/min, preview 120/min, mob combat-stats 30/min.
  `429` responses carry `Retry-After` and `X-RateLimit-*` headers — the script
  retries at most twice, honouring `Retry-After` (capped). If it still fails,
  wait and narrow the query; never hammer.
- The site sits behind Cloudflare: requests **without a browser-like
  User-Agent get a 403 challenge**. The script sends one and detects challenge
  pages; if you still hit it, fall back to fetching the same API URL with the
  `webfetch` tool instead of retrying from the shell.
- Error envelope: `{success:false, error, code/status, message, request_id}` —
  surface `error`/`message` verbatim when reporting failures.

## Exclusions (do not use)

Auth/user-content/mutation/Wikimaster endpoints are out of scope and refused by
the script: `builders/*`, `comments/*`, `POST /spells/{id}/unlock`,
`events/sync-mob-events`, spell `card.webp` images, bulk image resolver, and
`GET /api/v1/bulk/{item_type}` (Wikimaster-only; also bulk harvesting).
