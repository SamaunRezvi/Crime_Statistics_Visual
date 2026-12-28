"""Step 3. Merge all months into tidy files, each row tagged with its month end date."""

import calendar
import csv

import numpy as np
import pandas as pd

from extract import COLUMNS, DATA, UNITS

PUBLIC = DATA.parent / "public" / "data"
CRIMES = [c for c in COLUMNS if c not in ("recovery_total", "total_cases")]


def month_tag(key):
    year, month = map(int, key.split("-"))
    return f"{calendar.monthrange(year, month)[1]:02d} {calendar.month_abbr[month]} {year}"


def load():
    """Return month keys and an array of month x unit x 17 published columns."""
    tables = np.load(DATA / "tables.npz")
    keys = sorted(k for k in tables if not k.endswith("-00"))
    return keys, np.array([tables[k][:17] for k in keys])


def main():
    keys, cube = load()
    rows = []
    for i, key in enumerate(keys):
        for u, unit in enumerate(UNITS):
            kind = "Metropolitan" if u < 8 else "Railway" if unit == "Railway Range" else "Range"
            rows.append([month_tag(key), int(key[:4]), int(key[5:]), unit, kind, *cube[i, u].tolist()])
    wide = pd.DataFrame(rows, columns=["month", "year", "month_number", "unit", "unit_type", *COLUMNS])
    long = wide.melt(
        id_vars=["month", "year", "month_number", "unit", "unit_type"],
        value_vars=CRIMES, var_name="crime_type", value_name="cases",
    )
    national = pd.DataFrame(cube.sum(1), columns=COLUMNS)
    national.insert(0, "month", [month_tag(k) for k in keys])
    notes = pd.read_csv(DATA / "murder_notes.csv")
    sources = pd.read_csv(DATA / "raw" / "sources.csv")

    PUBLIC.mkdir(parents=True, exist_ok=True)
    wide.to_csv(PUBLIC / "crime_statistics_merged.csv", index=False, lineterminator="\n")
    long.to_csv(PUBLIC / "crime_statistics_long.csv", index=False, lineterminator="\n")
    with pd.ExcelWriter(PUBLIC / "crime_statistics_merged.xlsx", engine="openpyxl") as book:
        for name, frame in [
            ("Merged by unit", wide), ("National monthly", national), ("Long format", long),
            ("Murder footnotes", notes), ("Sources", sources),
        ]:
            frame.to_excel(book, sheet_name=name, index=False)
            sheet = book.sheets[name]
            sheet.freeze_panes = "B2"
            for column in sheet.columns:
                width = max(len(str(cell.value or "")) for cell in column[:60])
                sheet.column_dimensions[column[0].column_letter].width = min(width + 2, 60)
    assert len(wide) == len(keys) * 17 and long["cases"].sum() == wide["total_cases"].sum()
    print(f"{len(keys)} months, {len(wide)} unit rows, {len(long)} long rows, {wide['total_cases'].sum():,} cases")


if __name__ == "__main__":
    main()
