# Medicatie en suppletie als labocontext

Een laboreeks is pas leesbaar als je weet wat Chris slikt. Dit bestand is de koppeling tussen wat hij opgeeft en welke parameters daardoor verschoven kunnen zijn — context bij de meting, nooit een oordeel over de behandeling.

## Vaste regels

- **Noteer wat hij zegt, letterlijk, inclusief dosis en frequentie.** Ook een onwaarschijnlijke dosis overnemen met de toevoeging "zoals opgegeven" en hem één keer laten checken — stilzwijgend corrigeren verbergt een typefout die de interpretatie stuurt.
- **Nooit starten/stoppen/aanpassen adviseren, ook niet impliciet.** De formulering is: "dit kan de meting beïnvloeden, bespreek het met je arts".
- **Nooit een productnaam invullen die hij niet noemde.** "Lipidenverlagende medicatie" tot hij het product zegt; daarna het product, niet de werkzame stof die je vermoedt.
- **Een behandeling splitst de reeks.** Waarden van vóór de start zijn niet vergelijkbaar met die erna; zet de startdatum (of het interval tussen twee afnames) als grens in de nota en in de gebeurtenissenlijst van de hub.
- **Een historische afwijking wordt niet "opgelost" door huidige medicatie.** Staan de leverenzym-pieken van vóór de start van de statine, zeg dat expliciet; anders leest het later als een verklaard probleem.

## Impacttabel

| Medicatie / supplement | Beïnvloedt | Waarom het uitmaakt |
|---|---|---|
| Creatine | creatinine → eGFR (MDRD, CKD-EPI, EKFC) | Verhoogt serumcreatinine zonder dat de nierfunctie verandert; de eGFR-schatting valt dan te laag uit. De belangrijkste valkuil in deze dataset. |
| Ezetimibe / atorvastatine | cholesterol totaal, LDL, non-HDL, ratio; ALT/AST; CK | Lipiden dalen door de behandeling — een knik is een behandeleffect, geen trendbreuk. Leverenzymen en CK kunnen licht stijgen. |
| Acetylsalicylzuur (ASAFLOW) | trombocytenfunctie, niet de telling | Verklaart geen laag trombocytenaantal, wél bloedingsneiging; relevant bij combinatie met een lage telling. |
| IJzer (wekelijks) | ferritine, ijzersaturatie, hemoglobine | Een "laag-normale" ferritine leest anders onder suppletie dan zonder. |
| Vitamine D | 25-OH-vitamine D | Direct effect; een voldoende waarde bewijst geen endogene status. |
| Omega-3 | triglyceriden | Kan triglyceriden licht verlagen; noem het bij die reeks. |
| Magnesium | serummagnesium | Wordt zelden mee bepaald; geen routine-impact op het standaardpanel. |

## Waar het in de vault landt

- `labs/overview.md` — sectie **Medicatie en supplementen** met de volledige lijst (wat, frequentie, soort) en de opgegeven datum, plus **Gebeurtenissen** met de startmomenten die een reeks verklaren.
- `labs/<groep>.md` — per betrokken parameter een regel `> **Medicatiecontext:** …` direct onder de trendlijn, zodat de reeks niet los van de behandeling gelezen wordt.
- `labs/afnames/…` — geen medicatielijst per afname; die staat één keer in de hub en is daar gedateerd.

## Genereren

`scripts/build_vault_notes.py` bevat `MEDICATIE` (de lijst), `MED_CONTEXT` (welke parameters een behandeleffect kennen, met startgrens) en `PARAM_CONTEXT` (per parameter de contextregel). Nieuwe medicatie of een nieuw supplement: eerst daar bijwerken, dan de nota's regenereren — niet met de hand in de vault editen, want de volgende run overschrijft het.
