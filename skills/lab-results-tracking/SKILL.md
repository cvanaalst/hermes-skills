---
name: lab-results-tracking
description: "Use when turning lab PDFs into vault time series and CSV."
version: 1.0.0
author: Coach (Hermes)
license: MIT
metadata:
  hermes:
    tags: [lab, medical, pdf, obsidian, csv, time-series, dutch]
    category: health
    related_skills: [pdf, obsidian, consolidate-vault]
---

# Labo-analyses: PDF → vault tijdreeksen

Class of work: Chris levert bloedanalyses aan als PDF (`analyseYYYYMMDD.pdf`, inhoud Nederlands). De bestanden komen niet allemaal van hetzelfde labo: dezelfde keten levert per vestiging en per decennium een andere layout, andere eenheden en licht andere referentieranges. Jij extraheert elke meetwaarde, houdt één gecombineerd CSV-bestand bij over alle jaren, en genereert per afname een nota plus per parametersgroep een tijdreeks met korte duiding.

## When to Use

- Chris levert een of meer `analyseYYYYMMDD.pdf` aan (chat-bijlage, zip of een map in de vault) en wil ze verwerkt.
- Een nieuwe afname moet aan de bestaande reeks worden toegevoegd zonder de oude data te herbouwen.
- Een vraag over één parameter of trend in de analyses ("hoe staat mijn ferritine er voor").
- Niet voor generieke PDF-bewerking: gebruik `pdf`. Niet voor trainingsdata: gebruik `strava-metrics`.

## Altijd geldend

- **Rapporten in het Nederlands.** Parameter- en categorienamen exact overnemen zoals ze in de PDF staan, ook als ze lelijk zijn (`Ratio tot.chol./HDL-chol.`).
- **Geen diagnose, geen medicatieadvies, geen labo- of ECG-conclusie.** Een afwijkende waarde is een observatie plus "bespreek dit met je arts". Een patroon over meerdere afnames mag je benoemen, expliciet gelabeld als interpretatie.
- **Rode vlaggen escaleer je meteen en zonder omwegen** (pijn op de borst, onverklaarde kortademigheid, flauwvallen, een rust-HR/HRV-verschuiving die dagen aanhoudt).
- **Datum = `Staalname`, nooit de bestandsnaam of de printdatum in de voettekst.** Een PDF die jaren later opnieuw gedownload is, draagt de printdatum van die download; wijkt die af van de bestandsnaam, log het verschil in de nota in plaats van te gokken.
- **De PDF's gaan niet de vault in.** Alleen de geëxtraheerde waarden plus de bestandsnaam in `bronbestand` worden bewaard; de originelen blijven lokaal in `/opt/data/profiles/coach/labs/pdf/`. Chris wil de vault vrij houden van de brondocumenten, maar elke rij moet naar zijn PDF herleidbaar blijven.
- **Medicatie en suppletie zijn context, nooit een oordeel.** Zodra Chris een medicijn of supplement noemt: opnemen in de hub met dosis en frequentie, en de betrokken parameters krijgen een regel `Medicatiecontext` onder hun trend. Nooit starten/stoppen/aanpassen adviseren — wel "dit kan de meting beïnvloeden, bespreek het met je arts". Welke middelen welke parameter verschuiven: `references/medicatiecontext.md`.
- **Geen trend uitspreken op een halve reeks.** Zolang er nog batches PDF's onderweg zijn, is elke karakterisering ("duidelijk verbeterd", "daalt structureel") voorlopig. Komt er data bij die het beeld kantelt, zeg dan expliciet dat je eerdere uitspraak niet standhoudt in plaats van de nieuwe versie stil te presenteren.

## Werkwijze

