"""Post matnini tuzilgan ma'lumotga aylantiradi.

posts.json  ->  events (hodisalar) -> persons (shaxslar) -> moves (tashkilotlararo o'tishlar)

Matn deyarli har doim quyidagi shablonlardan biri bo'yicha yoziladi:
  1) Ism  TASHKILOT  lavozim + "тайинланди / сайланди / киритилди / тасдиқланди"
  2) TASHKILOT  lavozim  Ism + "лавозимидан озод қилинди / тарк этди / ваколати тугатилди"
  3) TASHKILOT  lavozim  Ism + "бугун NN ёшга тўлди"      (tug'ilgan kun: lavozimni tasdiqlaydi)
  4) (2) + "ва / ҳамда" + (1)                              (bitta postda to'g'ridan-to'g'ri o'tish)
"""
import json
import re
from collections import defaultdict
from datetime import date, datetime
from difflib import SequenceMatcher
from pathlib import Path

SRC = Path(__file__).resolve().parent
CAP = r"[А-ЯЁЎҚҒҲ][а-яёўқғҳ']+(?:-[А-ЯЁЎҚҒҲ][а-яёўқғҳ']+)?"
PATR = rf"(?:{CAP}(?:вич|вна)|{CAP} (?:ўғли|қизи))"
ORG = r"⟦(\w+)⟧"

APPOINT = r"(?:тайинлан(?:ди|моқда)|сайланди|киритилди|тасдиқланди|иш бошлади|вақтинча бажаради)"
LEAVE = r"(?:озод (?:қилинди|этилди)|тарк эт(?:ди|ади)|лавозимидан кетди|(?:ваколат\w*|аъзолиги)[^.]*тугатилди)"
LEGAL = r"(?:\s*(?:акциядорлик тижорат банки|акционерлик инновацион тижорат банки|(?:АЖ|АТБ|ХАТБ|АИТБ|ХАБ|ЁАЖ|МЧЖ|МКТ|АК)(?:\s+ХК)?(?:нинг|да)?(?!\w)))?"

LEVELS = {  # kod: (daraja, dashboarddagi nomi)
    "chair": (1, "Boshqaruv raisi / rahbar"),
    "first": (2, "Birinchi oʻrinbosar"),
    "deputy": (3, "Rais (direktor) oʻrinbosari"),
    "exec": (4, "Boshqaruv aʼzosi, bosh buxgalter, CxO"),
    "head": (5, "Departament / boʻlim rahbari"),
    "adviser": (6, "Maslahatchi"),
    "board": (7, "Kuzatuv kengashi"),
    "other": (8, "Boshqa lavozim"),
}


# ---------------------------------------------------------------- tozalash
def clean(text):
    """Emoji, footer va hashtaglarni olib tashlaydi, qo'shtirnoqlarni bir xillashtiradi."""
    t = re.split(r"\n\s*(?:Каналга уланиш|@bankmoliya_tayinlov|#табрик|Хабар таҳрирланди|Фото:)", text)[0]
    t = re.sub(r"[’‘ʻʼ`´]", "'", t)
    t = re.sub(r"[“”«»„]", '"', t)
    t = re.sub(r"(\"[^\"'\n]+)'(?=\s*(?:АЖ|АТБ))", r'\1"', t)        # "APEX BANK' АЖ
    t = re.sub(r"^[^\w\"(]+", "", t)
    t = re.sub(r"[\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F]+", "", t)
    mix = str.maketrans("aocepxyAOCEPXHKMTB", "аосерхуАОСЕРХНКМТВ")
    t = re.sub(r"\w+", lambda m: m[0].translate(mix) if re.search("[а-яўқғҳ]", m[0]) and re.search("[a-z]", m[0]) else m[0], t)
    return re.sub(r"[ \t\u00a0]+", " ", t).strip()


