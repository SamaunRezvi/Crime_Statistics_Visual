"""Step 2b. Read every scanned table, prove it against its own printed totals, save tidy CSVs."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from grid import ROOT, pages, read

UNITS = [
    "DMP", "CMP", "KMP", "RMP", "BMP", "SMP", "RPMP", "GMP",
    "Dhaka Range", "Mymensingh Range", "Chittagong Range", "Sylhet Range", "Khulna Range",
    "Barishal Range", "Rajshahi Range", "Rangpur Range", "Railway Range",
]
COLUMNS = [
    "dacoity", "robbery", "murder", "speedy_trial", "riot", "woman_child_repression",
    "kidnapping", "police_assault", "burglary", "theft", "other_cases",
    "arms_act", "explosive_act", "narcotics", "smuggling", "recovery_total", "total_cases",
]
DATA = ROOT / "data"
MANUAL = DATA / "manual_checks.csv"


def constraints():
    """Rows of the matrix are the sums the source prints: 18 x 2 across and 17 down."""
    out = []
    for r in range(18):
        a = np.zeros((18, 17), int)
        a[r, 11:15], a[r, 15] = 1, -1
        b = np.zeros((18, 17), int)
        b[r, :11], b[r, 15], b[r, 16] = 1, 1, -1
        out += [a, b]
    for c in range(17):
        a = np.zeros((18, 17), int)
        a[:17, c], a[17, c] = 1, -1
        out.append(a)
    return np.array(out).reshape(len(out), -1)


RULES = constraints()
SYMBOLS = "0123456789()"


def classify(items):
    bank = np.load(Path(__file__).with_name("digits.npz"))
    known = np.c_[bank["shapes"] / 255.0, bank["ratio"] * 3].astype(np.float32)
    seen = np.array([np.r_[g[4].ravel(), g[3] * 3] for g in items], np.float32)
    distance = (seen**2).sum(1)[:, None] + (known**2).sum(1) - 2 * seen @ known.T
    # Labels 10 and 11 are the left and right halves of a zero broken by faded ink.
    return [SYMBOLS[k] for k in bank["label"][distance.argmin(1)]]


def assemble(items, digits, shift):
    cells = {}
    for item, digit in zip(items, digits):
        if 0 <= item[0] - shift < 18:
            cells.setdefault((item[0] - shift, item[1]), []).append((item[2], digit))
    table = np.full((18, 17), -1)
    for place, parts in cells.items():
        text = "".join(d for _, d in sorted(parts))
        text = text.replace("()", "0").replace("(", "0").replace(")", "")
        if text and len(text) < 7:
            table[place] = int(text)
    return table


def residual(table):
    return RULES @ np.maximum(table, 0).ravel()


def repair(table):
    """Fix a cell only when every sum it belongs to is off by the same amount."""
    table, log = table.copy(), []
    while True:
        wrong = residual(table)
        if not wrong.any():
            return table, log
        found = []
        for cell in range(18 * 17):
            rules = np.nonzero(RULES[:, cell])[0]
            shifts = {-int(wrong[k]) * int(RULES[k, cell]) for k in rules}
            if len(shifts) == 1 and 0 not in shifts:
                shift = shifts.pop()
                old = table.flat[cell]
                new = max(old, 0) + shift
                if new >= 0:
                    # Prefer the repair that changes the fewest digits.
                    a, b = str(old if old >= 0 else ""), str(new)
                    a, b = a.rjust(7), b.rjust(7)
                    found.append((sum(x != y for x, y in zip(a, b)), cell, old, new))
        if not found:
            return table, log
        found.sort()
        _, cell, old, new = found[0]
        table.flat[cell] = new
        log.append((cell // 17, cell % 17, int(old), int(new)))


def process(job):
    key, items = read(job)
    digits = classify(items)
    options = [assemble(items, digits, shift) for shift in range(-2, 3)]
    shift = int(np.argmax([(residual(t) == 0).sum() - 3 * (t < 0).sum() for t in options]))
    table = options[shift]
    if MANUAL.exists():
        for line in csv.DictReader(open(MANUAL, encoding="utf-8")):
            if line["month"] == key:
                table[int(line["row"]), int(line["column"])] = int(line["value"])
    fixed, log = repair(table)
    return key, shift - 2, fixed, log


def main():
    with ProcessPoolExecutor(8) as pool:
        results = list(pool.map(process, pages()))
    tables = {key: table for key, _, table, _ in results}
    failed = False
    for key, shift, table, log in results:
        bad = np.nonzero(residual(table))[0]
        if len(bad) or (table < 0).any():
            failed = True
            rows = sorted({int(b) // 2 for b in bad if b < 36})
            cols = [int(b) - 36 for b in bad if b >= 36]
            print(f"{key} shift={shift} rows={rows} cols={cols} unread={np.argwhere(table < 0).tolist()}")
    for year in range(2021, 2026):
        months = sum(tables[f"{year}-{m:02d}"] for m in range(1, 13))
        off = np.argwhere(months != tables[f"{year}-00"])
        print(f"{year}: {306 - len(off)} of 306 yearly cells equal the sum of 12 months", end=" ")
        print([(int(r), int(c), int(months[r, c]), int(tables[f"{year}-00"][r, c])) for r, c in off][:12])
    np.savez_compressed(DATA / "tables.npz", **tables)
    with open(DATA / "ocr_repairs.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["month", "row", "column", "read_as", "corrected_to"])
        for key, _, _, log in results:
            writer.writerows([key, *entry] for entry in log)
    print("repairs:", sum(len(log) for *_, log in results))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
