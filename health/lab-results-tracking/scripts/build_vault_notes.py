#!/usr/bin/env python3
"""Bouw de vault-nota's uit lab_results.csv.

    python3 build_vault_notes.py DATA.csv OUTDIR

Schrijft: overview.md, afnames/afname-YYYY-MM-DD.md, <groep>.md.
Alle tekst in het Nederlands; duiding is beschrijvend, nooit een diagnose.
"""
from __future__ import annotations

import collections
import csv
import os
import re
import sys

# --- parameter -> rapportgroep ---------------------------------------------
GROUP_MAP = {
    "hematologie": [
        "Hemoglobine", "Hematocriet", "Erytrocyten", "MCV", "MCH", "MCHC", "RDW",
        "Leukocyten", "Neutrofiele segmenten", "Eosinofielen", "Basofielen", "Lymfocyten",
        "Monocyten", "Immature granulocyten", "Trombocyten", "MPV", "PDW",
        "Platelet large cell ratio", "Bezinking na 1 uur", "Reticulocyten",
        "Abs.aantal reticulocyten", "Ferritine", "Vitamine B12", "Foliumzuur",
        "IJzer", "Transferrine", "IJzersaturatie",
    ],
    "nierfunctie": ["Creatinine", "eGFR (MDRD)", "eGFR (CKD-EPI)", "Ureum", "Urinezuur",
                    "Fibrosis-4 index"],
    "elektrolyten": ["Natrium", "Kalium", "Chloride", "Calcium", "Bicarbonaat", "Anion gap"],
    "lipiden": ["Cholesterol totaal", "HDL-cholesterol", "LDL-cholesterol berekend",
                "LDL-cholesterol gemeten", "Non-HDL-cholesterol",
                "Ratio tot.chol./HDL-chol.", "Triglyceriden", "Lipoproteïne (a)"],
    "lever-en-pancreas": ["GOT (AST)", "GPT (ALT)", "Gamma-GT", "Alkalische fosfatase",
                          "LDH", "Bilirubine totaal", "Bilirubine direct",
                          "Bilirubine indirect", "Totaal eiwit", "Albumine",
                          "Amylase", "Lipase", "CK", "CK-MB"],
    "metabolisme": ["Hemoglobine A1c (NGSP)", "Hemoglobine A1c (IFCC)", "Glucose nuchter",
                    "Glucose", "Glucose niet nuchter"],
    "schildklier": ["TSH", "FT4", "FT3", "Thyroïd peroxidase AL"],
    "ontsteking-immuniteit": ["CRP", "25-OH-vitamine D", "NT-proBNP", "Troponine-T hs",
                              "IgE", "Dermat. pteronyssinus", "Mengsel bomen tx5",
                              "Mengsel epitheel ex1", "Mengsel grassen gx3",
                              "Mengsel kruiden wx5", "Mengsel schimmels mx1",
                              "Borrelia burg. IgG", "Borrelia burg. IgM",
                              "Borr. Western Blot IgG°", "Borr. Western Blot IgM°",
                              "Hep.A totaal (IgM+IgG)", "SARS-CoV-2 AL (Roche)",
                              "SARS-CoV-2-S AL (Roche)", "Malaria antigeen", "Bloedparasieten"],
    "tumormerkers": ["Prostaat specifiek antigeen (PSA)", "Vrij PSA", "Ratio vrij/tot. PSA"],
    "overig": ["Testosteron"],
}
PARAM_GROUP = {p: g for g, ps in GROUP_MAP.items() for p in ps}

GROUP_TITEL = {
    "hematologie": "Hematologie — bloedbeeld en ijzer",
    "nierfunctie": "Nierfunctie",
    "elektrolyten": "Elektrolyten",
    "lipiden": "Lipiden",
    "lever-en-pancreas": "Lever, gal en pancreas",
    "metabolisme": "Koolhydratenmetabolisme",
    "schildklier": "Schildklier",
    "ontsteking-immuniteit": "Ontsteking, vitaminen en immuniteit",
    "tumormerkers": "Tumormerkers",
    "overig": "Overige bepalingen",
}

