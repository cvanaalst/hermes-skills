#!/usr/bin/env python3
"""Parse a Dutch/Belgian lab report PDF into long-format measurement rows.

Layout-agnostic: column boundaries are derived from the table header of each
page (name / value / unit / reference anchors), so a different lab template
needs no code change. The lab name is detected from the document itself
(laboratory line in header/footer), with --labo as explicit override.

Usage:
    python3 parse_lab_pdf.py FILE.pdf [--csv OUT.csv] [--labo NAME]
                                      [--probe] [--debug]

--probe  print detected lab, date(s), header anchors and row count only.
--debug  print the classified bands per page before the rows.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import re
import sys

import pdfplumber

# --- column headers per language/variant -----------------------------------
NAME_HDR = re.compile(r"^(Analyse|Bepaling|Parameter|Test|Onderzoek|Analysis|Testname)$", re.I)
UNIT_HDR = re.compile(r"^(Eenheid|Unit|Units|Eenheden)$", re.I)
REF_HDR = re.compile(
    r"^(Referentie|Referenties|Referentiewaarde[n]?|Referentiebereik|Normaalwaarde[n]?|"
    r"Waarden|Bereik|Ref\.?|Reference|Ref\.?\s*range)$", re.I
)
LAB_HDR = re.compile(r"(laboratorium|labo\b|\blab\b|synlab|analys|klinisch|medisch centrum|centrum voor)", re.I)

DATE_RES = [
    re.compile(r"^(\d{2})/(\d{2})/(\d{4})$"),   # 05/10/2018
    re.compile(r"^(\d{2})-(\d{2})-(\d{4})$"),   # 05-10-2018
    re.compile(r"^(\d{2})\.(\d{2})\.(\d{4})$"), # 05.10.2018
    re.compile(r"^(\d{4})-(\d{2})-(\d{2})$"),   # 2018-10-05
]
NUM_RE = re.compile(r"^\s*([<>≤≥]?)\s*(-?\d+(?:[.,]\d+)?)\s*$")
TEXT_VALUE = re.compile(
    r"^(Positief|Negatief|Zwak positief|Zwak negatief|Niet uitgevoerd|Onbepaald|Spoor|"
    r"Pos\.?|Neg\.?|Positive|Negative|Niet detecteerbaar|Detecteerbaar|Aanwezig|Afwezig)$", re.I
)
CENSORED = re.compile(r"^\s*[<>≤≥]")
SECTION = re.compile(r"^[A-ZÀ-Ý][A-ZÀ-Ý0-9 /\-()]{2,}$")
NOISE = re.compile(
    r"^(Zie\b|Streefwaarde|Deficiënt|Insufficiënt|Toxisch|Secundaire|Grijze|Origineel|"
    r"Nieuw resultaat|Analysen|door extern|extern labo|http|https|Elektronisch|"
    r"Met collegiale|Ref:|Patiënt:|Patient:|Voorschrift:|Staalname:|Ontvangst:|"
    r"VOLLEDIG|PATIENT|Pagina|Enkel in|Geb\.|Tel\.|Fax|www\.|Riziv|RIZIV|"
    r"Klinische info|Campus |Stadsomvaart|Ordernummer|[A-Z]\.[A-ZÀ-Ý][a-zà-ÿ]+|"
    r"\d+\.\s|^[A-Z]\s*:\s|Streefwaarde|^overzicht van|^Leeftijd|^Commentaar|"
    r"^Het klinisch laboratorium|^printed:|^Gebruikte|^Resultaten buiten|^Labogids)"
)

COLUMNS = [
    "datum", "labo", "aanvrager", "labo_ref", "categorie", "subgroep", "parameter",
    "waarde_tekst", "waarde", "eenheid", "ref_min", "ref_max", "ref_tekst", "vlag",
    "buiten_ref", "gecensureerd", "bronbestand",
]

# Fallback bands (measured on the CMA Hasselt template) when a page has no
# recognisable header at all — e.g. a continuation page that only repeats rows.
FALLBACK = {"value": [190.0], "unit": 388.0, "ref": 465.0, "name_max": 172.0}


def _lines(page):
    """Groep words per text line (top coordinate), left to right."""
    buckets = collections.defaultdict(list)
    for w in page.extract_words():
        buckets[round(w["top"] / 2) * 2].append(w)
    for top in sorted(buckets):
        yield top, sorted(buckets[top], key=lambda w: w["x0"])


def _date_iso(tok):
    for rx in DATE_RES:
        m = rx.match(tok)
        if m:
            a, b, c = m.groups()
            if len(a) == 4:            # ISO
                return f"{a}-{b}-{c}"
            return f"{c}-{b}-{a}"
    return None


def _num(s):
    m = NUM_RE.match(s or "")
    if not m or not m.group(2):
        return None
    return float(m.group(2).replace(",", "."))


def _ref(ref):
    """'4,25 - 5,63' -> (4.25, 5.63); '≤30' -> (None, 30.0); '≥60' -> (60.0, None)."""
    r = (ref or "").strip()
    r = re.sub(r"^(>=|<=|>|<|≥|≤)\s*", lambda m: {"<=": "≤", ">=": "≥"}.get(m.group(1), m.group(1)), r)
    m = re.match(r"^([<>≤≥]?)\s*(-?\d+[.,]\d+|-?\d+)\s*[-–]\s*$", r)   # "136 -" = open bovenkant
    if m:
        return _num(m.group(2)), None
    m = re.match(r"^([<>≤≥]?)\s*(-?\d+[.,]\d+|-?\d+)\s*[-–]\s*(-?\d+[.,]\d+|-?\d+)$", r)
    if m:
        return _num(m.group(2)), _num(m.group(3))
    m = re.match(r"^([<>≤≥])\s*(-?\d+[.,]\d+|-?\d+)$", r)
    if m:
        v = _num(m.group(2))
        return (None, v) if m.group(1) in ("<", "≤") else (v, None)
    return None, None


def _from_filename(path):
    m = re.search(r"(\d{4})(\d{2})(\d{2})", os.path.basename(path))
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else ""


KNOWN_LABS = [
    (re.compile(r"CENTRAAL LABORATORIUM (?:HASSELT|HERENTALS)", re.I), "Centraal Laboratorium Hasselt"),
    (re.compile(r"CENTRUM VOOR MEDISCHE ANALYSE", re.I), "Centrum voor Medische Analyse (CMA)"),
    (re.compile(r"KLINISCH LABO(?:RATORIUM)?\s*JZH|JESSA ZIEKENHUIS", re.I), "Klinisch Laboratorium Jessa Ziekenhuis"),
    (re.compile(r"SYNLAB", re.I), "Synlab"),
]


def _detect_labo(pages_lines):
    """Lab name from the document's own text; falls back to 'onbekend'."""
    for _top, _line, text in pages_lines:
        for rx, naam in KNOWN_LABS:
            if rx.search(text):
                return naam
    hits = collections.Counter()
    for _, line, text in pages_lines:
        if not LAB_HDR.search(text):
            continue
        if NOISE.match(text):
            continue
        # de tabelkop ("Analyse Eenheid Referentie") bevat kopwoorden, geen labonaam
        if sum(1 for w in line if NAME_HDR.match(w["text"].strip(":"))
               or UNIT_HDR.match(w["text"].strip(":"))
               or REF_HDR.match(w["text"].strip(":"))) >= 2:
            continue
        # Hou de labregel over, gooi contact-/adresruis weg.
        cleaned = re.sub(r"^[\d\s\-\*]+", "", text)
        cleaned = re.sub(r"\b\d{4}\s+[A-ZÀ-Ý][a-zà-ÿ]+$", "", cleaned).strip(" -–,")
        cleaned = re.sub(r"\s{2,}", " ", cleaned)
        if 5 <= len(cleaned) <= 60 and sum(c.isalpha() for c in cleaned) >= 5:
            hits[cleaned] += 1
    if not hits:
        return "onbekend"
    return hits.most_common(1)[0][0].title().replace("Cma", "CMA")


