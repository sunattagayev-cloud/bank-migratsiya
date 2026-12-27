# Bank kadrlari migratsiyasi

[@bankmoliya_tayinlov](https://t.me/bankmoliya_tayinlov) ochiq kanalidagi eʼlonlarni har kuni avtomatik yigʻib, kim qaysi bankdan qaysi bankka oʻtganini koʻrsatadigan dashboard. Telegram akkaunti, API_ID va API_HASH kerak emas.

## Tez boshlash

```
pip install -r requirements.txt
python run.py
```

Soʻng `site/index.html` faylini brauzerda oching. Birinchi ishga tushirishda barcha rasmlar yuklanadi (taxminan 20 sahifa), keyingilarida faqat yangi postlar olinadi.

Rasmlar kompyuteringizda bor boʻlsa, eski `media` papkasini `site/` ichiga koʻchiring, qayta yuklanmaydi.

| Buyruq | Vazifasi |
|---|---|
| `python run.py` | Yangi postlar, tahlil va dashboardni yangilash |
| `python run.py --full` | Kanalni boshidan toʻliq oʻqish |
| `python run.py --offline` | Internetsiz, mavjud maʼlumotni qayta tahlil qilish |
| `python run.py --no-photos` | Rasmlarni yuklamaslik |
| `python run.py --import eski.json` | Eski skript yiqqan JSON ni qoʻshish |

## Har kuni avtomatik ishlashi

### 1-usul: GitHub (tavsiya etiladi, kompyuter yoqiq turishi shart emas)

1. GitHub'da boʻsh repository oching (README qoʻshmang). Bepul tarifda Pages ishlashi uchun u **Public** boʻlishi kerak.
2. Loyiha papkasida quyidagini bajaring:

   ```
   git init -b main
   git add .
   git commit -m "Birinchi versiya"
   git remote add origin https://github.com/sunattagayev-cloud/bank-migratsiya.git
   git push -u origin main
   ```

3. Repository ichida **Settings → Pages → Source** qiymatini **GitHub Actions** qiling.
4. **Actions → Kunlik yangilash → Run workflow** tugmasini bosing. Birinchi ishga tushirishda rasmlar ham yuklanadi.

Dashboard manzili: `https://sunattagayev-cloud.github.io/bank-migratsiya/`

Shundan keyin har kuni 21:17 da (Toshkent) yangilanadi. Vaqtni `.github/workflows/daily.yml` dagi `cron` qatorida oʻzgartiring (UTC boʻyicha yoziladi). Xato boʻlsa, GitHub elektron pochtangizga xabar yuboradi.

> GitHub Pages sahifasi internetda hammaga ochiq boʻladi. Faqat oʻzingiz koʻrmoqchi boʻlsangiz, 2-usulni tanlang.

### 2-usul: Windows Task Scheduler

Buyruqlar satrida, yoʻlni oʻzingiznikiga almashtirib:

```
schtasks /create /tn "Bank migratsiya" /tr "C:\bank-migratsiya\run_daily.bat" /sc daily /st 21:17
```

### 3-usul: Linux server

```
17 21 * * * cd /opt/bank-migratsiya && python3 run.py >> log.txt 2>&1
```

## Qanday ishlaydi

```
t.me/s/kanal ──> src/scraper.py ──> data/posts.json ──> src/extractor.py ──> src/build.py ──> site/data/data.js ──> site/index.html
```

**Matn xarakteri.** Kanal deyarli bir xil qolipda yozadi: tashkilot, lavozim, F.I.Sh. va feʼl. Parser uch turdagi hodisani ajratadi:

| Hodisa | Belgisi | Nima beradi |
|---|---|---|
| Tayinlov | тайинланди, сайланди, киритилди, тасдиқланди | yangi ish joyi va lavozim |
| Ketish | озод қилинди, тарк этди, ваколати тугатилди | tark etilgan joy va sana |
| Tugʻilgan kun | ёшга тўлди | shaxsning shu kundagi ish joyi va lavozimini tasdiqlaydi |

**Migratsiya.** Shaxsning ketma-ket ikki eʼlonida tashkilot har xil boʻlsa, bu oʻtish hisoblanadi. Asosiy ishini saqlagan holda boshqa bank kuzatuv kengashiga kirish oʻtish sanalmaydi.

**Ismlarni birlashtirish.** Kanal bir odamni turlicha yozadi (Жўраев / Джураев, Маҳкамов / Махкамов). Parser ism, otasining ismi va familiyani alohida solishtiradi va yoshi mos kelishini tekshiradi.

## Natija fayllari

- `data/posts.json`: xom postlar (eski skript sxemasi + `reply_to`)
- `data/events.json`: har bir hodisa
- `data/persons.json`: shaxslar va ularning hodisalari
- `data/moves.json`: tashkilotlararo oʻtishlar
- `data/review.json`: parser tushunmagan postlar. Boʻsh `[]` boʻlsa, hammasi oʻqilgan

## Xatoni qoʻlda tuzatish

`overrides.json` ni tahrirlab, `python run.py --offline` ni ishga tushiring:

```json
{
  "aliases": {"Notoʻgʻri Yozilgan Ism": "Тўғри Ёзилган Исм"},
  "latin": {"Рафал Ющак": "Rafal Juszczak"},
  "posts": {"391": [{"kind": "in", "name": "Хасан Равшанович Мирзажонов", "org": "kapital", "role": "Бошқарув раиси ўринбосари"}]},
  "skip_posts": [123]
}
```

`latin`: shaxs ismining lotincha yozilishini qoʻlda belgilaydi (chapda kirillcha, dashboarddagi kabi).

`kind`: `in` tayinlov, `out` ketish, `bday` tugʻilgan kun. `org` kodi `src/orgs.json` dan olinadi. Yangi bank paydo boʻlsa, avtomatik qoʻshiladi va `review.json` da eslatiladi.

## Cheklovlar

- Telegram veb-sahifasi koʻrishlar sonini yaxlitlab beradi (3102 oʻrniga 3.1K). Avval yigʻilgan aniq sonlar saqlanadi.
- Veb-koʻrinishi yopiq yoki maxfiy kanallar bu usulda oʻqilmaydi.
- Dashboard faqat kanal eʼlon qilgan oʻzgarishlarni biladi.
- `views` va reaksiyalar oxirgi 20 ta post uchun har kuni yangilanadi. Hammasini yangilash uchun `--full`.