class Orgs:
    def __init__(self, path=SRC / "orgs.json"):
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self.d = {k: v for k, v in raw.items() if not k.startswith("_")}
        self.new = {}
        al = [(a, k) for k, v in self.d.items() for a in v["aliases"]]
        al.sort(key=lambda x: -len(x[0]))
        self.rx = [(re.compile(rf'(?<![\w])(?:АТ\s+)?"?{re.escape(a)}(?!\w*лар)(?:нинг|и(?=\s))?"?{LEGAL}(?:\s*\((?:HUMO|mybank|ATMOS|ATTO|АҚШ|Қирғизистон|\d+%)[^)]*\))?', re.I), k, a) for a, k in al]

    def mark(self, t):
        for rx, k, a in self.rx:
            t = rx.sub(f"⟦{k}⟧" + (" вазир" if a.endswith("вазири") else "") + " ", t)

        def unknown(m):   # lug'atda yo'q, lekin yuridik shakli bor nom: avtomatik qo'shiladi
            name = m[1].strip()
            k = "x_" + re.sub(r"\W+", "_", name.lower()).strip("_")
            typ = ("bank" if re.search(r"bank|банк", name, re.I) else
                   "ins" if re.search(r"суғурта|sug'urta|insurance", name, re.I) else "oth")
            self.new[k] = {"name": name, "type": typ, "aliases": [name]}
            return f"⟦{k}⟧ "
        t = re.sub(r'(?:АТ\s+)?"([^"]{2,80})"\s*(?:АЖ|АТБ|ХАТБ|АИТБ|ХАБ|ЁАЖ|МЧЖ|МКТ|АК)(?:\s+ХК)?(?!\w)', unknown, t)
        return re.sub(r"\s+", " ", t).strip()

    def all(self):
        return {**self.d, **self.new}


# ---------------------------------------------------------------- ismlar
NOT_NAME = set("""Марказий Кузатув Бош Молия Бошқарув Бошқарувчи Банк Рақамли Халқаро Ахборот Ички Юридик Стратегия Стратегик
Комплаенс Корпоратив Тошкент Ўзбекистон Республикаси Президенти Бугун Ходимлар Лойиҳа Трансформация Операцион Маркетинг
Исломий Касаба Қўмитаси Давлат Қишлоқ Иқтисодиёт Соғлиқни Молиявий Методология Коммуникациялар Бухгалтерия Тармоқлар""".split())


def find_names(s):
    """[(boshi, oxiri, 'Ism Otasining_ismi Familiya')]. Familiya oldinda kelsa, tartibni to'g'rilaydi."""
    out, taken = [], []
    for m in re.finditer(rf"({CAP}) ({PATR})(?: ({CAP}))?", s):
        given, patr, sur = m[1], m[2], m[3]
        a, b = m.span()
        if sur is None or sur in NOT_NAME:
            p = re.search(rf"({CAP}) $", s[:a])
            if not p or p[1] in NOT_NAME:
                continue
            sur, a, b = p[1], p.start(1), m.end(2)
        sur = re.sub(r"нинг$", "", sur)
        out.append((a, b, f"{given} {patr} {sur}"))
        taken.append((a, b))
    if out:
        return out
    for m in re.finditer(rf"{CAP}(?: домла)?(?: {CAP}){{1,2}}", s):   # otasining ismi yozilmagan holat
        w = m[0].split()
        if not any(x in NOT_NAME for x in w):
            return [(m.start(), m.end(), m[0].replace(" домла", ""))]
    return []


FOLD = str.maketrans("ўқғҳёэый", "укгхееии", "ьъ'-")


def fold(w):
    """Yozuv farqlarini yo'qotadi: Жўраев = Джураев, Ашрафхонов = Ашрафханов, Маҳкамов = Махкамов."""
    w = w.lower().replace("дж", "ж").translate(FOLD).replace("о", "а").replace("ия", "и")
    return re.sub(r"(.)\1", r"\1", w)


def split_name(n):
    p = re.sub(r"^(\w{3,}?)(?:жон|хон)\b", r"\1", n).split()          # Мақсаджон = Мақсад
    if len(p) == 4 and p[2] in ("ўғли", "қизи"):
        return fold(p[0]), fold(p[1]), fold(p[3])
    if len(p) == 3:
        return fold(p[0]), (fold(p[1]) if re.search("(вич|вна)$", p[1]) else ""), fold(p[2])
    return fold(p[0]), "", fold(p[-1])