def _bands(anchors, page_width):
    """anchors = {'value': [x...], 'unit': x|None, 'ref': x} -> classification fn."""
    values = sorted(anchors["value"])
    unit = anchors.get("unit")
    ref = anchors.get("ref", page_width)
    # De naamkolom eindigt vóór de EERSTE kolom rechts van de naam: bij meerdere
    # datumkolommen is dat de eenheidskolom, niet de eerste waardekolom.
    first_after_name = min([v for v in [unit, ref, values[0]] if v])
    name_max = first_after_name - 18

    def classify(w):
        x = w["x0"]
        # Vlag staat tussen naam- en waardekolom, niet in de referentie. Dit
        # moet vóór de naamcontrole: Jessa zet '*' op x~255, binnen de naamzone.
        if w["text"] in ("+", "-", "++", "--", "H", "L", "*", "↑", "↓") \
                and first_after_name - 130 <= x < first_after_name:
            return "flag"
        if x < name_max:
            return "name"
        # waardekolommen: één per datumkolom
        for i, vx in enumerate(values):
            # De kolom loopt tot het eerstvolgende anker rechts ervan (de
            # volgende datumkolom, anders eenheid of referentie).
            later = [a for a in list(values) + [unit, ref] if a and a > vx]
            upper = (min(later) - 6) if later else (page_width + 50)
            if vx - 8 <= x < upper:
                return ("value", i)
        if unit and unit - 8 <= x < ref - 8:
            return "unit"
        if x >= ref - 8:
            return "ref"
        return ("value", len(values) - 1)

    return classify