1. **Extractie bewijzen vóór je iets schrijft.** `scripts/parse_lab_pdf.py FILE.pdf --probe` toont labo, datums, aantal rijen en afwijkende waarden. Referentie: `analyse20181005.pdf` levert **46 rijen, 4 buiten referentie** (Trombocyten L, eGFR CKD-EPI L, Kalium H, Hep.A positief). Een ander aantal betekent een layout die de parser niet kent, niet een PDF zonder data.
2. **De parser is layout-onafhankelijk; vertrouw dat pas na een probe.** Kolomgrenzen komen uit de kopregel van elke pagina (`Analyse`/`Bepaling`/`Parameter` + `Eenheid`/`Unit` + `Referentie`/`Ref.`), niet uit vaste x-constanten. Een nieuw labo heeft dus meestal géén codewijziging nodig. `--debug` print de gevonden ankers; alleen als die zichtbaar fout zijn (eenheid in de naamkolom, datums verkeerd) pas je `_bands()` aan. Faalt de kopdetectie volledig, dan zijn er 0 rijen — dat is een layoutprobleem, nooit een lege PDF: meld het en vraag Chris om een schermafbeelding van de tabelkop.
3. **Meerdere datumkolommen in één PDF = meerdere afnames.** Een evolution-rapport toont waarden naast elkaar; elke datumkolom wordt een aparte rij met zijn eigen `datum`. Nooit de kolommen samenvoegen tot één waarde.
4. **CSV bijwerken met `scripts/ingest_lab_pdfs.py DATA.csv PDF...`** (append, idempotent). Dedupe op `(datum, parameter, eenheid_norm, waarde_tekst, labo)`; een herdruk van hetzelfde verslag met een andere printdatum geeft dus geen dubbele rijen, een echte nieuwe meting wel. Het script normaliseert eenheden (`x 1.000/µL` en `x10^9/L` → `10^9/L`) zodat dezelfde parameter uit twee labo's één tijdreeks wordt. Exitcode 2 = een PDF leverde 0 rijen.
5. **Nota's genereren** volgens de vault-layout hieronder, met per afname het aantal afwijkende waarden en de delta t.o.v. de vorige afname.
6. **Naar de vault schrijven via je eigen inbox.** Je mag alleen `inbox/hermes/` schrijven. Zet de volledige inhoud onder `## Proposed content for `<doelpad>`` (laatste heading in de nota), commit de inbox-batch, en pas toe met `scripts/apply_proposed_notes.py <vault>` uit de `consolidate-vault`-skill.
7. **Index bijwerken**: één regel per nieuwe nota onder `## Labs` in de Sports & Health-subindex `memory/sports-health/index.md` (niet in `memory/index.md`), en de indexcheck (`check-index.sh <vault>` of `vault_health.py`) moet schoon zijn vóór je pusht.
8. **Behandeling en suppletie vastleggen** zodra Chris ze noemt: in `build_vault_notes.py` (`MEDICATIE`, `MED_CONTEXT`, `PARAM_CONTEXT`), dan regenereren. Nooit met de hand in de vault editen — de volgende run overschrijft het. Zie `references/medicatiecontext.md`.

### Droogloop bij een batch nieuwe PDF's

Bij meer dan één nieuwe PDF: eerst `--probe` over álle bestanden, dan een tabel (bestand, labo, datum, rijen, aantal afwijkend) plus de afwijkende waarden per afname aan Chris tonen, en pas schrijven nadat hij de datums en rijenaantallen heeft bevestigd. Eén tabel kost hem tien seconden en vangt een verschoven datum of een half geparseerde layout vóór die in de vault staat. Rijenaantal, datum en labo zijn de drie kolommen waar hij op controleert.

**Schrijf pas als alle batches binnen zijn.** Chris levert zijn archief in rondes van tien. De CSV mag per ronde groeien (idempotent, dus geen verlies), maar de nota's genereer je één keer na de laatste batch: elke ronde opnieuw 29 afname-nota's laten reviewen is dubbel werk, en een layout die pas in batch drie opduikt dwingt anders een volledige herbouw. Zeg dat ook zo — het is zijn vraag, niet jouw aarzeling.

### Volledige pijplijn (alle scripts staan in `scripts/`)

- `parse_lab_pdf.py FILE.pdf [--probe|--debug]` — één PDF, rijen naar stdout.
- `ingest_lab_pdfs.py DATA.csv PDF...` — parseert, normaliseert namen en eenheden, dedupliceert, schrijft de CSV. Exitcode 2 = een PDF gaf 0 rijen.
- `build_vault_notes.py DATA.csv OUTDIR` — genereert `overview.md`, `afnames/afname-YYYY-MM-DD.md` en `<groep>.md`.
- `stage_inbox_notes.py OUTDIR INBOX TARGETBASE` — zet alles om naar inbox-nota's met `## Proposed content for`.
- Toepassen: `apply_proposed_notes.py <vault> --glob 'labs/*.md'` — de standaard `*.md` kijkt maar één map diep en mist `inbox/hermes/labs/`.

## Vault-layout

Alles onder `memory/sports-health/labs/`, naast de bestaande Strava-jaarnota's.

