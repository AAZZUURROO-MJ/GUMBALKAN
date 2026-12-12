# GUMBALKAN – přehrávač závodů

Interaktivní záznam vytrvalostních závodů: průběžné pořadí, mapa okruhu s polohou všech týmů, zastávky v boxech, vlajky a detail každého týmu se všemi koly.

**Živě:** https://aazzuurroo-mj.github.io/GUMBALKAN/

## Závody

| Závod | Datum | Okruh | Zdroj dat |
|---|---|---|---|
| GUMBALKAN GRAND PRIX 6H LE MOST | 29. 11. 2026 | Autodrom Most | Speedhive live timing |
| GUMBALKAN GRAND PRIX 6H LE MOST – sobota | 28. 11. 2026 | Autodrom Most | PDF časomíry MYLAPS Orbits |
| GUMBALKAN GRAND PRIX 6H LE MOST – pátek | 27. 11. 2026 | Autodrom Most | PDF časomíry MYLAPS Orbits |
| GUMBALKAN 7H LE BRNO – neděle | 25. 10. 2026 | Automotodrom Brno | PDF časomíry casomeric.cz |
| GUMBALKAN 7H LE BRNO – sobota | 24. 10. 2026 | Automotodrom Brno | PDF časomíry casomeric.cz |
| GUMBALKAN VYSOKÉ MÝTO (experimentálně) | 26. 10. 2026 | Autodrom Vysoké Mýto | PDF časomíry casomeric.cz |
| GUMBALKAN VYSOKÉ MÝTO – sobota (experimentálně) | 25. 10. 2025 | Autodrom Vysoké Mýto | průjezdy z PDF casomeric.cz (CSV), výsledky z casomeric.cz |

Závod se přepíná v hlavičce přehrávače, nebo odkazem `?race=<id>`.

## Co je v repozitáři

| Cesta | Obsah |
|---|---|
| `index.html` | Celý přehrávač (HTML, CSS a JavaScript v jednom souboru). Závod v sobě nemá, data si načítá. |
| `races/index.json` | Seznam závodů. Co je tady, to přehrávač nabídne. |
| `races/*.json` | Data jednotlivých závodů. |
| `tracks/*.json` | Okruhy: středová čára, boxová ulička, rychlostní profil. |
| `tools/speedhive-download.js` | Stažení závodu ze Speedhive live timingu z konzole prohlížeče. |
| `tools/casomeric-pdf.py` | Převod PDF výsledků časomíry casomeric.cz na data závodu. |
| `tools/speedhive-live.js` | Vysílač pro live režim: spustí se v konzoli na stránce běžící session na Speedhive, otevře přehrávač a průběžně mu předává data. |
| `tools/live-proxy-worker.js` | Přeposílač live stavu (Cloudflare Worker + D1): přehrávač s daty ze Speedhive do něj posílá stav závodu, ostatní přehrávače v live režimu si ho čtou. |
| `tools/orbits-pdf.py` | Převod PDF z časomíry MYLAPS Orbits (výsledky a časy kol všech týmů) na data závodu. |
| `tools/build-standalone.py` | Složení přehrávače a jednoho závodu do jediného souboru. |

## Jak přidat další závod

1. **Stáhni data.** Otevři session na speedhive.mylaps.com a v konzoli prohlížeče spusť `tools/speedhive-download.js`. Vznikne soubor `<ID-session>_raw.json`.
2. **Ulož ho do `races/`**, ideálně pod čitelným názvem, třeba `races/nazev-zavodu-2027-05-01.json`.
3. **Zapiš ho do `races/index.json`:**

```json
{
  "id": "nazev-zavodu-2027-05-01",
  "title": "NÁZEV ZÁVODU",
  "date": "2027-05-01",
  "track": "most",
  "file": "races/nazev-zavodu-2027-05-01.json",
  "flags": [{ "kind": "red", "from": 6090000, "to": 6720000, "note": "Přerušení závodu" }],
  "lapAdjustReason": "Penalizace za výměnu auta",
  "follow": ["19"]
}
```

Povinné jsou `id`, `file` a `track`. Ostatní je volitelné:

- `flags` – vlajky, které přehrávač z dat nepozná. Časy jsou v milisekundách od startu závodu. `kind` je `red` nebo `yellow`.
- `lapAdjustReason` – popis, který se ukáže u týmů, jimž časomíra během závodu upravila počet kol.
- `follow` – startovní čísla týmů, které jsou sledované hned po otevření.
- `default` na začátku souboru určuje, který závod se otevře jako první.

### Závod z PDF časomíry casomeric.cz

Když jsou k dispozici jen PDF (výsledková listina a „průjezdy podle čísel“ s časy kol):

```
python3 tools/casomeric-pdf.py zavod.pdf zavod_casy.pdf races/muj-zavod.json --title "NÁZEV ZÁVODU"
```

Skript data ověří proti výsledkové listině a skončí chybou, pokud něco nesedí. Názvy týmů, které se ve výsledcích zalomily na dva řádky, se opraví přepínačem `--name 22="Celý název"`.