def _infer_anchors(lines):
    """Leid kolomankers af uit de data zelf als er geen kopregel is.

    Jessa-rapporten hebben geen 'Analyse Eenheid Referentie'-kop. In een
    datarij staan de waarde en de referentiegrenzen als losse getallen: de
    eerste is de waarde, de tweede het begin van de referentie. De modus over
    alle rijen geeft de kolomposities.
    """
    val_x, ref_x, unit_x = collections.Counter(), collections.Counter(), collections.Counter()
    for _top, line in lines:
        nums = [w for w in line if NUM_RE.match(w["text"])]
        if len(nums) < 3:
            continue
        nums.sort(key=lambda w: w["x0"])
        v, r = nums[0]["x0"], nums[1]["x0"]
        if r - v < 20:
            continue
        val_x[round(v)] += 1
        ref_x[round(r)] += 1
        for w in line:
            if v < w["x0"] < r and not NUM_RE.match(w["text"]):
                unit_x[round(w["x0"])] += 1
                break
    if not val_x or not ref_x:
        return None
    lefts = [line[0]["x0"] for _t, line in lines if line]
    return {
        "name": min(lefts) if lefts else 14.0,
        "unit": unit_x.most_common(1)[0][0] if unit_x else None,
        "ref": ref_x.most_common(1)[0][0],
        "value": [val_x.most_common(1)[0][0]],
        "inferred": True,
    }


def _header_anchors(line):
    """If this line is a table header, return its anchor positions."""
    names = [w for w in line if NAME_HDR.match(w["text"].strip(":"))]
    refs = [w for w in line if REF_HDR.match(w["text"].strip(":"))]
    if not names or not refs:
        return None
    units = [w for w in line if UNIT_HDR.match(w["text"].strip(":"))]
    return {
        "name": names[0]["x0"],
        "unit": units[0]["x0"] if units else None,
        "ref": refs[0]["x0"],
    }