def sim(a, b):
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def same_person(a, b, linked=False):
    (g1, p1, s1), (g2, p2, s2) = split_name(a), split_name(b)
    lo = .75 if linked else .84
    given = sim(g1, g2) >= lo or (min(len(g1), len(g2)) >= 4 and (g1.startswith(g2) or g2.startswith(g1)))
    if not given or sim(s1, s2) < lo:
        return False
    return not p1 or not p2 or sim(p1, p2) >= lo


# ---------------------------------------------------------------- lavozim
TYPOS = [(r"\bТаввакалчилик", "Таваккалчилик"), (r"\bтаввакалчилик", "таваккалчилик"), (r"\bбошкариш", "бошқариш"), (r"\bбуйича\b", "бўйича"),
         (r"\bтармоги\b", "тармоғи"), (r"\bраҳбати\b", "раҳбари"), (r"\bКузатув кенгаш аъзоси", "Кузатув кенгаши аъзоси")]   # e'londagi imlo xatolari


def role_text(seg):
    """Tashkilotdan keyingi bo'lakdan lavozim nomini ajratadi. (lavozim, vaqtincha)"""
    seg = re.sub(rf"{ORG}\s*|\"", "", seg)
    seg = re.sub(r"^\s*'?нинг\s|(?<=аъзоси) этиб(?=,)", "", seg)
    acting = bool(re.search(r"в\.в\.б\.|в\.б\.|вазифасини (?:вақтинча )?бажарувчи|вақтинча бажаради", seg))
    seg = re.sub(r"\((?!COO|CFO|СFO|CAO|САО|Chief)[^)]*\)", "", seg)
    seg = re.sub(r"\((?:САО|CAO|СFO|CFO|COO|Chief)[^)]*\)", lambda m: m[0].translate(str.maketrans("САО", "CAO")), seg)
    if re.search(r"[Кк]узатув кенгаши(?:даги ваколат| таркибига| аъзолиги)", seg):
        return "Кузатув кенгаши аъзоси", acting
    if re.search(r"(?:банк )?бошқаруви? (?:таркибига|аъзолари таркибига)", seg):
        return "Бошқарув аъзоси", acting
    seg = re.split(r"\s*(?:лавозим(?:ига|идан|ини|ида)|вазифасини|этиб|сифатида|аъзолигига|таркибига|ваколат(?:и|лари)?\b|"
                   r"бўлиб|\d{4} йил|муддатидан|ишлаб кел|" + APPOINT + ")", seg)[0]
    seg = re.sub(r"в\.в\.б\.|в\.б\.|^\s*[Бб]анк(?= бошқаруви)|^\s*мазкур банк", "", seg)
    seg = re.sub(r"^(?:\s*(?:ҳамда|ва|у|бугун|йилдан|\d{4} йилдан|АТ|да)(?=\s|$))+", "", seg, flags=re.I)
    seg = re.sub(r"\s+", " ", seg).strip(' ,.–—-"')
    seg = seg[:1].upper() + seg[1:]
    for a, b in ((r"^Бошқаруви ", "Бошқарув "), (r"^Раиси ", "Раис "), (r"^Раисининг ", "Раиснинг "), (r"^Директорининг ", "Директорнинг "), (r"^Раиси$", "Раис"),
                 (r"^Бош (бухгалтер|директор)и\b", r"Бош \1"), (r"^(Ижрочи директор|Бошқарувчи директор|Директор)и$", r"\1")):
        seg = re.sub(a, b, seg)
    for a, b in TYPOS:
        seg = re.sub(a, b, seg)
    return seg, acting


def level(role):
    r = role.lower()
    if not r:
        return "other"
    if re.search(r"вакили$", r):
        return "other"
    if re.search(r"маслаҳатчи", r):
        return "adviser"
    if re.search(r"кузатув кенгаш|молиялаштириш кенгаши", r):
        return "board"
    if re.search(r"бошқармаси бошлиғи", r):
        return "head"
    if re.search(r"биринчи ўринбосар", r):
        return "first"
    if re.search(r"(?:раис\w*|директори?нинг|вазир)\b.*ўринбосари", r):
        return "deputy"
    if re.search(r"^(?:бошқаруви? )?раиси?$|^(?:бош |ижрочи )?директори?$", r):
        return "chair"
    if re.search(r"бошқарув\w* аъзоси|бош бухгалтер|бош (?:молия |ижрочи )?директор|\(c\w+|chief|бошқарувчи директор|молиявий директор", r):
        return "exec"
    if re.search(r"департамент|бошқарма|блок|хизмат|комплекс|бўлим|дирекция|офис|раҳбари|директори|бошлиғи|мудири", r):
        return "head"
    return "other"


