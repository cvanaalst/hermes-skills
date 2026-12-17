#!/usr/bin/env python3
"""Ingest lab PDFs into the combined CSV: parse, normalise, dedupe, append.

    python3 ingest_lab_pdfs.py DATA.csv PDF [PDF ...] [--dry-run] [--labo NAME]

Idempotent: re-ingesting the same PDF adds nothing. Dedupe key is
(datum, parameter, eenheid_norm, waarde_tekst, labo) — a re-export of the same
report with a different print date does not duplicate rows, while a genuine
re-measurement on another day does.

Units are normalised so the same parameter from two different labs lands in one
time series (x 1.000/µL and x10^9/L are both 10^9/L).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parse_lab_pdf as P

COLUMNS = P.COLUMNS + ["eenheid_norm", "parameter_norm", "waarde_si"]

# Naamdrift tussen jaren/labo's: hetzelfde laboresultaat onder een andere naam.
# Alleen échte synoniemen — "LDL berekend" en "LDL gemeten" zijn verschillende
# metingen en blijven aparte reeksen.
PARAM_ALIAS = {
    # tellingen: andere naam per labo, zelfde meting
    "rbc telling": "Erytrocyten", "rode bloedcellen": "Erytrocyten",
    "wbc telling": "Leukocyten", "witte bloedcellen": "Leukocyten",
    "bloedplaatjes": "Trombocyten", "bloedplaatjes telling": "Trombocyten",
    "hemoglobine a1c": "Hemoglobine A1c (NGSP)", "hba1c": "Hemoglobine A1c (NGSP)",
    "hba1c (dcct)": "Hemoglobine A1c (NGSP)", "hemoglobine a1c (dcct)": "Hemoglobine A1c (NGSP)",
    "hba1c (ifcc)": "Hemoglobine A1c (IFCC)", "hemoglobine a1c (ifcc)": "Hemoglobine A1c (IFCC)",
    # differentiatie: Jessa splitst procentueel en absoluut in de naam
    "neutrofielen": "Neutrofiele segmenten", "neutrofielen %": "Neutrofiele segmenten",
    "neutrofielen aantal": "Neutrofiele segmenten",
    "neutrofiele segmenten %": "Neutrofiele segmenten",
    "neutrofiele segmenten aantal": "Neutrofiele segmenten",
    "lymfocyten %": "Lymfocyten", "lymfocyten aantal": "Lymfocyten",
    "monocyten %": "Monocyten", "monocyten aantal": "Monocyten",
    "eosinofielen %": "Eosinofielen", "eosinofielen aantal": "Eosinofielen",
    "basofielen %": "Basofielen", "basofielen aantal": "Basofielen",
    "onrijpe granulocyten": "Immature granulocyten",
    "immature granulocyten %": "Immature granulocyten",
    "immature granulocyten aantal": "Immature granulocyten",
    # chemie en lipiden
    "cholesterol": "Cholesterol totaal", "kreatinine": "Creatinine",
    "hdl-cholesterol": "HDL-cholesterol", "cholesterol hdl": "HDL-cholesterol",
    "non-hdl-cholesterol berekend": "Non-HDL-cholesterol",
    "ldl-cholesterol berekend": "LDL-cholesterol berekend",
    "transferrine saturatie": "IJzersaturatie",
    "rdw- sd": "RDW", "rdw (maat voor anisocytose)": "RDW",
    "mpv (mean platelet volume)": "MPV", "pdw (platelet distribution width)": "PDW",
    "e-gfr (ckd-epi)": "eGFR (CKD-EPI)",
    # eGFR (EKFC) blijft een eigen reeks: het is dezelfde formule-familie, maar het
    # labo rapporteert beide naast elkaar met verschillende waarden (66 vs 63).
    "prostaat spec. antigeen": "Prostaat specifiek antigeen (PSA)",
    "psa": "Prostaat specifiek antigeen (PSA)",
}


def norm_param(p: str) -> str:
    return PARAM_ALIAS.get((p or "").strip().lower(), (p or "").strip())

# Eenheid-aliassen -> canonieke vorm. Sleutel: lowercase, zonder spaties.
UNIT_ALIAS = {
    # trombocyten / leukocyten
    "x1.000/µl": "10^9/L", "x10^9/l": "10^9/L", "10^9/l": "10^9/L", "x1000/µl": "10^9/L",
    "1000/mm3": "10^9/L", "x1000/mm3": "10^9/L", "/mm3": "10^6/L", "/µl": "10^6/L",
    "x10^6/l": "10^6/L",
    # erytrocyten
    "milj./µl": "10^12/L", "milj./mm3": "10^12/L", "x10^12/l": "10^12/L", "10^12/l": "10^12/L",
    # massa-concentratie: mcg = µg, en 1 pg/mL = 1 ng/L, 1 ng/mL = 1 µg/L
    "mcg/l": "µg/L", "µg/l": "µg/L", "mcg/dl": "µg/dL", "µg/dl": "µg/dL",
    "pg/ml": "ng/L", "ng/l": "ng/L", "ng/ml": "µg/L", "mg/l": "mg/L",
    "g/dl": "g/dL", "mg/dl": "mg/dL", "g/l": "g/L",
    "mmol/l": "mmol/L", "µmol/l": "µmol/L", "u/l": "U/L", "iu/l": "IU/L",
    "miu/l": "mU/L", "mu/l": "mU/L",
    "ml/min/1,73m2": "mL/min/1,73m²", "ml/min/1,73m²": "mL/min/1,73m²",
    "/1.000rbc": "/1000 RBC", "/1000rbc": "/1000 RBC",
    "10^9/l": "10^9/L", "10^6/l": "10^6/L", "10^12/l": "10^12/L",
    # 10^6/µL = een miljoen per microliter = 10^12/L (erytrocyten bij CMA)
    "10^6/µl": "10^12/L", "10^9/µl": "10^9/L",
    "ml/min/1.73": "mL/min/1,73m²",
    "fl": "fL", "pg": "pg", "%": "%", "": "",
}


def norm_unit(u: str) -> str:
    k = (u or "").replace(" ", "").lower()
    # Jessa schrijft x10*9/L, CMA schrijft x10^9/L of /µL: eerst gelijktrekken
    k = k.replace("x10*", "10^").replace("x10^", "10^").replace("10**", "10^").replace("10*", "10^")
    return UNIT_ALIAS.get(k, u.strip())


# Canonieke eenheid + omrekenfactor. Zonder dit staat 5200 /µL (CMA) als 5200
# naast 5,9 10^9/L (Jessa) in dezelfde kolom en is elke trend onbruikbaar.
CANONICAL = {
    "10^6/L": ("10^9/L", 0.001),    # telt per µL -> per liter
    "10^9/L": ("10^9/L", 1.0),
    "10^12/L": ("10^12/L", 1.0),
}


def canonicalise(unit_norm: str, value: str):
    """-> (canonieke eenheid, waarde in die eenheid of '')"""
    target, factor = CANONICAL.get(unit_norm, (unit_norm, 1.0))
    if factor == 1.0 or value in ("", None):
        return target, value
    try:
        return target, round(float(value) * factor, 4)
    except (TypeError, ValueError):
        return target, value


def key(r: dict) -> tuple:
    return (r["datum"], r.get("parameter_norm", r["parameter"]).lower().strip(),
            norm_unit(r["eenheid"]), r["waarde_tekst"].strip(), r["labo"].lower().strip())


def load(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter=";"))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("pdfs", nargs="+")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--labo", default=None)
    args = ap.parse_args(argv)

    bestaand = load(args.csv)
    # Een duplicaat is niet altijd een overbodige rij: hetzelfde resultaat kan in
    # het ene rapport met en in het andere zonder referentie staan. Onthoud de
    # index zodat een rij met meer informatie de bestaande mag verrijken.
    idx = {}
    for i, r in enumerate(bestaand):
        idx[key({**r, "eenheid_norm": r.get("eenheid_norm", "")})] = i
    seen = set(idx)
    # oudere rijen zonder eenheid_norm (handmatig bewerkt) niet laten dupliceren
    seen |= {(r["datum"], r["parameter"].lower().strip(), norm_unit(r["eenheid"]),
              r["waarde_tekst"].strip(), r["labo"].lower().strip()) for r in bestaand}

    nieuw, rapport, verrijkt = [], [], []
    alle = list(bestaand)          # bestaande + nieuwe rijen, met index per sleutel
    for pdf in args.pdfs:
        meta, rows = P.parse_pdf(pdf, labo=args.labo)
        added = dup = 0
        for r in rows:
            unit_c, waarde_si = canonicalise(norm_unit(r["eenheid"]), r["waarde"])
            r["eenheid_norm"] = unit_c
            r["waarde_si"] = waarde_si
            r["parameter_norm"] = norm_param(r["parameter"])
            k = key(r)
            if k in seen:
                dup += 1
                i = idx.get(k)
                if i is not None:
                    oud = alle[i]
                    if not (oud.get("ref_tekst") or "").strip() and (r.get("ref_tekst") or "").strip():
                        alle[i] = {**oud, **{kk: vv for kk, vv in r.items() if vv not in ("", None)}}
                        verrijkt.append(os.path.basename(pdf))
                continue
            seen.add(k)
            idx[k] = len(alle)
            alle.append(r)
            added += 1
        rapport.append({"bestand": os.path.basename(pdf), "labo": meta["labo"],
                        "datums": sorted({r["datum"] for r in rows}),
                        "gevonden": len(rows), "nieuw": added, "dubbel": dup,
                        "buiten_ref": sum(1 for r in rows if r["buiten_ref"] == 1)})
        if not rows:
            print(f"WAARSCHUWING: 0 rijen uit {pdf} — layout onbekend, "
                  f"controleer met --probe/--debug", file=sys.stderr)

    alle.sort(key=lambda r: (r["datum"], r.get("categorie", ""), r["parameter"]))
    if not args.dry_run:
        os.makedirs(os.path.dirname(os.path.abspath(args.csv)), exist_ok=True)
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS, delimiter=";", extrasaction="ignore")
            w.writeheader()
            w.writerows(alle)

    print(json.dumps({
        "csv": args.csv,
        "was": len(bestaand),
        "nieuw": len(alle) - len(bestaand),
        "nu": len(alle),
        "afnames": len({r["datum"] for r in alle}),
        "parameters": len({(r.get("parameter_norm", r["parameter"]), r["eenheid_norm"]) for r in alle}),
        "dry_run": args.dry_run,
        "verrijkt": sorted(set(verrijkt)),
        "per_bestand": rapport,
    }, ensure_ascii=False, indent=2))

    # 0 nieuwe rijen uit een niet-lege PDF is een signaal, geen succes
    leeg = [r for r in rapport if r["gevonden"] == 0]
    return 2 if leeg else 0


if __name__ == "__main__":
    raise SystemExit(main())
