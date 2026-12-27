"""Bitta buyruq: yangi postlarni yig'adi -> tahlil qiladi -> dashboardni yangilaydi.

  python run.py                 kunlik yangilash (faqat yangi postlar)
  python run.py --full          kanalni boshidan to'liq o'qish
  python run.py --offline       internetsiz: mavjud data/posts.json ni qayta tahlil qilish
  python run.py --no-photos     rasmlarni yuklamaslik
  python run.py --import FAYL   eski skript bilan yig'ilgan JSON ni qo'shish
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
import build as B          # noqa: E402
import scraper as S        # noqa: E402


def channels():
    """channels.txt (har qatorda bitta kanal) yoki eski Telegram_channels.xlsx."""
    f, x, rows = ROOT / "channels.txt", ROOT / "Telegram_channels.xlsx", []
    if x.exists():
        import openpyxl
        rows = [str(r[0]) for r in openpyxl.load_workbook(x, read_only=True).active.iter_rows(values_only=True) if r and r[0]]
    elif f.exists():
        rows = f.read_text(encoding="utf-8").splitlines()
    out = []
    for r in rows:
        r = r.split("#")[0].strip()
        m = re.search(r"(?:t\.me/(?:s/)?|^@?)([A-Za-z]\w{3,})", r)
        if m and m[1] not in out:
            out.append(m[1])
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--full", action="store_true")
    a.add_argument("--offline", action="store_true")
    a.add_argument("--no-photos", action="store_true")
    a.add_argument("--import", dest="imp", metavar="FAYL")
    a = a.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")            # Windows konsoli uchun

    store = ROOT / "data/posts.json"
    posts = B.load(store, [])
    if a.imp:
        known = {(p["channel"], p["id"]): p for p in posts}
        for p in B.load(Path(a.imp), []):
            known[(p["channel"], p["id"])] = S.merge(p, known.get((p["channel"], p["id"]), {}))
        posts = sorted(known.values(), key=lambda p: (p["channel"], -p["id"]))

    errors = []
    if not a.offline:
        names = channels()
        if not names:
            sys.exit("channels.txt bo'sh: kanal nomini yozing, masalan bankmoliya_tayinlov")
        if len(names) > 1:
            print(f"Diqqat: dashboard bitta kanal uchun, faqat @{names[0]} o'qiladi")
        for ch in names[:1]:
            try:
                posts, n = S.update(posts, ch, ROOT / "site", full=a.full, photos=not a.no_photos)
                print(f"@{ch}: {n} ta yangi post")
            except S.ScrapeError as e:
                errors.append(str(e))
    if not posts:
        sys.exit("Ma'lumot yo'q. " + " ".join(errors))
    for p in posts:
        p["image_path"] = B.fix_path(p.get("image_path"))
    B.dump(store, posts, indent=1)
    B.build(posts)
    if errors:                                              # xato kodi bilan tugaydi: GitHub sizga xat yuboradi
        sys.exit("XATO: " + " | ".join(errors))


if __name__ == "__main__":
    main()
