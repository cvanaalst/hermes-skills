#!/usr/bin/env python3
"""Build a synthetic lab report from a DIFFERENT lab layout, for parser tests.

    python3 make_layout_fixture.py OUT.pdf

Why: the reference PDF Chris supplies comes from one lab chain. A parser that
only ever sees that template silently regresses on layouts with the unit column
left of the date columns, several date columns side by side, or other header
words. This fixture has all three, plus one value outside its reference range
and one text result (Negatief), so a run can be checked end to end:

    expected: 12 rows, 2 dates (2021-03-12, 2023-09-04), 1 outside range,
              laboratory name detected from the footer line.

Requires reportlab (pip install reportlab).
"""
from __future__ import annotations

import sys

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

ROW_X = [40, 300, 380, 470, 540]   # name, unit, ref, date1, date2

ROWS = [
    ("Bepaling", "Eenheid", "Ref.", "12/03/2021", "04/09/2023"),
    ("HEMATOLOGIE", None, None, None, None),
    ("Hemoglobine", "g/dL", "13,0 - 17,0", "15,1", "14,2"),
    ("Ferritine", "µg/L", "30 - 400", "88", "61"),
    ("Trombocyten", "x10^9/L", "150 - 400", "210", "168"),
    ("NIERFUNCTIE", None, None, None, None),
    ("Creatinine", "mg/dL", "0,60 - 1,20", "0,98", "1,04"),
    ("ELEKTROLYTEN", None, None, None, None),
    ("Kalium", "mmol/L", "3,5 - 5,1", "4,4", "5,6"),
    ("SEROLOGIE", None, None, None, None),
    ("HBsAg", None, None, "Negatief", "Negatief"),
]

def build(out: str) -> None:
    c = canvas.Canvas(out, pagesize=A4)
    _, height = A4
    y = height - 60
    c.setFont("Helvetica", 8)
    c.drawString(30, y + 40, "SYNLAB BELGIE - KLINISCH LABORATORIUM ANTWERPEN")
    c.drawString(30, y + 28, "Ref: 2021.778.991")
    c.drawString(30, y + 16, "Staalname: 12/03/2021 07:45")
    c.setFont("Helvetica", 9)
    y -= 10
    for i, row in enumerate(ROWS):
        for x, text in zip(ROW_X, row):
            if text:
                c.drawString(x, y, text)
        y -= 14
        if i == 0:
            c.setLineWidth(0.4)
            c.line(40, y + 9, 560, y + 9)
            y -= 4
    c.save()


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__)
        return 2
    build(argv[0])
    print(argv[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
