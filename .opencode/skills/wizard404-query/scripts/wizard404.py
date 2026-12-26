#!/usr/bin/env python3
"""Targeted reference lookups against the Wizard404 API (https://wizard404.com).

robots.txt: Content-Signal: search=yes,ai-train=no,use=reference
Use for individual reference lookups only -- no bulk harvesting, no archiving a
corpus, no use as AI training data. Respect the API rate limits; this script
paces requests and backs off on 429.

Stdlib only. Sends a browser-like User-Agent (bare requests get a Cloudflare
403 challenge). GET only; auth/mutation/bulk endpoints are refused.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://wizard404.com"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

TYPES = ("items", "spells", "mobs", "zones", "npcs", "quests", "talents", "events", "recipes")
PREVIEW_TYPES = ("items", "mobs", "zones", "npcs")
# Singular key used inside each search envelope's `data` object.
ENVELOPE_KEY = {
    "items": "items", "spells": "items", "mobs": "items", "talents": "items",
    "zones": "zones", "npcs": "npcs", "quests": "quests", "events": "events",
}
DETAIL_KEY = {  # key wrapping the object in a detail response's `data`
    "spells": "spell", "quests": "quest", "zones": "zone", "npcs": "npc",
    "mobs": None, "items": None, "talents": None, "events": None,
}
REFUSED_FRAGMENTS = ("builders/", "comments/", "unlock", "sync-mob-events",
                     "card.webp", "/bulk/", "image")


def die(msg, code=2):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def is_cf_challenge(status, body, headers):
    text = body[:4000].lower() if isinstance(body, str) else ""
    return headers.get("cf-mitigated") == "challenge" or (
        status == 403 and ("just a moment" in text or "cloudflare" in text or "<html" in text))


def fetch(path, params=None, retries=2):
    """GET JSON. Returns parsed body. Retries 429 twice honouring Retry-After."""
    url = BASE + path
    if params:
        clean = {k: v for k, v in params.items() if v is not None}
        url += "?" + urllib.parse.urlencode(clean)
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read().decode("utf-8", "replace")
                if is_cf_challenge(resp.status, body, resp.headers):
                    die("Cloudflare challenge from wizard404.com. Fall back to the "
                        "webfetch tool on this URL instead of retrying:\n  " + url, code=3)
                return json.loads(body)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if is_cf_challenge(e.code, body, e.headers):
                die("Cloudflare challenge from wizard404.com. Fall back to the "
                    "webfetch tool on this URL instead of retrying:\n  " + url, code=3)
            if e.code == 429 and attempt < retries:
                wait = e.headers.get("Retry-After")
                try:
                    wait = float(wait) if wait else 2.0 * (attempt + 1)
                except ValueError:
                    wait = 2.0 * (attempt + 1)
                wait = max(0.5, min(wait, 15.0))
                print(f"429 rate-limited; waiting {wait:.1f}s (attempt {attempt + 1}/{retries})",
                      file=sys.stderr)
                time.sleep(wait)
                continue
            detail = body
            try:
                parsed = json.loads(body)
                detail = parsed.get("error") or parsed.get("message") or body
            except Exception:
                pass
            die(f"GET {path} -> HTTP {e.code}: {str(detail)[:500]}", code=1)
        except urllib.error.URLError as e:
            die(f"GET {path} failed: {e.reason}", code=1)
    die(f"GET {path} -> HTTP 429 after {retries} retries", code=1)


def trunc(value, limit=220):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit - 3] + "..."


def template_id_of(obj):
    """Detail endpoints take template_id -- NOT item_id/item_version_id."""
    if not isinstance(obj, dict):
        return None
    pd = obj.get("parsed_data") or {}
    return (pd.get("template_id") or obj.get("promoted_template_id")
            or obj.get("templateId") or obj.get("template_id"))


def pips_summary(parsed):
    costs = parsed.get("pip_cost")
    if isinstance(costs, list) and costs:
        first = costs[0]
        total = sum(v for k, v in first.items() if k.endswith("_pips") or k == "pips")
        return {"pips": first.get("pips"), "total_pips_all_schools": total,
                "x_pip": first.get("x_pip")}
    return costs


def summarize(obj, kind):
    """One-line-ish summary of a search/detail object, keyed to useful fields."""
    pd = obj.get("parsed_data") if isinstance(obj.get("parsed_data"), dict) else obj
    out = {
        "type": kind,
        "template_id": template_id_of(obj),
        "item_id": obj.get("item_id"),
        "display_name": pd.get("display_name") or pd.get("name") or obj.get("display_name"),
        "object_name": pd.get("object_name") or obj.get("object_name"),
    }
    common = ("school", "required_school_name", "level", "quest_level",
              "health", "max_health", "accuracy", "is_treasure_card",
              "level_restriction", "world_display_name", "associated_worlds",
              "mob_type" if kind == "mobs" else "type_name")
    for key in common:
        if pd.get(key) is not None:
            out[key] = pd[key]
    if kind == "spells":
        if "pip_cost" in pd:
            out["pip_cost"] = pips_summary(pd)
        if pd.get("description"):
            out["description"] = trunc(pd["description"], 300)
        acq = pd.get("acquisition") or {}
        sold_by = acq.get("sold_by") if isinstance(acq, dict) else None
        if sold_by:
            out["sold_by"] = [{"npc": s.get("npc_display_name"), "cost": s.get("cost"),
                               "currency": s.get("currency_type")} for s in sold_by[:5]
                              if isinstance(s, dict)]
    if kind == "quests":
        goals = pd.get("goals")
        if isinstance(goals, list):
            out["goals_count"] = len(goals)
            out["goals"] = [trunc(g.get("goal_type") or g.get("type") or g, 80)
                            for g in goals[:8]]
    if kind == "zones":
        for key in ("access_pass", "world_internal_name"):
            if pd.get(key) is not None:
                out[key] = pd[key]
    return {k: v for k, v in out.items() if v is not None}


def list_from(data, kind):
    if not isinstance(data, dict):
        return []
    key = ENVELOPE_KEY.get(kind)
    if key and isinstance(data.get(key), list):
        return data[key]
    for value in data.values():  # generic fallback: first list in the envelope
        if isinstance(value, list):
            return value
    return []


def emit(payload, full=False):
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def cmd_search(args):
    if args.type == "recipes":
        die("recipes have no search endpoint; use `preview recipes <template_id>` "
            "(you need a recipe template_id from elsewhere first)")
    body = fetch(f"/api/v1/{args.type}/search", {"q": args.query})
    items = list_from(body.get("data") or {}, args.type)[: args.limit]
    if args.full:
        emit(body)
    else:
        emit({"results": [summarize(i, args.type) for i in items],
              "note": "detail endpoints take template_id (parsed_data.template_id), "
                      "not item_id/item_version_id; duplicates exist -- check object_name/level"})
    return 0


def cmd_list(args):
    if args.type == "recipes":
        die("recipes have no list endpoint; use `preview recipes <template_id>`")
    body = fetch(f"/api/v1/{args.type}", {"page": args.page, "per_page": args.per_page})
    data = body.get("data") or {}
    if args.full:
        emit(body)
    else:
        emit({"results": [summarize(i, args.type) for i in list_from(data, args.type)],
              "pagination": data.get("pagination"),
              "note": "slim list items carry templateId; do not page-harvest (reference use only)"})
    return 0


def cmd_get(args):
    body = fetch(f"/api/v1/{args.type}/{args.template_id}")
    if args.full:
        emit(body)
        return 0
    data = body.get("data") or {}
    key = DETAIL_KEY.get(args.type)
    obj = data.get(key) if key and isinstance(data.get(key), dict) else data
    out = summarize(obj, args.type)
    mobile = obj.get("parsed_data") if isinstance(obj, dict) else None
    if isinstance(mobile, dict):
        interesting = {k: mobile[k] for k in
                       ("effects", "accuracy", "training_cost", "base_cost",
                        "arena_point_cost", "credits_cost") if mobile.get(k) is not None}
        if interesting:
            out["parsed_data_extra"] = interesting
    if isinstance(obj, dict) and isinstance(obj.get("drops"), dict):
        drops = obj["drops"]
        out["drops_keys"] = list(drops.keys())
        out["loot_entries_count"] = len(drops.get("loot_entries") or [])
    emit(out)
    return 0


def cmd_preview(args):
    if args.type not in PREVIEW_TYPES and args.type != "recipes":
        die(f"no preview endpoint for {args.type}; supported: {', '.join(PREVIEW_TYPES)}, recipes")
    body = fetch(f"/api/v1/{args.type}/{args.template_id}/preview")
    emit(body)  # preview payloads are already compact tooltip data
    return 0


def cmd_mob_sub(args, sub):
    body = fetch(f"/api/v1/mobs/{args.template_id}/{sub}")
    if args.full or sub == "drops":
        emit(body)
        return 0
    data = body.get("data") or {}
    if sub == "deck":
        cards = data.get("cards") or []
        emit({"cards": [{"display_name": c.get("display_name"), "count": c.get("count"),
                          "school": c.get("school"), "pips": c.get("pips"),
                          "type_name": c.get("type_name"), "template_id": c.get("template_id"),
                          "description": trunc(c.get("description") or "", 160)}
                         for c in cards if isinstance(c, dict)]})
    elif sub == "cheats/markdown":
        md = data if isinstance(data, str) else body
        print(md if isinstance(md, str) else data.get("markdown", ""))
    elif sub == "cheats":
        emit({"markdown": trunc((data.get("markdown") or "") if isinstance(data, dict) else "", 3000),
              "html_available": bool(data.get("html")) if isinstance(data, dict) else None})
    else:
        emit(body)
    return 0


def cmd_combat_stats(args):
    ids = ",".join(str(i) for i in args.ids)
    body = fetch("/api/v1/mobs/combat-stats", {"ids": ids})
    emit(body)
    return 0


def cmd_zone_lookup(args):
    body = fetch("/api/v1/zones/lookup", {"object_name": args.object_name})
    emit(body if args.full else {"zone": body.get("data") or body})
    return 0


def cmd_raw(args):
    path = args.path
    if not path.startswith("/api/v1/"):
        die("raw path must start with /api/v1/", code=2)
    if any(frag in path for frag in REFUSED_FRAGMENTS):
        die("refused: auth/mutation/bulk/Wikimaster endpoint (builders, comments, "
            "unlock, sync-mob-events, card.webp, bulk, images are out of scope)", code=2)
    params = {}
    for pair in args.params or []:
        if "=" not in pair:
            die(f"--param must be k=v, got {pair!r}", code=2)
        k, v = pair.split("=", 1)
        params[k] = v
    emit(fetch(path, params or None))
    return 0


def build_parser():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="command", required=True)

    def add(name, **kw):
        s = sub.add_parser(name, help=kw.pop("help", ""))
        s.add_argument("type", nargs="?", choices=TYPES, help="object type")
        return s

    s = add("search", help="search a type by name (?q= required)")
    s.add_argument("query")
    s.add_argument("--limit", type=int, default=5)
    s.add_argument("--full", action="store_true", help="print raw JSON instead of summaries")
    s.set_defaults(fn=cmd_search)

    s = add("list", help="one page of a type's slim list (do not harvest)")
    s.add_argument("--page", type=int, default=1)
    s.add_argument("--per-page", type=int, default=5)
    s.add_argument("--full", action="store_true")
    s.set_defaults(fn=cmd_list)

    s = add("get", help="detail by template_id")
    s.add_argument("template_id")
    s.add_argument("--full", action="store_true")
    s.set_defaults(fn=cmd_get)

    s = add("preview", help="compact tooltip payload (items/mobs/zones/npcs/recipes)")
    s.add_argument("template_id")
    s.add_argument("--full", action="store_true", help="accepted for symmetry; preview is compact")
    s.set_defaults(fn=cmd_preview)

    for name, subpath, fn in (("mob-drops", "drops", lambda a: cmd_mob_sub(a, "drops")),
                              ("mob-deck", "deck", lambda a: cmd_mob_sub(a, "deck")),
                              ("mob-cheats", "cheats", lambda a: cmd_mob_sub(a, "cheats"))):
        s = sub.add_parser(name, help=f"GET /api/v1/mobs/<template_id>/{subpath}")
        s.add_argument("template_id")
        s.add_argument("--markdown", action="store_true",
                       help="mob-cheats only: text/markdown payload")
        s.add_argument("--full", action="store_true")
        if name == "mob-cheats":
            s.set_defaults(fn=lambda a: cmd_mob_sub(a, "cheats/markdown" if a.markdown else "cheats"))
        else:
            s.set_defaults(fn=fn)

    s = sub.add_parser("combat-stats", help="bulk mob combat stats: ids comma/space separated")
    s.add_argument("ids", nargs="+", help="template_ids, e.g. 35311,1340311 or 35311 1340311")
    s.add_argument("--full", action="store_true", help="accepted; output is already compact")
    s.set_defaults(fn=lambda a: (setattr(a, "ids", [i for part in a.ids for i in part.split(",") if i]),
                                 cmd_combat_stats(a))[1])

    s = sub.add_parser("zone-lookup", help="find a zone by exact internal object_name path")
    s.add_argument("object_name")
    s.add_argument("--full", action="store_true")
    s.set_defaults(fn=cmd_zone_lookup)

    s = sub.add_parser("raw", help="GET an allowlisted /api/v1 path (auth/mutation/bulk refused)")
    s.add_argument("path")
    s.add_argument("--param", action="append", help="k=v query param (repeatable)")
    s.set_defaults(fn=cmd_raw)
    return p


if __name__ == "__main__":
    parser = build_parser()
    args = parser.parse_args()
    sys.exit(args.fn(args) or 0)