def parse_pdf(path, labo=None, debug=False):
    all_page_lines = []
    page_data = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            page_data.append((page.width, list(_lines(page))))
            for _top, line in page_data[-1][1]:
                all_page_lines.append((_top, line, " ".join(w["text"] for w in line)))

    meta = {"bron": os.path.basename(path)}
    if labo:
        meta["labo"] = labo
    else:
        meta["labo"] = _detect_labo(all_page_lines)

    rows = []
    section = subcat = None          # leven over paginagrenzen heen
    prev_heading = False
    dates: list[str] = []
    anchors = None
    for width, lines in page_data:
        # Geen kopregel op deze pagina (Jessa): ankers uit de data afleiden.
        if not any(_header_anchors(l) for _t, l in lines):
            inf = _infer_anchors(lines)
            if inf:
                anchors = inf
        page_anchors = None
        for i, (_top, line) in enumerate(lines):
            text = " ".join(w["text"] for w in line)

            # kopregel (+ datums op dezelfde of de volgende regel)
            h = _header_anchors(line)
            if h:
                ds = [w["x0"] for w in line if _date_iso(w["text"])]
                if not ds and i + 1 < len(lines):
                    nxt = lines[i + 1][1]
                    if all(_date_iso(w["text"]) or not w["text"].isalpha() for w in nxt):
                        ds = [w["x0"] for w in nxt if _date_iso(w["text"])]
                        dates = [_date_iso(w["text"]) for w in nxt if _date_iso(w["text"])]
                if ds and not dates:
                    dates = [_date_iso(w["text"]) for w in line if _date_iso(w["text"])]
                page_anchors = dict(h, value=ds or [FALLBACK["value"][0]])
                anchors = page_anchors
                continue

            if NOISE.match(text):
                continue

            bm = re.match(r"^Ref(?:erentie)?\s*[:#]\s*(\S+)$", text)
            if bm and "labo_ref" not in meta:
                meta["labo_ref"] = bm.group(1)
                continue
            bm = re.match(r"^(?:Staalname|Afname|Datum staalname|Datum staalafname)\s*[: ]\s*(\d{2}[/.-]\d{2}[/.-]\d{4}|\d{4}-\d{2}-\d{2})",
                          text, re.I)
            if bm and "staalname_datum" not in meta:
                iso = _date_iso(bm.group(1))
                if iso:
                    meta["staalname_datum"] = iso
                continue
            bm = re.match(r"^(?:Origineel aangevraagd door|Aangevraagd door|Voorschrijver|Aanvrager)\s*:\s*(.+)$",
                          text, re.I)
            if bm and "aanvrager" not in meta:
                meta["aanvrager"] = bm.group(1).strip()
                continue

            # subkop van een formuletabel
            if re.match(r"^(Formule|Differentiatie|Formule\s*\()", text, re.I):
                subcat = "absoluut" if "absoluut" in text.lower() else "percent"
                continue

            if anchors is None:
                continue

            classify = _bands(anchors, width)
            parts = collections.defaultdict(list)
            flag = None
            for w in line:
                kind = classify(w)
                if kind == "flag":
                    flag = w["text"]
                else:
                    parts[kind].append(w["text"])

            name = " ".join(parts["name"]).strip()
            unit = " ".join(parts["unit"]).strip()
            ref = " ".join(parts["ref"]).strip()
            # Eén PDF kan meerdere staalnames naast elkaar tonen: per datumkolom
            # is er een aparte meetwaarde, dus per kolom een aparte rij.
            col_vals = [(i, " ".join(parts[("value", i)]).strip())
                        for i in range(len(anchors["value"]))]
            col_vals = [(i, v) for i, v in col_vals if v]

            # categorierij: alleen een naam, geen waarde
            if name and not col_vals:
                if len(line) <= 6 and not re.search(r"\d", name) and len(name) < 40:
                    # Een kop die direct op een kop volgt is een subkop
                    # (SEROLOGIE > Viraal): de bovenliggende categorie blijft.
                    if not prev_heading:
                        section = name
                    subcat = None
                    prev_heading = True
                continue
            prev_heading = False

            if not name or not col_vals:
                continue

            # niet-ingesprongen rij beeindigt een Formule-subblok
            if line[0]["x0"] <= anchors["name"] + 6:
                subcat = ""

            # Jessa plakt een validatieletter (A/C/V) ná de referentie:
            # "12.6-17.4 A" is geen referentie, dus die moet eraf.
            m = re.match(r"^(.*?)\s+([ACV])$", ref)
            if m:
                ref = m.group(1).strip()
            # Een asterisk direct achter de parameternaam is een vlag.
            if name.endswith("*"):
                name = name.rstrip("* ").strip()
                flag = flag or "*"

            lo, hi = _ref(ref)
            for col, val in col_vals:
                # vlag aan het cijfer geplakt: "*11.4" (Jessa) of "* 11.4"
                if val.startswith("*"):
                    flag = flag or "*"
                    val = val.lstrip("*").strip()
                    if not val:
                        continue
                is_numeric = bool(NUM_RE.match(val))
                if not is_numeric and not TEXT_VALUE.match(val):
                    # Vrije-tekstresultaat zonder eenheid/referentie, bv.
                    # "Geen parasieten waargenomen." Voetnoten vallen hier buiten:
                    # die beginnen niet in de naamkolom, dus name is dan leeg.
                    if (unit or ref or re.search(r"\d", val) or len(val) > 60
                            or not re.match(r"^[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ ,.;:()'/-]*$", val)):
                        continue
                num = _num(val) if is_numeric else None
                gecensureerd = 1 if CENSORED.match(val) else 0
                out_of_range = None
                low = val.lower()
                if not is_numeric:
                    if low.startswith(("pos", "zwak pos", "posit", "detecteerbaar", "aanwezig")):
                        out_of_range = True
                    elif low.startswith(("neg", "afwezig", "niet detecteerbaar", "geen")):
                        out_of_range = False
                elif num is not None:
                    # Richting bepaalt de vlag: bij een referentie "≥90" is 69 LAAG,
                    # niet hoog. Zonder dit onderscheid staat elke afwijking als H.
                    if lo is not None and num < lo:
                        richting = "L"
                    elif hi is not None and num > hi:
                        richting = "H"
                    else:
                        richting = None
                    out_of_range = richting is not None

                if flag in ("+", "++", "H", "↑"):
                    vlag = "H"
                elif flag in ("-", "--", "L", "↓"):
                    vlag = "L"
                elif not is_numeric:
                    vlag = "H" if out_of_range else ("N" if out_of_range is False else "")
                elif out_of_range:
                    vlag = richting or "H"
                elif out_of_range is False:
                    vlag = "N"
                else:
                    vlag = ""

                datum = (dates[col] if col < len(dates) and dates[col] else "") \
                    or meta.get("staalname_datum") or _from_filename(path)

                rows.append({
                    "datum": datum,
                    "labo": meta["labo"],
                    "aanvrager": meta.get("aanvrager", ""),
                    "labo_ref": meta.get("labo_ref", ""),
                    "categorie": section or "",
                    "subgroep": subcat or "",
                    "parameter": name,
                    "waarde_tekst": val,
                    "waarde": "" if num is None else num,
                    "eenheid": unit,
                    "ref_min": "" if lo is None else lo,
                    "ref_max": "" if hi is None else hi,
                    "ref_tekst": ref,
                    "vlag": vlag,
                    "buiten_ref": "" if out_of_range is None else int(out_of_range),
                    "gecensureerd": gecensureerd,
                    "bronbestand": meta["bron"],
                })

    if debug and anchors:
        print(f"[debug] ankers: {anchors}  datums: {dates}", file=sys.stderr)
    return meta, rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pdf")
    ap.add_argument("--csv")
    ap.add_argument("--labo", default=None)
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args(argv)

    meta, rows = parse_pdf(args.pdf, labo=args.labo, debug=args.debug)
    summary = {
        "meta": meta,
        "rijen": len(rows),
        "buiten_ref": sum(1 for r in rows if r["buiten_ref"] == 1),
        "zonder_categorie": sum(1 for r in rows if not r["categorie"]),
        "datums": sorted({r["datum"] for r in rows}),
    }
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS, delimiter=";")
            w.writeheader()
            w.writerows(rows)
    print(json.dumps(summary, ensure_ascii=False))
    if not args.probe:
        for r in rows:
            print(f"{r['categorie'][:16]:16}|{r['parameter'][:34]:34}|{r['waarde_tekst']:>8} "
                  f"{r['eenheid']:<14}|{r['ref_tekst']:<20}|{r['vlag']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