| Pad | Inhoud |
|---|---|
| `labs/overview.md` | hub: laatste afname, alle afwijkende waarden, wat opvalt over de jaren, links |
| `labs/afnames/afname-YYYY-MM-DD.md` | één nota per bloedafname: volledige tabel, wat afwijkt, gesprekspunten voor de arts |
| `labs/<categorie>.md` (bv. `hematologie.md`, `nierfunctie.md`, `lipiden.md`) | tijdreeks per parameter + korte duiding + trend |
| `labs/data/lab_results.csv` | één gecombineerd bestand, alle jaren |

Per categorie spliten en niet één groot bestand: tientallen parameters × veel afnames in één nota is onleesbaar op een gsm.

### CSV-schema (`;`-gescheiden, UTF-8, long format)

```
datum;labo;aanvrager;labo_ref;categorie;subgroep;parameter;waarde_tekst;waarde;eenheid;
ref_min;ref_max;ref_tekst;vlag;buiten_ref;gecensureerd;bronbestand;eenheid_norm;parameter_norm
```

- `eenheid_norm` en `parameter_norm` zijn de canonieke waarden en samen de sleutel voor tijdreeksen; `eenheid` en `parameter` blijven de ruwe tekst uit de PDF.
- Tijdreeksen altijd op `(parameter_norm, eenheid_norm)`, nooit op de ruwe parameternaam alleen.
- Welke namen en eenheden aan elkaar gelijkgesteld worden (en vooral welke níet): `references/parameter-normalisatie.md`.

- `waarde_tekst` = exact wat er stond (`>60`, `5,25`, `Positief`); `waarde` = numeriek voor rekenwerk.
- `gecensureerd` = 1 bij `>`/`<`-waarden, zodat niemand `>60` als exacte 60 behandelt.
- `waarde_si` = de waarde omgerekend naar `eenheid_norm` (41 /µL → 0,041 10^9/L). Toon díe in reeksen, niet `waarde_tekst`, anders staat 5200 naast 5,9 in één kolom.
- `bronbestand` houdt elke rij traceerbaar naar de PDF.
- Puntkomma, niet komma: Excel in BE-NL opent dat met dubbelklik; komma breekt op de decimale komma.

### Parameterduiding

`references/parameter-duiding.md` bevat per parameter één beschrijvende regel (wat meet het). Gebruik die als basis voor de duiding in de notities en breid uit wanneer een nieuwe parameter opduikt — zo blijft de formulering consistent over de jaren.

## Pitfalls