# ---------------------------------------------------------------- post -> hodisalar
def parse_post(post, orgs):
    """Bitta postdan hodisalar ro'yxati va ogohlantirishlar qaytaradi."""
    if not post.get("text"):
        return [], []
    t = orgs.mark(clean(post["text"]))
    t = t.replace("в.в.б.", "в·в·б·").replace("в.б.", "в·б·")
    sents = [x.replace("·", ".") for x in re.split(r"(?<=[.!])\s+(?=[А-ЯЁЎҚҒҲA-Z⟦\"])|\n+", t) if x.strip()]
    approval = "МБ билан" in t or "МБ томонидан" in t or "Марказий банк билан келишил" in t or "⟦cb⟧ билан келишил" in t
    base = {"post": post["id"], "date": post["date"][:10]}
    ev, warn = [], []

    def add(kind, name, org, seg, **kw):
        role, acting = role_text(seg)
        e = {**base, "kind": kind, "name": name, "org": org, "role": role, "level": level(role)}
        if acting:
            e["acting"] = True
        e.update({k: v for k, v in kw.items() if v})
        ev.append(e)
        return e

    main_name = main_org = None
    for s in sents:
        if re.match(r"(?:Тайинлов (?:МБ|⟦cb⟧)|Амалдаги тартиб|Маълумот учун|Таркибий ўзгартириш)", s):
            continue
        names = find_names(s)
        if not names:
            # "У фаолиятини X да давом эттиради" / "... лавозими сақланиб қолади"
            if main_name and "давом эттиради" in s and (o := re.findall(ORG, s) or [main_org]):
                seg = s.split(" сифатида")[0] if " сифатида" in s else ""
                seg = re.split(ORG, seg)[-1] if re.search(ORG, seg) else re.sub(r"^(?:UPD:\s*)?\S+\s+(?:жамият\s+)?", "", seg)
                add("in", main_name, o[-1], seg, stay=o[-1] == main_org)
            elif main_name and "сақланиб қолади" in s and (o := re.findall(ORG, s)):
                ev[-1].update(concurrent=True, frm={"org": o[-1], "role": role_text(re.split(ORG, s)[-1].split(" лавозими")[0])[0]})
            continue

        if m := re.search(r"(\d+) ёшга тўлди", s):
            a, _, name = names[-1]
            o = re.findall(ORG, s[:a])
            if o:
                add("bday", name, o[-1], re.split(ORG, s[:a])[-1], age=int(m[1]))
                main_name, main_org = name, o[-1]
            continue

        lv, ap = re.search(LEAVE, s), re.search(APPOINT, s)
        if not lv and not ap:
            continue
        first, last = names[0], names[-1]
        name = main_name = first[2]
        before = s[:first[0]]

        if lv:                                                  # ketish (va ehtimol shu postda yangi lavozim)
            for nm in names if last[0] < lv.start() else names[:1]:
                after = s[nm[1]:lv.end()]
                src = after if re.search(ORG, after) else before
                o = re.findall(ORG, src)
                if not o:
                    warn.append("tashkilot topilmadi")
                    continue
                add("out", nm[2], o[-1], re.split(ORG, src)[-1])
                main_org = o[-1]
            rest = s[lv.end():]
            if re.search(APPOINT, rest) and main_org:
                o = re.findall(ORG, rest)
                add("in", name, o[-1] if o else main_org, re.split(ORG, rest)[-1] if o else rest, approval=approval, stay=not o)
            continue

        after = s[first[1]:ap.end()]                            # tayinlov
        oa, ob = re.findall(ORG, after), re.findall(ORG, before)
        rb = re.split(ORG, before)[-1] if ob else ""
        inner = re.search(r"мазкур банк|банк бошқаруви|банк Касаба", after)
        if oa or (ob and inner):
            e = add("in", name, oa[-1] if oa else ob[-1], re.split(ORG, after)[-1] if oa else after, approval=approval)
            if ob:
                e["frm"] = {"org": ob[-1], "role": role_text(rb)[0]}
        elif ob:
            add("in", name, ob[-1], rb + (" вақтинча бажаради" if "вақтинча бажаради" in after else ""), approval=approval)
        else:
            warn.append("tashkilot topilmadi")
            continue
        main_org = ev[-1]["org"]

    if not ev and not warn:
        warn.append("hodisa turi aniqlanmadi")
    for e in ev:
        if not e["role"] and not e.get("stay") and e["kind"] != "out":
            warn.append("lavozim aniqlanmadi")
    return ev, warn