DUIDING = {
    "Hemoglobine": "Zuurstofdragend eiwit in de rode bloedcel; bepaalt het zuurstoftransport.",
    "Hematocriet": "Aandeel van de rode bloedcellen in het totale bloedvolume.",
    "Erytrocyten": "Aantal rode bloedcellen.",
    "MCV": "Gemiddeld volume van een rode bloedcel (grootte).",
    "MCH": "Gemiddelde hoeveelheid hemoglobine per rode bloedcel.",
    "MCHC": "Gemiddelde hemoglobineconcentratie in de rode bloedcel.",
    "RDW": "Spreiding in grootte van de rode bloedcellen.",
    "Leukocyten": "Totaal aantal witte bloedcellen (afweer).",
    "Neutrofiele segmenten": "Meest voorkomende subtype witte bloedcel; `%` is relatief, `10^9/L` absoluut.",
    "Eosinofielen": "Witte bloedcel betrokken bij allergie en parasitair werk; `%` relatief, `10^9/L` absoluut.",
    "Basofielen": "Zeldzaamste subtype witte bloedcel; `%` relatief, `10^9/L` absoluut.",
    "Lymfocyten": "Witte bloedcel van het afweersysteem; `%` relatief, `10^9/L` absoluut.",
    "Monocyten": "Witte bloedcel die opruimt en presenteert aan het afweersysteem; `%` relatief, `10^9/L` absoluut.",
    "Immature granulocyten": "Jonge, nog niet rijpe granulocyten; stijgt bij actieve ontsteking of beenmergactiviteit.",
    "Trombocyten": "Bloedplaatjes, betrokken bij de bloedstolling.",
    "MPV": "Gemiddeld volume van de bloedplaatjes.",
    "PDW": "Spreiding in grootte van de bloedplaatjes.",
    "Platelet large cell ratio": "Aandeel grote bloedplaatjes.",
    "Bezinking na 1 uur": "Bezinksnelheid van rode bloedcellen; algemene maat voor ontstekingsactiviteit.",
    "Reticulocyten": "Jonge rode bloedcellen; maat voor de aanmaak in het beenmerg.",
    "Abs.aantal reticulocyten": "Absolute telling van de jonge rode bloedcellen.",
    "Ferritine": "Maat voor de ijzervoorraad; stijgt ook bij ontsteking.",
    "Vitamine B12": "Nodig voor de aanmaak van rode bloedcellen en de zenuwfunctie.",
    "Foliumzuur": "Nodig voor de aanmaak van rode bloedcellen.",
    "IJzer": "Vrij ijzer in het serum; samen met ferritine en transferrine te lezen.",
    "Transferrine": "IJzertransporteiwit in het bloed.",
    "IJzersaturatie": "Percentage van het transferrine dat ijzer draagt.",
    "Creatinine": "Afbraakproduct van de spierstofwisseling dat door de nieren wordt uitgefilterd.",
    "eGFR (MDRD)": "Geschatte nierfiltratiesnelheid (oudere rekenformule).",
    "eGFR (CKD-EPI)": "Geschatte nierfiltratiesnelheid (nauwkeurigere rekenformule).",
    "eGFR (EKFC)": "Geschatte nierfiltratiesnelheid volgens de EKFC-formule.",
    "Ureum": "Stikstofafval uit de eiwitstofwisseling.",
    "Urinezuur": "Eindproduct van de purinestofwisseling; het labo vermeldt een aparte streefwaarde bij jicht.",
    "Fibrosis-4 index": "Rekensom uit leeftijd en leverenzymen als indicatie voor leverfibrose.",
    "Natrium": "Bepaalt mee de vochtbalans en de osmolariteit.",
    "Kalium": "Elektrolyt dat de zenuw- en spierfunctie en het hartritme beïnvloedt.",
    "Chloride": "Bepaalt mee de vochtbalans en de zuur-basebalans.",
    "Calcium": "Botstof en signaalstof voor spier en zenuw.",
    "Bicarbonaat": "Buffer van het zuur-base-evenwicht.",
    "Anion gap": "Rekensom die wijst op ongemeten zuren in het bloed.",
    "Cholesterol totaal": "Som van de cholesterolfracties in het bloed.",
    "HDL-cholesterol": "De transporteur die cholesterol naar de lever terugvoert.",
    "LDL-cholesterol berekend": "Via de Friedewald-formule afgeleid uit de andere lipiden, niet rechtstreeks gemeten.",
    "LDL-cholesterol gemeten": "Rechtstreeks gemeten LDL, niet afgeleid.",
    "Non-HDL-cholesterol": "Totaal cholesterol min HDL; het labo geeft aparte streefwaarden per risicogroep.",
    "Ratio tot.chol./HDL-chol.": "Totaal cholesterol gedeeld door HDL.",
    "Triglyceriden": "Vervoervorm van vet in het bloed.",
    "Lipoproteïne (a)": "Erfelijk bepaalde lipidefactor; eenmalig meten volstaat meestal.",
    "GOT (AST)": "Leverenzym, ook aanwezig in spier.",
    "GPT (ALT)": "Leverenzym; lever-specifieker dan GOT.",
    "Gamma-GT": "Leverenzym dat ook reageert op alcohol en medicatie.",
    "Alkalische fosfatase": "Enzym uit lever, galwegen en bot.",
    "LDH": "Enzym dat vrijkomt bij weefselafbraak; aspecifiek.",
    "Bilirubine totaal": "Afbraakproduct van hemoglobine dat de lever verwerkt.",
    "Bilirubine direct": "Het al in de lever verwerkte deel van bilirubine.",
    "Bilirubine indirect": "Het nog niet verwerkte deel van bilirubine.",
    "Totaal eiwit": "Som van alle eiwitten in het serum.",
    "Albumine": "Belangrijkste bloedeiwit; bepaalt mee de vochtbalans.",
    "Amylase": "Spijsverteringsenzym uit de pancreas en de speekselklieren.",
    "Lipase": "Pancreasenzym; specifieker dan amylase.",
    "CK": "Spierenzym dat vrijkomt bij spierbelasting of spierschade.",
    "CK-MB": "Hartspierfractie van CK.",
    "Hemoglobine A1c (NGSP)": "Gemiddelde bloedsuiker over twee tot drie maanden, in %.",
    "Hemoglobine A1c (IFCC)": "Dezelfde grootheid als NGSP, uitgedrukt in mmol/mol.",
    "Glucose nuchter": "Bloedsuiker na minstens acht uur vasten.",
    "Glucose": "Bloedsuiker; het labo vermeldt niet altijd of er gevast werd.",
    "Glucose niet nuchter": "Bloedsuiker zonder dat er gevast werd.",
    "TSH": "Schildklierstimulerend hormoon uit de hypofyse; stuurt de schildklier aan.",
    "FT4": "Vrij schildklierhormoon T4.",
    "FT3": "Vrij schildklierhormoon T3.",
    "Thyroïd peroxidase AL": "Antistoffen tegen schildklierperoxidase; wijst op auto-immuunactiviteit tegen de schildklier.",
    "CRP": "Eiwit dat snel stijgt bij acute ontsteking.",
    "25-OH-vitamine D": "Vitamine D-status; het labo vermeldt zelf de grenzen voor deficiënt, insufficiënt en toxisch.",
    "NT-proBNP": "Hormoonfragment dat vrijkomt bij belasting van het hart.",
    "Troponine-T hs": "Hartspiereiwit; een hoge-sensitiviteitstest voor hartspierschade.",
    "IgE": "Totaal allergie-antistof in het bloed.",
    "Prostaat specifiek antigeen (PSA)": "Eiwit uit de prostaat; stijgt bij prostaatvergroting, ontsteking of maligniteit.",
    "Vrij PSA": "Het niet-gebonden deel van PSA.",
    "Ratio vrij/tot. PSA": "Aandeel vrij PSA in het totale PSA.",
    "Testosteron": "Mannelijk geslachtshormoon.",
    "Hep.A totaal (IgM+IgG)": "Antistoffen tegen hepatitis A; positief betekent doorgemaakte infectie of vaccinatie.",
    "Malaria antigeen": "Antigeentest op malariaparasieten.",
    "Bloedparasieten": "Microscopisch onderzoek van het bloed op parasieten.",
    "SARS-CoV-2 AL (Roche)": "Antistoffen tegen SARS-CoV-2 (totaal).",
    "SARS-CoV-2-S AL (Roche)": "Antistoffen tegen het spike-eiwit van SARS-CoV-2.",
    "Borrelia burg. IgG": "Antistoffen (IgG) tegen de ziekte van Lyme-bacterie.",
    "Borrelia burg. IgM": "Antistoffen (IgM) tegen de ziekte van Lyme-bacterie.",
}

