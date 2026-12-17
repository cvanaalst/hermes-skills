# Eenheden en parameternamen gelijktrekken

Doel: één tijdreeks per gemeten grootheid, ook al komt dezelfde parameter over
tien jaar uit twee labo's met andere notatie. Twee sleutelkolommen in de CSV:
`eenheid_norm` en `parameter_norm`.

## Eenheden: aliaslijst

Sleutel = lowercase zonder spaties. Dezelfde getalwaarde, andere notatie → één
reeks. `mcg` = `µg`, en de massa-concentraties vallen samen omdat 1 pg/mL =
1 ng/L en 1 ng/mL = 1 µg/L.

| Ruwe eenheid | canoniek |
|---|---|
| `x 1.000/µL`, `x10^9/L`, `1000/mm3`, `x 1000/mm3` | `10^9/L` |
| `/µL`, `/mm3` | `10^6/L` |
| `milj./µL`, `milj./mm3` | `10^12/L` |
| `mcg/L`, `µg/L` | `µg/L` |
| `mcg/dL`, `µg/dL` | `µg/dL` |
| `pg/mL` | `ng/L` |
| `ng/mL` | `µg/L` |
| `mIU/L`, `mU/L` | `mU/L` |
| `mL/min/1,73m2` | `mL/min/1,73m²` |
| `/1.000 RBC`, `/1000 RBC` | `/1000 RBC` |
| `U/L` / `IU/L` | blijven apart |

`U/L` en `IU/L` niet samenvoegen zonder na te gaan of het labo dezelfde
internationale eenheid bedoelt; bij twijfel twee reeksen laten staan en het in
de nota benoemen.

## Parameternamen: wat wél samenvoegen

Alleen echte synoniemen: zelfde grootheid, zelfde eenheid, alleen een andere
spelling of een toegevoegde methode-aanduiding die niets aan de meting verandert.

| Ruwe namen | canoniek |
|---|---|
| `Hemoglobine A1c`, `HbA1c`, `Hemoglobine A1c (NGSP)` (in %) | `Hemoglobine A1c (NGSP)` |
| `Prostaat spec. antigeen`, `PSA` | `Prostaat specifiek antigeen (PSA)` |

## Wat níet samenvoegen

Deze lijken tekstueel op elkaar maar zijn verschillende metingen. Samenvoegen
maakt een reeks die klinisch niets betekent:

- `LDL-cholesterol berekend` vs `LDL-cholesterol gemeten`
- `Glucose nuchter` vs `Glucose niet nuchter`
- `HDL-cholesterol` vs `Non-HDL-cholesterol`
- `Bilirubine totaal` vs `direct` vs `indirect`
- `MCH` vs `MCHC`
- `eGFR (MDRD)` vs `eGFR (CKD-EPI)` — andere formule, andere referentie
- `TSH` vs `FT4` vs `FT3`

Beslisregel: verschilt de vraag die de meting beantwoordt, dan is het een andere
parameter. Bij twijfel apart laten en de twee reeksen naast elkaar in de nota
tonen met één regel uitleg — dat is eerlijker dan een kunstmatige reeks.

## Referenties die per labo/vestiging verschillen

Dezelfde parameter kan een andere referentierange krijgen bij een andere
vestiging of in een ander decennium (bv. HDL `≥40` vs `≥41`, Gamma-GT `≤57` vs
`≤61`). Neem de range over zoals hij in dít rapport staat (`ref_tekst`),
normaliseer referenties nooit naar één vaste range, en vergelijk een waarde met
de range van zijn eigen afname.

## Structureel "afwijkende" reeksen

Een vaste ondergrens die niet leeftijdsgecorrigeerd is (`eGFR (CKD-EPI)` `≥90`)
maakt een stabiele reeks permanent rood. Dat is een eigenschap van de
referentie, geen verandering in gezondheid: benoem het in de nota bij de reeks,
zodat de lezer de vlag niet als verslechtering leest.
