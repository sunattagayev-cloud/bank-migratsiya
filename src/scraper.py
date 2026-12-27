"""Ochiq Telegram kanal postlarini AVTORIZATSIYASIZ yig'adi (API_ID, API_HASH, telefon raqami kerak emas).

Manba: https://t.me/s/<kanal> - Telegram har qanday ochiq kanal uchun beradigan veb-ko'rinish.
Natija asl skriptdagi bilan bir xil sxemada: channel, id, date (UTC), text, views, image_path, reactions + reply_to.

Kunlik ishga tushganda faqat yangi postlar olinadi; oxirgi sahifa esa ko'rishlar soni va tahrirlarni yangilash uchun
har safar qayta o'qiladi.
"""
import io
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36",
      "Accept-Language": "uz,ru;q=0.8,en;q=0.6"}


# "Channel created", "Channel name was changed to ..." - e'lon emas, Telegramning xizmat xabari
SERVICE = re.compile(r"^(?:Channel (?:created|name was changed|photo (?:updated|removed))|.{0,80} pinned )")


class ScrapeError(RuntimeError):
    pass


def session():
    s = requests.Session()
    s.headers.update(UA)
    return s


def get(s, url, tries=4, **kw):
    for i in range(tries):
        try:
            r = s.get(url, timeout=30, **kw)
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            if i == tries - 1:
                raise ScrapeError(f"{url} ochilmadi: {e}") from e
            time.sleep(3 * 2 ** i)


def number(x):
    """'1.84K' -> 1840. Telegram 1000 dan yuqorisini yaxlitlab ko'rsatadi."""
    m = re.fullmatch(r"([\d.,]+)\s*([KM]?)", (x or "").strip())
    return round(float(m[1].replace(",", ".")) * {"": 1, "K": 1e3, "M": 1e6}[m[2]]) if m else None


def parse_page(html, channel):
    """Bitta sahifadagi postlar: (post, rasm_url) juftliklari."""
    out = []
    for box in BeautifulSoup(html, "lxml").select(".tgme_widget_message[data-post]"):
        ch, _, mid = box["data-post"].partition("/")
        if ch.lower() != channel.lower() or not mid.isdigit() or "service_message" in box.get("class", []):
            continue
        reply = box.select_one("a.tgme_widget_message_reply")
        reply_to = None
        if reply:
            m = re.search(r"/(\d+)(?:\?|$)", reply.get("href", ""))
            reply_to = int(m[1]) if m else None
            reply.extract()                                  # iqtibos matni asosiy matnga aralashmasin
        t = box.select_one(".tgme_widget_message_date time[datetime]") or box.select_one("time[datetime]")
        if not t:
            continue
        body = box.select_one(".js-message_text") or box.select_one(".tgme_widget_message_text")
        text = None
        if body:
            for br in body.find_all("br"):
                br.replace_with("\n")
            text = body.get_text().strip() or None
        if text and SERVICE.match(text):
            continue
        ph = box.select_one("a.tgme_widget_message_photo_wrap")
        m = re.search(r"background-image:\s*url\(['\"]?([^'\")]+)", ph.get("style", "")) if ph else None
        reactions = {}
        for r in box.select(".tgme_reaction"):
            icon = r.select_one("b, tg-emoji, .emoji")
            emo = icon.get_text(strip=True) if icon else ""
            cnt = number(re.sub(re.escape(emo), "", r.get_text(strip=True), count=1) if emo else r.get_text(strip=True))
            if cnt:
                reactions[emo or "⭐"] = cnt
        v = box.select_one(".tgme_widget_message_views")
        out.append(({
            "channel": channel, "id": int(mid),
            "date": datetime.fromisoformat(t["datetime"]).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            "text": text, "views": number(v.get_text()) if v else None,
            "image_path": None, "reactions": reactions, "reply_to": reply_to,
        }, m[1] if m else None))
    return out


def save_photo(s, url, path, width):
    r = get(s, "https:" + url if url.startswith("//") else url)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:                                                     # Pillow bo'lsa kichraytiramiz: sayt tez ochiladi
        from PIL import Image
        im = Image.open(io.BytesIO(r.content)).convert("RGB")
        im.thumbnail((width, width * 2))
        im.save(path, "JPEG", quality=82)
    except ImportError:
        path.write_bytes(r.content)


def merge(old, new):
    """Eski yozuvni yangilaydi. Aniq ko'rishlar soni (3102) yaxlitlangani (3.1K) bilan almashtirilmaydi."""
    if not old:
        return new
    out = {**old, **{k: v for k, v in new.items() if v not in (None, {}, "")}}
    a, b = old.get("views"), new.get("views")
    if a and b and b < a * 1.01:
        out["views"] = a
    return out


def update(posts, channel, site_dir, full=False, photos=True, width=480, pause=1.0, log=print):
    """posts ro'yxatini yangilab qaytaradi: (posts, yangi_postlar_soni)."""
    s = session()
    known = {(p["channel"], p["id"]): p for p in posts}
    before, new_count, pages, failed = None, 0, 0, 0
    while True:
        url = f"https://t.me/s/{channel}" + (f"?before={before}" if before else "")
        items = parse_page(get(s, url).text, channel)
        pages += 1
        if not items:
            if pages == 1:
                raise ScrapeError(f"@{channel}: post topilmadi. Kanal yopiq, veb-ko'rinishi o'chirilgan yoki Telegram sahifa tuzilishini o'zgartirgan.")
            break
        if pages == 1 and not any(p["text"] for p, _ in items):
            raise ScrapeError(f"@{channel}: postlar bor, lekin matn o'qilmadi. Telegram sahifa tuzilishi o'zgargan bo'lishi mumkin.")
        todo = 0
        for p, img in items:
            key = (channel, p["id"])
            if key not in known:
                new_count += 1
                todo += 1
            rel = f"media/{channel}/{p['id']}.jpg"
            if img and photos:
                f = Path(site_dir) / rel
                if not f.exists():
                    todo += 1
                    try:
                        save_photo(s, img, f, width)
                    except Exception as e:                   # bitta rasm butun yig'ishni to'xtatmasin
                        failed += 1
                        log(f"  rasm yuklanmadi [{p['id']}]: {e}")
                if f.exists():
                    p["image_path"] = rel
            known[key] = merge(known.get(key), p)
        lo = min(p["id"] for p, _ in items)
        log(f"  @{channel}: {pages}-sahifa, {len(items)} post (#{lo} gacha), jami yangi: {new_count}")
        if (not todo and not full) or lo <= 1 or (before and lo >= before):
            break
        before = lo
        time.sleep(pause)
    if failed:
        log(f"  Diqqat: {failed} ta rasm yuklanmadi, keyingi safar qayta uriniladi")
    return sorted(known.values(), key=lambda p: (p["channel"], -p["id"])), new_count