VLAG_TEKST = {"H": "hoog", "L": "laag", "N": "normaal", "": "—"}

# Gebeurtenissen die een reeks verklaren. Zonder deze context leest een scherpe
# knik als een spontane verandering of als meetfout.
# Medicatie en supplementen zoals Chris ze opgaf (2026-11-27). Alleen context bij
# de meting — nooit een oordeel over de behandeling zelf.
MEDICATIE = [
    ("Ezetimibe/atorvastatine EG 10/20 mg", "dagelijks", "lipidenverlager"),
    ("ASAFLOW 80 mg (acetylsalicylzuur)", "dagelijks", "bloedverdunner"),
    ("Magnesium 500 mg", "dagelijks", "supplement"),
    ("Omega-3", "dagelijks", "supplement"),
    ("Creatine 3 mg (zoals opgegeven)", "dagelijks", "supplement"),
    ("Vitamine D", "dagelijks", "supplement"),
    ("IJzer", "wekelijks", "supplement"),
]

# Parameters waar een van bovenstaande de meting kan beïnvloeden. Dit is
# farmacologische context, geen advies: het hoort in het gesprek met de arts.
PARAM_CONTEXT = {
    "Creatinine": "Creatine-suppletie kan het serumcreatinine licht verhogen zonder dat de nierfunctie verandert. Omdat eGFR uit creatinine wordt berekend, kan de schatting daardoor te laag uitvallen — een gesprekspunt bij je arts, geen conclusie.",
    "eGFR (CKD-EPI)": "Deze schatting volgt uit creatinine; creatine-suppletie kan creatinine licht verhogen en de schatting dus drukken. Bespreek dit met je arts.",
    "eGFR (MDRD)": "Deze schatting volgt uit creatinine; creatine-suppletie kan creatinine licht verhogen en de schatting dus drukken. Bespreek dit met je arts.",
    "eGFR (EKFC)": "Deze schatting volgt uit creatinine; creatine-suppletie kan creatinine licht verhogen en de schatting dus drukken. Bespreek dit met je arts.",
    "GPT (ALT)": "Statines kunnen leverenzymen licht verhogen. De verhogingen in 2008–2012 dateren van vóór de huidige medicatie en vallen dus niet onder die verklaring.",
    "GOT (AST)": "Statines kunnen leverenzymen licht verhogen. De verhogingen in 2008–2012 dateren van vóór de huidige medicatie.",
    "CK": "Zowel statines als zware spierbelasting kunnen CK verhogen.",
    "Triglyceriden": "Omega-3 kan triglyceriden licht verlagen; houd daar rekening mee bij het lezen van deze reeks.",
    "25-OH-vitamine D": "Vitamine D-suppletie beïnvloedt deze waarde rechtstreeks.",
    "Ferritine": "Wekelijkse ijzersuppletie beïnvloedt ferritine en ijzersaturatie; lees de reeks in dat licht.",
    "IJzer": "Wekelijkse ijzersuppletie beïnvloedt deze waarde.",
    "IJzersaturatie": "Wekelijkse ijzersuppletie beïnvloedt deze waarde.",
}

