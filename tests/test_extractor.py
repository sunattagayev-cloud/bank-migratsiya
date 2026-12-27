"""Haqiqiy postlardan olingan qiyin holatlar."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import extractor as X  # noqa: E402

POSTS = json.loads((ROOT / "data/posts.json").read_text(encoding="utf-8"))
BY = {p["id"]: p for p in POSTS}


def ev(i):
    return [(e["kind"], e["name"], e["org"], e["level"]) for e in X.parse_post(BY[i], X.Orgs())[0]]


def person(r, part):
    return next(p for p in r["persons"] if any(part in n for n in p["names"]))


class Extractor(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(ev(391), [("in", "Хасан Равшанович Мирзажонов", "kapital", "deputy")])

    def test_two_people_one_post(self):
        self.assertEqual([x[:3] for x in ev(384)], [("out", "Бахадир Уббиниязович Алланиязов", "mkb"), ("out", "Икрам Каримбаевич Джуманиязов", "mkb")])

    def test_transfer_in_one_post(self):
        self.assertEqual(ev(200), [("out", "Малик Абдуахатович Авазов", "ipak", "deputy"), ("in", "Малик Абдуахатович Авазов", "anor", "deputy")])

    def test_surname_first(self):
        self.assertEqual(ev(75)[0][1], "Дилшод Акмалевич Пулатов")

    def test_no_patronymic(self):
        self.assertEqual(ev(17), [("in", "Муродхужа Турахужаев", "mkb", "head")])
        self.assertEqual(ev(16), [("out", "Амал Баймаханов", "anor", "head")])

    def test_previous_job_named(self):
        e = X.parse_post(BY[18], X.Orgs())[0][0]
        self.assertEqual((e["frm"]["org"], e["org"]), ("tbc", "uzum"))

    def test_founders_are_not_employer(self):
        self.assertEqual(ev(248)[0][2], "sss")

    def test_unknown_bank_is_added(self):
        o = X.Orgs()
        e, _ = X.parse_post({"id": 1, "date": "2027-01-05 10:00:00", "text": '🏦 Али Валиевич Каримов "Yulduz Bank" АЖ бошқаруви раиси лавозимига тайинланди.'}, o)
        self.assertEqual((e[0]["name"], e[0]["level"], o.new[e[0]["org"]]["type"]), ("Али Валиевич Каримов", "chair", "bank"))

    def test_unreadable_post_goes_to_review(self):
        r = X.run([{"id": 1, "date": "2027-01-05 10:00:00", "text": "Каналимизда янги рукн очилди."}])
        self.assertEqual(len(r["review"]), 1)

    def test_names_merge(self):
        for a, b in [("Бахтиёржон Самадович Джураев", "Бахтиёржон Самадович Жўраев"), ("Бобир Баходирович Ашрафхонов", "Бобир Баходирович Ашрафханов"), ("Максим Быков", "Максим Валерьевич Быков")]:
            self.assertTrue(X.same_person(a, b), (a, b))
        for a, b in [("Бахтиёржон Самадович Жўраев", "Бахтиёржон Тўймуратович Жўраев"), ("Бахтиёр Мураджанович Алимов", "Баходир Мураджанович Алимов"), ("Мадина Авазбек қизи Юсупова", "Мадина Абдуварисовна Юсупова")]:
            self.assertFalse(X.same_person(a, b), (a, b))

    def test_canonical_prefers_uzbek_spelling(self):
        ev = lambda *n: [{"name": x} for x in n]  # noqa: E731
        for names, want in [(("Зохиджон Закиржанович Зуннунов", "Зоҳиджон Зокиржонович Зуннунов"), "Зоҳиджон Зокиржонович Зуннунов"),
                            (("Баходир Алимович Мирзаев", "Баҳодир Алимович Мирзаев", "Баходир Алимович Мирзаев"), "Баҳодир Алимович Мирзаев"),
                            (("Бахтиёржон Самадович Джураев", "Бахтиёржон Самадович Жўраев"), "Бахтиёржон Самадович Жўраев"),
                            (("Максим Быков", "Максим Валерьевич Быков"), "Максим Валерьевич Быков")]:
            self.assertEqual(X.canonical(list(dict.fromkeys(names)), ev(*names)), want)

    def test_foreign_name_in_brackets(self):
        r = X.run(POSTS)
        p = person(r, "Ющак")
        self.assertEqual(X.latin_original(p["events"], {x["id"]: X.clean(x["text"]) for x in POSTS if x["text"]}), "Rafal Juszczak")

    def test_role_typos(self):
        self.assertEqual(X.role_text(" Маълумотларни бошкариш буйича бош директор лавозимига")[0], "Маълумотларни бошқариш бўйича бош директор")

    def test_career(self):
        r = X.run(POSTS)
        m = [x for x in person(r, "Алимович Мирзаев")["moves"] if x["date"] < "2027"]
        self.assertEqual([(x["from"], x["to"], x["gap"]) for x in m[:2]], [("garant", "octo", 219), ("octo", "xalq", None)])

    def test_board_seat_is_not_migration(self):
        self.assertFalse([m for m in person(X.run(POSTS), "Черикбаева")["moves"] if m["to"] == "hamkor" and m["date"] < "2027"])


if __name__ == "__main__":
    unittest.main()
