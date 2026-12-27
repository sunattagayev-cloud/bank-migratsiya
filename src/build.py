"""posts.json -> tahlil -> data/*.json va dashboard uchun site/data/data.js"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import extractor as P

ROOT = Path(__file__).resolve().parent.parent
TASHKENT = timezone(timedelta(hours=5))


def load(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def dump(path, obj, **kw):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, **kw), encoding="utf-8")


def fix_path(p):
    """Windows'dagi 'media\\\\kanal\\\\391.jpg' ko'rinishini veb uchun moslaydi."""
    return p.replace("\\", "/") if p else None


def build(posts, log=print):
    over = load(ROOT / "overrides.json", {})
    r = P.run(posts, over)
    texts = {p["id"]: P.clean(p["text"]) for p in posts if p.get("text")}
    by_id = {p["id"]: p for p in posts}
    persons, moves = [], []
    for p in r["persons"]:
        ev = []
        photo = None
        for e in p["events"]:
            x = {"k": e["kind"], "d": e["date"], "o": e["org"], "r": e["role"], "l": e["level"], "i": e["post"]}
            for a, b in (("acting", "a"), ("approval", "m"), ("side", "s"), ("stay", "t"), ("age", "y"), ("move", "v")):
                if e.get(a):
                    x[b] = e[a]
            if f := e.get("frm"):
                x["f"] = [f["org"], f["role"]]
            ev.append(x)
            img = fix_path(by_id[e["post"]].get("image_path"))
            if img and (ROOT / "site" / img).exists():
                photo = img                                     # eng so'nggi rasm
        name = P.canonical(p["names"], p["events"])
        persons.append({"id": p["i"], "n": name, "l": over.get("latin", {}).get(name) or P.latin_original(p["events"], texts), "alt": [n for n in p["names"] if n != name], "by": p["birth"], "bd": p["bday"],
                        "ph": photo, "cur": p["cur"], "ev": ev})
        moves += [{"p": p["i"], **m} for m in p["moves"]]
    moves.sort(key=lambda m: m["date"], reverse=True)
    used = {e["o"] for p in persons for e in p["ev"]} | {e["f"][0] for p in persons for e in p["ev"] if "f" in e}
    channel = posts[0]["channel"]
    data = {
        "updated": datetime.now(TASHKENT).strftime("%Y-%m-%d %H:%M"),
        "channel": channel,
        "first": min(p["date"] for p in posts if p.get("text"))[:10], "last": max(p["date"] for p in posts)[:10],
        "count": sum(1 for p in posts if p.get("text")),
        "levels": {k: v[1] for k, v in P.LEVELS.items()},
        "orgs": {k: {"n": v["name"], "s": v.get("short", v["name"]), "t": v["type"]} for k, v in r["orgs"].items() if k in used},
        "persons": persons, "moves": moves, "review": len(r["review"]),
        "posts": texts,
    }
    d = ROOT / "data"
    dump(d / "events.json", r["events"], indent=1)
    dump(d / "persons.json", persons, indent=1)
    dump(d / "moves.json", [{**m, "name": persons[m["p"]]["n"]} for m in moves], indent=1)
    dump(d / "review.json", r["review"], indent=1)
    js = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    (ROOT / "site/data").mkdir(parents=True, exist_ok=True)
    (ROOT / "site/data/data.js").write_text("window.DATA=" + js + ";\n", encoding="utf-8")
    log(f"Tahlil: {data['count']} post -> {len(r['events'])} hodisa, {len(persons)} shaxs, {len(moves)} o'tish, tekshirish kerak: {len(r['review'])}")
    return data