MED_CONTEXT = {
    "params": {"Cholesterol totaal", "LDL-cholesterol berekend", "LDL-cholesterol gemeten",
               "Non-HDL-cholesterol", "Ratio tot.chol./HDL-chol."},
    "sinds": "2026-01",
    "tekst": ("Sinds de afname van 2026-01-13 onder ezetimibe/atorvastatine 10/20 mg "
              "(dagelijks, gestart tussen 2025-06-06 en 2026-01-13). De daling van cholesterol, "
              "LDL en Non-HDL sinds dan is het gemeten effect van die behandeling, "
              "geen spontane verandering. Waarden van vóór 2026 zijn dus niet "
              "vergelijkbaar met die erna."),
}


def vlag_tekst(r):
    """Bij een tekstresultaat is 'hoog' onzin: een positieve serologie is afwijkend."""
    if r["waarde"] in ("", None) and r["vlag"] == "H":
        return "afwijkend (positief)"
    return VLAG_TEKST.get(r["vlag"], "")


def disp(txt):
    """Toon 4.92 als 4,92 (Jessa gebruikt een punt, CMA een komma)."""
    if txt and "," not in txt:
        try:
            float(txt)
            return txt.replace(".", ",")
        except ValueError:
            return txt
    return txt


def nl(v, dec=2):
    if v in ("", None):
        return "—"
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    s = f"{f:.{dec}f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def trend_label(points):
    """points = [(datum, waarde_float, buiten_ref)] op datum gesorteerd."""
    vals = [p[1] for p in points if p[1] is not None]
    if len(vals) < 3:
        return "te weinig metingen voor een trend"
    last3 = vals[-3:]
    if last3[0] < last3[1] < last3[2]:
        return "stijgend"
    if last3[0] > last3[1] > last3[2]:
        return "dalend"
    gem = sum(last3) / 3
    if gem and (max(last3) - min(last3)) / gem <= 0.10:
        return "stabiel"
    return "schommelend"