# ---------------------------------------------------------------- shaxslarni birlashtirish
def link_persons(events, posts, overrides):
    """Bir shaxsning turli yozilgan ismlarini bitta id ga yig'adi."""
    alias = overrides.get("aliases", {})
    reply = {p["id"]: p.get("reply_to") for p in posts}
    by_post = defaultdict(set)
    persons = []                                                # {'id', 'names': Counter-like, 'events': []}
    for e in sorted(events, key=lambda e: (e["date"], e["post"])):
        e["name"] = alias.get(e["name"], e["name"])
        linked = by_post.get(reply.get(e["post"]), set())
        cand = [p for p in persons if all(same_person(n, e["name"], p["i"] in linked) for n in p["names"])]
        if len(cand) > 1:                                       # otasining ismi yo'q bo'lsa, tashkiloti mos kelganini olamiz
            cand = [p for p in cand if any(x["org"] == e["org"] for x in p["events"])] or cand
        if cand:
            p = cand[0]
        else:
            p = {"i": len(persons), "names": [], "events": []}
            persons.append(p)
        if e["name"] not in p["names"]:
            p["names"].append(e["name"])
        p["events"].append(e)
        by_post[e["post"]].add(p["i"])
    return persons


LOOSE = str.maketrans("ҳқғў", "хкгу")


def canonical(names, events):
    """Kanal bir ismni turlicha yozgan bo'lsa, to'g'ri variantni qismma-qism tanlaydi.

    Ko'p uchragani, teng bo'lsa oxirgisi olinadi. Farq faqat х/ҳ, к/қ, г/ғ, у/ў, дж/ж da bo'lsa, o'zbekcha harflisi:
    Зохиджон / Зоҳиджон -> Зоҳиджон,  Джураев / Жўраев -> Жўраев.
    """
    parts = {n: (n.split()[0], " ".join(n.split()[1:-1]), n.split()[-1]) for n in names}
    out = []
    for i in range(3):
        groups = {}
        for k, e in enumerate(events):                          # hodisalar sana bo'yicha tartiblangan
            w = parts[e["name"]][i]
            if w:
                g = groups.setdefault(w.lower().replace("дж", "ж").translate(LOOSE), {"n": 0, "last": 0, "w": []})
                g["n"] += 1
                g["last"] = k
                g["w"].append(w)
        if groups:
            g = max(groups.values(), key=lambda g: (g["n"], g["last"]))
            out.append(max(g["w"], key=lambda w: (len(re.findall("[ҳқғў]", w.lower())), "дж" not in w.lower())))
    return " ".join(out)


def latin_original(events, texts):
    """Xorijiy shaxslar uchun kanal qavsda bergan asl yozuv: Рафал Ющак (Rafal Juszczak)."""
    for e in reversed(events):
        m = re.search(re.escape(e["name"].split()[-1]) + r"\s*\(([A-ZÀ-Ž][\w'.-]*(?: [A-ZÀ-Ž][\w'.-]*)+)\)", texts.get(e["post"], ""))
        if m and not re.search("[а-яё]", m[1], re.I):
            return m[1]
    return None