Přehrávač umí dva formáty dat: surový export ze Speedhive (to, co stáhne skript) a vlastní `race-replay/1`. Konkrétní závod jde otevřít odkazem `?race=<id>`.

## Formát `race-replay/1`

```json
{
  "format": "race-replay/1",
  "event": "Název akce", "session": "Název session", "date": "2026-11-29", "startTimeOfDay": "09:30:00",
  "flags": [{ "kind": "red", "from": 6090000, "to": 6720000 }],
  "teams": [{
    "no": "19", "name": "PUMA", "cls": "14",
    "startOffset": 25692,
    "laps": [167635, 151643],
    "pitIn": [10, 34],
    "lapAdjust": { "afterRecord": 57, "laps": -15, "reason": "Penalizace za výměnu auta" }
  }]
}
```

- `laps` – časy kol v milisekundách, tak jak šly za sebou.
- `startOffset` – čas od startu závodu do prvního průjezdu cílem (před prvním měřeným kolem).
- `pitIn` – indexy kol (od nuly), která skončila průjezdem boxovou uličkou.
- `cls` – konečná klasifikace: číslo, `DNF` nebo `DNS`.
- `lapAdjust` – úprava počtu kol platná od daného průjezdu. Může to být jeden záznam, nebo seznam (víc penalizací). `timeEstimated: true` značí, že okamžik není z měření.
- `retired` – tým je klasifikovaný, ale závod nedokončil.
- `trackStops` – známé stání na trati během kola (nehoda, porucha): `[{ "lap": 90, "frac": 0.92, "note": "…" }]`. Auto dojede závodním tempem na dané místo kola (`frac` 0–1 od cílové čáry), stojí a cílem projede až na konci kola.
- `stoppedAt` – místo, kde tým po posledním průjezdu cílem zůstal stát a odstoupil: `{ "frac": 0.92, "note": "…" }`.
- `pitsGiven` (u závodu) – zastávky jsou vyjmenované v datech a přehrávač je sám nedohaduje.
- `longLaps: "incident"` (u závodu) – kolo delší o více než 2 minuty bez zastávky v boxech se zobrazí jako smyk nebo nehoda na náhodném místě kola. Do 10 minut navíc auto na místě stojí a zbytek kola dojede asi o 10 % pomaleji. Od 10 minut se bere jako nepojízdné: čeká na odtah (30 % času navíc, 2–6 minut), je odtaženo do boxů rychlostí asi 40 km/h a zbytek kola stráví v boxech.

Všechno ostatní si přehrávač dopočítá: časy průjezdů cílem, pořadí v každém okamžiku, odstupy, nejlepší kola a stání v boxech.

## Co je změřené a co dopočítané

- **Změřené:** časy kol, průjezdy cílem, průjezdy boxovou uličkou, konečné pořadí. Pořadí, počty kol i nejlepší kola přehrávače sedí s výsledkovou listinou.
- **Dopočítané:** poloha auta uvnitř kola. Počítá se z rychlostního profilu okruhu, který je stejný pro všechny týmy a jen se roztahuje podle času kola. Profily Mostu i Brna jsou průměr dvou naměřených kol.
- **Odhad:** žluté fáze (když většina pole jede výrazně pomaleji) a místo, kde auto stojí při zastávce, kterou měření v boxech nezachytilo.

U závodů v Brně jsou navíc odvozené:

- **Zastávky v boxech.** PDF je neoznačuje, berou se z časů kol (kolo o více než 60 s delší, než odpovídá tempu týmu a zbytku pole).
- **Okamžik penalizace.** Výsledky uvádějí jen odečtená kola, ne kdy. Penalizace je umístěná za nejdelší kolo týmu.
- **Rychlostní profil Brna.** Je průměr dvou kol naměřených GPS loggery (2:49,8 a 2:36,2), odečtený z grafu zveřejněného na fóru jdm-meeting.cz a zarovnaný na trať podle bočního přetížení.
- **Poloha cílové čáry v Brně.** Je přibližná, asi ve třetině cílové rovinky.

## Jiný okruh

Nový okruh potřebuje vlastní soubor v `tracks/`: středovou čáru jako seznam bodů od cílové čáry ve směru jízdy, boxovou uličku, podíl času kola v každém bodě (`timeFrac`) a rychlost v každém bodě (`speedKmh`). Vzorem je `tracks/most.json`.

## Jeden soubor na poslání

```
python3 tools/build-standalone.py races/gumbalkan-6h-most-2026-11-29.json tracks/most.json gumbalkan-v1.0.html
```

Výsledný soubor funguje po otevření dvojklikem, bez serveru. Písma si stahuje z internetu, offline použije náhradní.

## Zdroj dat

Časy kol z Mostu pocházejí z veřejného live timingu MYLAPS Speedhive, časy z Brna z výsledků časomíry casomeric.cz. Mapa Mostu vychází z SVG nákresu okruhu. Mapa Brna vychází z dat OpenStreetMap, © přispěvatelé OpenStreetMap, licence ODbL.