def ref_disp(txt):
    """23.0 - 31.0 -> 23,0 - 31,0 (Jessa schrijft referenties met punten)."""
    return re.sub(r"(\d)\.(\d)", r"\1,\2", txt or "")


def load(path):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    for r in rows:
        r["_v"] = None if r["waarde_si"] in ("", None) else float(r["waarde_si"])
        r["_b"] = r["buiten_ref"] == "1"
        # Is de waarde omgerekend naar de canonieke eenheid (41/µL -> 0,041
        # 10^9/L)? Dan de omgerekende waarde tonen, anders de ruwe labotekst.
        ruw = None
        try:
            ruw = float(r["waarde"])
        except (TypeError, ValueError):
            pass
        r["_disp"] = (disp(nl(r["waarde_si"], 4)) if ruw is not None and r["_v"] is not None
                      and abs(r["_v"] - ruw) > 1e-9 else disp(r["waarde_tekst"]))
    rows.sort(key=lambda r: r["datum"])
    return rows


def main(csv_path, outdir):
    rows = load(csv_path)
    by_param = collections.defaultdict(list)
    by_date = collections.defaultdict(list)
    for r in rows:
        by_param[r["parameter_norm"]].append(r)
        by_date[r["datum"]].append(r)

    dates = sorted(by_date)
    os.makedirs(os.path.join(outdir, "afnames"), exist_ok=True)

    # ---- per afname ----
    for i, d in enumerate(dates):
        sel = by_date[d]
        labs = sorted({r["labo"] for r in sel})
        bron = sorted({r["bronbestand"] for r in sel})
        afw = [r for r in sel if r["_b"]]
        vorige = dates[i - 1] if i else None

        L = [f"---", f"datum: {d}", "type: labo-afname", "---", "",
             f"# Bloedafname {d}", "",
             f"- **Laboratorium:** {', '.join(labs)}",
             f"- **Bepalingen:** {len(sel)} parameters, waarvan {len(afw)} buiten de referentie",
             f"- **Bron:** {', '.join(bron)}"]
        if vorige:
            L.append(f"- **Vorige afname:** [[sports-health/labs/afnames/afname-{vorige}]]")
        L += ["", "## Uitslagen", "", "| Parameter | Waarde | Eenheid | Referentie | Status |",
              "|---|---|---|---|---|"]
        for r in sorted(sel, key=lambda r: (r["categorie"] or "", r["parameter_norm"])):
            L.append(f"| {r['parameter_norm']} | {disp(r['waarde_tekst'])} | {r['eenheid']} | "
                     f"{ref_disp(r['ref_tekst']) or '—'} | {vlag_tekst(r)} |")
        if afw:
            L += ["", "## Buiten de referentie", ""]
            for r in afw:
                L.append(f"- **{r['parameter_norm']}** {disp(r['waarde_tekst'])} {r['eenheid']} "
                         f"(ref {ref_disp(r['ref_tekst'])}) — {vlag_tekst(r)}")
        if vorige:
            vor = {r["parameter_norm"] + r["eenheid_norm"]: r for r in by_date[vorige]}
            deltas = []
            for r in sel:
                k = r["parameter_norm"] + r["eenheid_norm"]
                if k in vor and r["_v"] is not None and vor[k]["_v"] is not None:
                    dv = r["_v"] - vor[k]["_v"]
                    if abs(dv) > 1e-9:
                        deltas.append((abs(dv / (vor[k]["_v"] or 1)), r["parameter_norm"],
                                       vor[k]["waarde_tekst"], r["waarde_tekst"]))
            if deltas:
                deltas.sort(reverse=True)
                L += ["", f"## Grootste verschillen t.o.v. {vorige}", ""]
                for _rel, p, oud, nieuw in deltas[:6]:
                    L.append(f"- {p}: {oud} → {nieuw}")
        L += ["", "---", "[[sports-health/labs/overview|← overzicht]]"]
        write(os.path.join(outdir, "afnames", f"afname-{d}.md"), L)

    # ---- per groep ----
    groepen = collections.defaultdict(list)
    for p in by_param:
        groepen[PARAM_GROUP.get(p, "overig")].append(p)

    for g, params in sorted(groepen.items()):
        L = ["---", f"groep: {g}", "type: labo-tijdreeks", "---", "",
             f"# {GROUP_TITEL.get(g, g)}", "",
             "Tijdreeksen uit alle bloedafnames. Duiding is beschrijvend; een afwijkende "
             "waarde is een observatie, geen diagnose.", ""]
        for p in sorted(params):
            # Splitsen per eenheid: 'Lymfocyten %' en 'Lymfocyten 10^9/L' zijn twee
            # reeksen. Samenvoegen geeft onzin ("1,0 / 41") en een gemengde referentie.
            per_eenheid = collections.defaultdict(list)
            for r in by_param[p]:
                per_eenheid[r["eenheid_norm"]].append(r)
            for eenheid, pts in sorted(per_eenheid.items()):
                pts.sort(key=lambda r: r["datum"])
                # Referentie hoort bij de eenheid van het labo dat ze meegaf.
                met_ref = [r for r in pts if r["ref_tekst"]]
                ref = "—"
                if met_ref:
                    laatste_ref = met_ref[-1]
                    ref = ref_disp(f"{laatste_ref['ref_tekst']} {laatste_ref['eenheid']}".strip())
                titel = p if len(per_eenheid) == 1 else f"{p} — {eenheid or 'zonder eenheid'}"
                L += [f"## {titel}", ""]
                if DUIDING.get(p):
                    L += [f"*{DUIDING[p]}*", ""]
                per_jaar = collections.OrderedDict()
                for r in pts:
                    per_jaar.setdefault(r["datum"][:4], []).append(r)
                stukken = []
                for jaar, rs in per_jaar.items():
                    vals = [r["_disp"] + ("*" if r["_b"] else "") for r in rs]
                    stukken.append(f"**{jaar}** " + " / ".join(vals))
                L += [" · ".join(stukken), ""]
                L += [f"Referentie: {ref} · Eenheid: {eenheid or '—'}", ""]
                tl = trend_label([(r["datum"], r["_v"], r["_b"]) for r in pts])
                laatste = pts[-1]
                status = vlag_tekst(laatste)
                L += [f"**Trend:** {tl} · laatste waarde {laatste['_disp']} "
                      f"({laatste['datum']}, {status})", ""]
                if p in MED_CONTEXT["params"]:
                    L += [f"> **Context:** {MED_CONTEXT['tekst']}", ""]
                if p in PARAM_CONTEXT:
                    L += [f"> **Medicatiecontext:** {PARAM_CONTEXT[p]}", ""]
        L += ["---", "[[sports-health/labs/overview|← overzicht]]"]
        write(os.path.join(outdir, f"{g}.md"), L)

    # ---- hub ----
    laatste_datum = dates[-1]
    L = ["---", "type: labo-overzicht", "---", "", "# Bloedanalyses — overzicht", "",
         f"{len(dates)} afnames tussen **{dates[0]}** en **{laatste_datum}**, "
         f"{len(rows)} meetwaarden over {len(by_param)} parameters. "
         "Ruwe data: `data/lab_results.csv`.", "",
         "## Afnames", ""]
    for d in reversed(dates):
        sel = by_date[d]
        n_afw = sum(1 for r in sel if r["_b"])
        labs = ", ".join(sorted({r["labo"].split("(")[0].strip() for r in sel}))
        L.append(f"- [[sports-health/labs/afnames/afname-{d}|{d}]] — {labs} · "
                 f"{len(sel)} bepalingen, {n_afw} buiten referentie")

    # aandachtspunten: >=2x buiten ref, en in de laatste 5 afnames nog eens
    L += ["", "## Aandachtspunten", "",
          "*Interpretatie, geen diagnose. Dit is de lijst om met je arts te bespreken.*", ""]
    # Ranken op recentie, niet op aantal: twee afwijkingen waarvan één recent
    # zeggen meer dan tien afwijkingen uit 2012. eGFR staat niet in de lijst maar
    # in de vaste kanttekeningen (vaste referentie >=90).
    STRUCTUREEL = {"eGFR (CKD-EPI)", "eGFR (MDRD)", "eGFR (EKFC)"}
    grens = str(int(laatste_datum[:4]) - 5)
    ranking = []
    for p, pts in by_param.items():
        if len(pts) < 4 or p in STRUCTUREEL:
            continue
        afw = [r for r in pts if r["_b"]]
        if len(afw) < 2:
            continue
        recent = [r for r in afw if r["datum"][:4] >= grens]
        if not recent:
            continue
        ranking.append(((len(recent), len(afw)), p, pts, afw))
    for _n, p, pts, afw in sorted(ranking, key=lambda t: t[0], reverse=True)[:10]:
        afw_txt = ", ".join(f"{r['datum']} = {disp(r['waarde_tekst'])}" for r in afw)
        extra = ""
        if p in MED_CONTEXT["params"]:
            laatste_waarde = pts[-1]["waarde_tekst"]
            extra = (f". **Sinds {MED_CONTEXT['sinds']} onder medicatie**; de recente "
                     f"waarde ({disp(laatste_waarde)}) ligt binnen de referentie")
        L.append(f"- **{p}** — {len(afw)} van {len(pts)} metingen buiten de referentie "
                 f"({afw_txt}){extra}")
    L += ["", "## Medicatie en supplementen", "",
          "*Zoals Chris ze opgaf op 2026-11-27. Alleen context bij de metingen — "
          "geen beoordeling van de behandeling.*", "",
          "| Wat | Frequentie | Soort |", "|---|---|---|"]
    for naam, freq, soort in MEDICATIE:
        L.append(f"| {naam} | {freq} | {soort} |")
    L += ["", "Parameters waar deze lijst de meting kan beïnvloeden, hebben in hun "
          "categorienota een regel **Medicatiecontext** staan.", "",
          "## Gebeurtenissen", "",
          "- **Ezetimibe/atorvastatine 10/20 mg** — dagelijks, gestart tussen 2025-06-06 en 2026-01-13. "
          "Verklaart de daling van cholesterol (207 → 104), "
          "LDL (127 → 42) en Non-HDL (157 → 63). Vóór 2026 en erna zijn twee verschillende "
          "regimes, niet één trend.", "",
          "## Vaste kanttekeningen", "",
          "- **eGFR (CKD-EPI)** heeft een vaste referentie `≥90`. Bij gezonde volwassenen "
          "daalt de filtratie met de leeftijd, dus waarden tussen 60 en 90 kleuren altijd "
          "laag. Lees die reeks niet als een dalende lijn zonder de leeftijd mee te nemen.",
          "- **LDL berekend vs. gemeten** zijn twee verschillende metingen; ze staan apart.",
          "- **Referenties zijn labo-specifiek.** Jessa hanteert voor kalium `3,50–4,50` "
          "waar het CMA `3,50–5,10` gebruikt. \"Buiten de referentie\" geldt dus altijd "
          "t.o.v. het labo van díe afname, niet t.o.v. één vaste norm.",
          "- **`*` achter een waarde** = buiten de referentie. In de CSV: kolom `vlag`.",
          "", "## Parameters per groep", ""]
    for g in sorted(groepen):
        L.append(f"- [[sports-health/labs/{g}|{GROUP_TITEL.get(g, g)}]] — {len(groepen[g])} parameters")
    L += ["", "## Toevoegen van een nieuwe afname", "",
          "Sleep de PDF('s) in de chat bij Coach en zeg \"verwerk nieuwe labo's\". "
          "De parser vult `data/lab_results.csv` aan (idempotent) en regenereert deze "
          "nota's. De PDF's zelf worden niet in de vault bewaard: alleen de "
          "geëxtraheerde waarden en de bestandsnaam in de kolom `bronbestand`.",
          "",
          "## Herkomst", "",
          "Elke rij verwijst via `bronbestand` naar het PDF-bestand waaruit ze komt, "
          "zodat een waarde altijd naar het originele laboverslag te herleiden is. "
          "De PDF's staan niet in deze vault."]
    write(os.path.join(outdir, "overview.md"), L)
    print(f"{len(dates)} afnames, {len(by_param)} parameters, {len(rows)} rijen -> {outdir}")


def write(path, lines):
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