# ---------------------------------------------------------------- o'tishlar
def career(p):
    """Shaxs hodisalaridan tashkilotlararo o'tishlar va so'nggi holatni hisoblaydi."""
    moves, cur, left = [], None, None       # cur: {'org','role','level','date'}
    n_in = {}
    for e in sorted(p["events"], key=lambda e: (e["date"], e["post"], e["kind"] != "out")):
        here = {k: e[k] for k in ("org", "role", "level", "date", "post")} | ({"acting": True} if e.get("acting") else {})
        if f := e.get("frm"):
            if not cur or cur["org"] != f["org"]:
                cur = {"org": f["org"], "role": f["role"], "level": level(f["role"]), "date": e["date"], "post": e["post"]}
                left = None
        if e["kind"] == "out":
            if not cur or cur["org"] == e["org"]:
                keep = here if here["role"] else {**here, "role": (cur or {}).get("role", ""), "level": (cur or {}).get("level", "other")}
                cur, left = keep, e["date"]
            elif cur["org"] != e["org"]:
                e["side"] = True                                # boshqa joyda ishlayotganda qo'shimcha vakolati tugagan
            continue
        if cur and cur["org"] != e["org"]:
            side = e.get("concurrent") or (e["level"] == "board" and left is None)
            if side:
                e["side"] = True                                # masalan, boshqa bank kengashiga mustaqil a'zo
                continue
            days = (date.fromisoformat(e["date"]) - date.fromisoformat(left)).days if left else None
            moves.append({"from": cur["org"], "to": e["org"], "fromRole": cur["role"], "toRole": e["role"],
                          "fromLevel": cur["level"], "toLevel": e["level"], "date": e["date"], "left": left, "gap": days,
                          "direct": cur["post"] == e["post"], "posts": sorted({cur["post"], e["post"]}),
                          "seen": e["kind"] == "bday"})
            e["move"] = True
        if e.get("stay") and not here["role"] and cur:
            here.update(role="", level="other")
        cur, left = here, None
    p["moves"], p["cur"] = moves, {**cur, "left": left} if cur else None
    return p


# ---------------------------------------------------------------- umumiy
def run(posts, overrides=None):
    overrides = overrides or {}
    orgs, events, review = Orgs(), [], []
    skip = set(overrides.get("skip_posts", []))
    for post in sorted(posts, key=lambda p: p["id"]):
        if post["id"] in skip:
            continue
        if manual := overrides.get("posts", {}).get(str(post["id"])):
            for m in manual:
                events.append({"post": post["id"], "date": post["date"][:10], "level": level(m.get("role", "")), **m})
            continue
        ev, warn = parse_post(post, orgs)
        events += ev
        if warn:
            review.append({"post": post["id"], "sabab": sorted(set(warn)), "matn": clean(post["text"])})
    persons = [career(p) for p in link_persons(events, posts, overrides)]
    chairs = {}                                                 # rahbarlik o'rni bitta: yangisi kelsa, avvalgisi almashgan
    for p in persons:
        for e in p["events"]:
            if e["level"] == "chair" and e["kind"] != "out" and not e.get("side"):
                chairs.setdefault(e["org"], []).append((e["date"], p["i"]))
    for p in persons:
        c = p["cur"]
        if c and c["level"] == "chair" and not c["left"]:
            later = [x for x in sorted(chairs.get(c["org"], [])) if x[0] > c["date"] and x[1] != p["i"]]
            if later:
                c["succ"] = {"p": later[-1][1], "date": later[-1][0]}
    for p in persons:                                           # yoshlar bir-biriga zid bo'lsa: ism noto'g'ri birlashgan
        b = [(e["date"][5:], int(e["date"][:4]) - e["age"]) for e in p["events"] if e.get("age")]
        p["birth"] = min(y for _, y in b) if b else None
        p["bday"] = min(b)[0] if b else None
        if len({y for _, y in b}) > 1:
            review.append({"post": p["events"][-1]["post"], "sabab": ["yosh maʼlumotlari zid"], "matn": " / ".join(p["names"])})
    for k in orgs.new:
        review.append({"post": None, "sabab": ["yangi tashkilot: src/orgs.json ga qoʻshing"], "matn": orgs.new[k]["name"]})
    return {"events": events, "persons": persons, "orgs": orgs.all(), "review": review}


if __name__ == "__main__":
    r = run(json.loads((SRC.parent / "data/posts.json").read_text(encoding="utf-8")))
    print(len(r["events"]), "hodisa,", len(r["persons"]), "shaxs,", sum(len(p["moves"]) for p in r["persons"]), "o'tish")
