"""site/index.html dagi kirill -> lotin o'girgichni Node.js bilan sinaydi (Node bo'lmasa, o'tkazib yuboriladi)."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "site/index.html").read_text(encoding="utf-8")
CASES = {
    # дж = d + j
    "Зоҳиджон Зокиржонович Зуннунов": "Zohidjon Zokirjonovich Zunnunov", "Умиджон": "Umidjon", "Саиджонов": "Saidjonov", "Фарҳоджон": "Farhodjon",
    "Мақсаджон": "Maqsadjon", "Ахмаджанович": "Axmadjanovich", "Мураджанович": "Muradjanovich",
    # дж = j
    "Джураев": "Jurayev", "Абдилходжаевич": "Abdilxojayevich", "Раджабмуродович": "Rajabmurodovich", "Аминджанович": "Aminjanovich",
    "Мирзаджонов": "Mirzajonov", "Алиджон": "Alijon", "Анаджан": "Anajan", "Орифджонов": "Orifjonov",
    # ъ, ц, щ, е
    "Яхъё": "Yaxyo", "Раъно": "Raʼno", "Саъдулла": "Saʼdulla", "дирекцияси": "direksiyasi", "акциядор": "aksiyador", "инвестициялар": "investitsiyalar",
    "Кравцова": "Kravtsova", "Глущенко": "Glushchenko", "Екатерина": "Yekaterina", "Абдуллаев": "Abdullayev", "эълон": "eʼlon",
    # o'zbek harflari
    "Ғўзал Қўчқор ўғли Ҳамидов": "Gʻoʻzal Qoʻchqor oʻgʻli Hamidov", "МЧЖ ШЕРЗОД Чори": "MCHJ SHERZOD Chori",
}


@unittest.skipUnless(shutil.which("node"), "Node.js yo'q")
class Latin(unittest.TestCase):
    def test_all(self):
        js = HTML[HTML.index("const T = {"):HTML.index("let cyr = false")]
        out = subprocess.run(["node", "-e", js + f"console.log(JSON.stringify({json.dumps(list(CASES))}.map(lat)))"], capture_output=True, text=True, encoding="utf-8", check=True)
        for src, got in zip(CASES, json.loads(out.stdout)):
            with self.subTest(src):
                self.assertEqual(got, CASES[src])


if __name__ == "__main__":
    unittest.main()
