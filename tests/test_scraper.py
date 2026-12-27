"""t.me/s sahifasining tuzilishini takrorlaydigan namuna ustida sinov (internet kerak emas)."""
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import scraper as S  # noqa: E402


def msg(i, text, photo=True, reply=None, views="1.84K"):
    return f'''<div class="tgme_widget_message_wrap js-widget_message_wrap"><div class="tgme_widget_message text_not_supported_wrap js-widget_message" data-post="kanal/{i}">
    <div class="tgme_widget_message_bubble"><div class="tgme_widget_message_author accent_color"><a class="tgme_widget_message_owner_name" href="https://t.me/kanal"><span dir="auto">Kanal</span></a></div>
    {f'<a class="tgme_widget_message_reply user-color-default" href="https://t.me/kanal/{reply}"><div class="tgme_widget_message_author accent_color"><span class="tgme_widget_message_author_name">Kanal</span></div><div class="tgme_widget_message_text js-message_reply_text" dir="auto">ESKI MATN</div></a>' if reply else ''}
    {f"""<a class="tgme_widget_message_photo_wrap" href="https://t.me/kanal/{i}" style="width:800px;background-image:url('https://cdn4.telesco.pe/file/{i}.jpg')"><div class="tgme_widget_message_photo" style="padding-top:66%"></div></a>""" if photo else ''}
    <div class="tgme_widget_message_text js-message_text before_footer" dir="auto"><tg-emoji emoji-id="1"><i class="emoji" style="background-image:url('//telegram.org/img/emoji/40/F09F8FA6.png')"><b>🏦</b></i></tg-emoji> {text}<br/><br/><a href="https://t.me/kanal">Каналга уланиш</a> | <a href="https://t.me/bot">Хабар юбориш</a></div>
    <div class="tgme_widget_message_reactions js-message_reactions"><span class="tgme_reaction"><i class="emoji" style="background-image:url('//telegram.org/img/emoji/40/F09F918D.png')"><b>👍</b></i>28</span><span class="tgme_reaction"><i class="emoji"><b>🏆</b></i>1</span></div>
    <div class="tgme_widget_message_footer compact js-message_footer"><div class="tgme_widget_message_info short js-message_info"><span class="tgme_widget_message_views">{views}</span><span class="copyonly"> views</span><span class="tgme_widget_message_meta"><a class="tgme_widget_message_date" href="https://t.me/kanal/{i}"><time datetime="2026-12-22T11:21:04+00:00" class="time">11:21</time></a></span></div></div>
    </div></div></div>'''


def jpg():
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (900, 700), "#336655").save(b, "JPEG")
    return b.getvalue()


class Fake:
    """before=N so'ralsa, N dan kichik 3 ta postni beradi."""
    def __init__(self, ids):
        self.ids, self.pages, self.photos, self.pic = ids, [], 0, jpg()

    def __call__(self, s, url, **kw):
        if "telesco.pe" in url:
            self.photos += 1
            return mock.Mock(content=self.pic)
        before = int(url.split("before=")[1]) if "before=" in url else 10 ** 9
        self.pages.append(before)
        page = sorted(i for i in self.ids if i < before)[-3:]
        return mock.Mock(text="<html><body>" + "".join(msg(i, f"Матн {i}", reply=2 if i == 9 else None) for i in page) + "</body></html>")


class Scraper(unittest.TestCase):
    def test_page_fields(self):
        (p, img), = S.parse_page(msg(391, "Хасан &amp; Ҳусан", reply=28), "kanal")
        self.assertEqual((p["id"], p["date"], p["views"], p["reply_to"]), (391, "2026-12-22 11:21:04", 1840, 28))
        self.assertEqual(p["text"], "🏦 Хасан & Ҳусан\n\nКаналга уланиш | Хабар юбориш")
        self.assertEqual(p["reactions"], {"👍": 28, "🏆": 1})
        self.assertEqual(img, "https://cdn4.telesco.pe/file/391.jpg")

    def test_no_photo(self):
        (_, img), = S.parse_page(msg(5, "x", photo=False), "kanal")
        self.assertIsNone(img)

    def test_service_messages_skipped(self):
        html = msg(1, "x").replace("🏦", "").replace(" x<br/>", "Channel created<br/>") + msg(3, "y").replace("text_not_supported_wrap", "service_message")
        self.assertEqual(S.parse_page(html, "kanal"), [])

    def test_full_then_incremental(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S.time, "sleep"):
            f = Fake(range(1, 10))
            with mock.patch.object(S, "get", f):
                posts, n = S.update([], "kanal", d, log=lambda *_: None)
            self.assertEqual((n, len(posts), f.photos), (9, 9, 9))
            self.assertEqual(posts[0]["id"], 9)
            self.assertTrue((Path(d) / posts[0]["image_path"]).exists())
            f = Fake(range(1, 12))                                # ertasi kuni 2 ta yangi post
            with mock.patch.object(S, "get", f):
                posts, n = S.update(posts, "kanal", d, log=lambda *_: None)
            self.assertEqual((n, len(posts), f.photos, len(f.pages)), (2, 11, 2, 2))
            f = Fake(range(1, 12))                                # yangilik yo'q: bitta so'rov yetadi
            with mock.patch.object(S, "get", f):
                _, n = S.update(posts, "kanal", d, log=lambda *_: None)
            self.assertEqual((n, len(f.pages), f.photos), (0, 1, 0))

    def test_exact_views_kept(self):
        self.assertEqual(S.merge({"views": 3102}, {"views": 3100})["views"], 3102)
        self.assertEqual(S.merge({"views": 1833}, {"views": 2400})["views"], 2400)

    def test_closed_channel_is_error(self):
        with mock.patch.object(S, "get", lambda s, u, **k: mock.Mock(text="<html></html>")):
            with self.assertRaises(S.ScrapeError):
                S.update([], "kanal", ".", log=lambda *_: None)


if __name__ == "__main__":
    unittest.main()