- **`extract_text()` + splitsen op 2+ spaties levert 0 rijen.** pdfplumber voegt kolommen met enkele spaties samen, dus de tabel ziet er uitgelijnd uit maar is dat niet. Werk op `extract_words()` en x-coördinaten; dat is ook de enige manier die meerdere datumkolommen in één PDF aankan.
- **De waarde-band moet een bovengrens hebben.** Zonder `upper` in de vergelijking slokt de eerste waardekolom eenheid en referentie op en blijft er één rij over. De bovengrens is het eerstvolgende anker rechts (volgende datumkolom, anders eenheid, anders referentie).
- **Het scheidingsstreepje in `4,25 - 5,63` is geen afwijkingsvlag.** Een `-`/`+` telt alleen als vlag tussen de naam- en de waardekolom; anders wordt elke normale referentierange als afwijking gelezen.
- **De naamkolom eindigt vóór de eenheidskolom, niet vóór de eerste waardekolom.** Bij een evolution-rapport staat de eenheid links van de datums; wie op de eerste datumkolom afkadert, krijgt `Hemoglobine g/dL 13,0 - 17,0` als parameternaam.
- **Subcategorie-status lekt door over volgende rijen.** `Formule` / `Formule (absoluut)` (zelfde parameternaam, ander eenheid) plakt anders op elke volgende rij. Reset de subcategorie zodra een rij niet inspringt (naam x < 45 in deze template) — niet pas bij de volgende sectiekop.
- **Sectie-status moet over paginagrenzen heen leven.** Een vervolgblad herhaalt `LIPIDEN` niet; initialiseer `section`/`subcat` buiten de paginalus of alle rijen van blad 2 verliezen hun categorie.
- **Een numerieke-only filter gooit serologie weg.** `Positief`/`Negatief` zijn geldige resultaten; accepteer ze als tekstwaarde met `buiten_ref=1` en laat `waarde` leeg.
- **Voetnoten staan in de waarde-kolom, niet in de naamkolom** (`Streefwaarde bij jicht <6,0 mg/dL ...`). De regel "naam moet links van de naamkolom beginnen" vangt ze af; vertrouw niet op een keywordslijst alleen.
- **Dubbele parameternamen zijn normaal** (lymfocyten in `%` én `/µL`). Sleutel tijdreeksen op `(parameter, eenheid)`, nooit op parameternaam alleen, of je middel twee reeksen door elkaar.
- **De vlagrichting moet uit de referentievorm komen.** Bij `≥90` is 69 LAAG. Wie alleen `buiten_ref` zet en de vlag op `H` default, merkt elke eGFR als "hoog" — precies omgekeerd. Leid `L`/`H` af uit respectievelijk de onder- en bovengrens.
- **`milj./µL` en `x10*6/µL` zijn 10^12/L**, niet 10^6/L; `/µL` en `/mm3` zijn 10^6/L. Zonder canonieke eenheid plus factor staat 5200 /µL naast 5,9 10^9/L.
- **Jessa-layouts wijken op vier punten af**: geen kolomkop (ankers afleiden uit de cijferkolommen), decimale punt i.p.v. komma, vlag `*` tussen naam en waarde of aan het cijfer geplakt (`*11.4`), en een validatieletter `A`/`C`/`V` ná de referentie (`12.6-17.4 A`) die er eerst af moet. Een vlag `*` betekent "niet geaccrediteerd", niet "afwijkend" — laat de range beslissen.
- **Dedupe moet verrijken, niet weggooien.** Twee exports van één staalname (Jessa levert soms twee templates) hebben hetzelfde resultaat, maar het ene bevat de referentie en het andere niet. Een duplicaat met meer informatie vult de bestaande rij aan.
- **Wikilinks op volledig vaultpad** (`[[sports-health/labs/overview]]`): `check_links.py` rekent vanaf de vaultroot en keurt relatieve links af. In een tabel `\|` vermijden — de checker leest dat als deel van de link; gebruik een lijst met `[[pad|label]]`.
- **Labodetectie matcht de tabelkop zelf.** Een patroon op `analys|lab|klinisch` vindt ook `Analyse Eenheid Referentie` en levert dat als labonaam op. Sluit elke regel met twee of meer kopwoorden (`NAME_HDR`/`UNIT_HDR`/`REF_HDR`) uit vóór je kiest, anders heet het labo naar zijn eigen kolomkoppen.
- **Een parameter die in één afname ontbreekt is meestal een kleiner panel, geen parsefout.** Grep de PDF-tekst (`extract_text()` → regels met de parameternaam) vóór je de parser aanpast. Dekt het panel de parameter echt niet, dan is er niets te repareren; staat hij er wél, dan is het een layoutprobleem.
- **Andere meting ≠ zelfde meting onder een andere naam.** `LDL-cholesterol gemeten` naast `LDL-cholesterol berekend`, `Glucose niet nuchter` naast `Glucose nuchter`, `HDL` naast `Non-HDL`, `MCH` naast `MCHC`: die houden een eigen reeks. Alleen echte synoniemen (zelfde grootheid, zelfde eenheid) worden samengevoegd — zie `references/parameter-normalisatie.md`.
- **Een knik in een reeks is vaker een behandeling dan een trend.** Cholesterol 207 → 104 in zeven maanden is geen levensstijlverandering maar een behandeleffect. Vraag het na bij Chris vóór je een reeks karakteriseert, en zet de gevonden verklaring als grens in de nota. Zonder die vraag lees je een geslaagde behandeling als een raadsel of, erger, als meetfout.
- **Een vaste referentieondergrens maakt een reeks structureel "laag".** `eGFR (CKD-EPI)` met `≥90` kleurt elke waarde van 60–82 rood, ook als die jaren stabiel is; de referentie is niet leeftijdsgecorrigeerd. Zet die uitleg in de nota, anders leest een stabiele reeks als een dalende lijn. Zelfde patroon bij elke ouderdomsafhankelijke parameter.

## Verificatie

- **Wijzig je de parser, test dan tegen een synthetische PDF van een ánder labo**: `scripts/make_layout_fixture.py OUT.pdf` bouwt een rapport met andere kolomposities, andere kopwoorden en twee datumkolommen. Plus het referentiebestand (46 rijen, 4 buiten referentie). Wie alleen tegen CMA test, merkt een regressie in de multi-datum- of naamkolomlogica niet.
- Rijenaantal en 3 spot-checks tegen de PDF, elke keer dat een layout nieuw is.
- CSV: `python3 -c` met `csv.DictReader` — aantal rijen, aantal unieke `(datum)` waarden, en 0 duplicaten op `(datum,parameter_norm,eenheid_norm,waarde_tekst,labo)` na een tweede run.
- Vóór de push: de indexcheck moet `0 dead links, 0 unindexed` geven; `memory/sports-health/index.md` krijgt één regel per nieuwe nota.
