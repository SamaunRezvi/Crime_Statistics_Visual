"""Step 5. Recompute every number quoted in index.html and fail if the text has drifted."""

import csv
import json
import re
import sys

import numpy as np

from extract import COLUMNS, DATA, MANUAL, RULES
from merge import PUBLIC

PAGE = re.sub(r"\s+", " ", (DATA.parent / "index.html").read_text(encoding="utf-8"))
A = json.loads((PUBLIC / "analysis.json").read_text(encoding="utf-8"))
NATION = np.array(A["national"])
C = {name: i for i, name in enumerate(COLUMNS)}


def year(y, column, months=11):
    pick = [i for i, k in enumerate(A["months"]) if k.startswith(str(y)) and int(k[5:]) <= months]
    return int(NATION[pick, C[column]].sum())


def month(key, column):
    return int(NATION[A["months"].index(key), C[column]])


def level(crime, index=-1):
    return A["change_points"][crime][index]["daily"]


def main():
    tables = np.load(DATA / "tables.npz")
    for key in tables:
        assert not (RULES @ tables[key].ravel()).any(), f"{key} does not add up"
    fixed = {(r["month"], r["row"], r["column"]) for r in csv.DictReader(open(MANUAL, encoding="utf-8"))}
    fixed |= {(r["month"], r["row"], r["column"]) for r in csv.DictReader(open(DATA / "ocr_repairs.csv", encoding="utf-8"))}
    months25 = sum(tables[f"2025-{m:02d}"] for m in range(1, 13))
    revised = int((months25 != tables["2025-00"]).sum())

    gap, drug = A["counterfactual"]["total_cases"], A["counterfactual"]["narcotics"]
    share = A["unit_share"]
    older = A["murder"]["earlier"]
    older_2025 = sum(v for v, k in zip(older, A["months"]) if k.startswith("2025"))
    season = A["season"]
    rest = {k: v for k, v in A["season"].items()}
    f = lambda v: f"{v:,}"
    claims = [
        f"registered {f(int(NATION[:, 16].sum()))} cases", f"fell to {f(month('2024-08', 'total_cases'))}",
        f"about {f(round(gap['expected'][1]))} cases in August",
        f"shortfall is about {f(round(-gap['gap'], -2))} cases (95 percent range {f(round(-gap['gap_high'], -2))} to {f(round(-gap['gap_low'], -2))})",
        f"about {f(round(-drug['gap'], -2))} of it: {month('2024-08', 'narcotics')} were filed",
        f"roughly {f(round(drug['expected'][1] / 50) * 50)} expected",
        f"from between {level('robbery', 0):.1f} and {level('robbery', 2):.1f} cases a day before the crisis to {level('robbery'):.1f} a day since",
        f"from {level('kidnapping', 0):.1f} a day in 2021-2023 to {level('kidnapping'):.1f} a day",
        f"dropped back to {level('dacoity'):.1f} a day",
        f"shows {month('2024-08', 'murder')} murder cases", f"{older[A['months'].index('2024-08')]} of them were older",
        f"covering {older_2025} more cases",
        f"from {f(year(2025, 'murder'))} to {f(year(2026, 'murder'))}",
        f"2025 drops to {f(year(2025, 'murder') - older_2025)}",
        f"fell {round(100 - 100 * year(2026, 'murder') / year(2025, 'murder'))} percent",
        f"rise of {round(100 * year(2026, 'murder') / (year(2025, 'murder') - older_2025) - 100)} percent",
        f"whole period: {f(int(NATION[:, 16].max()))} cases",
        f"up by {f(year(2026, 'total_cases') - year(2025, 'total_cases'))} cases, or {round(100 * year(2026, 'total_cases') / year(2025, 'total_cases') - 100)} percent",
        f"Narcotics went up by {f(year(2026, 'narcotics') - year(2025, 'narcotics'))}",
        f"registered {share['2021'][0]:.1%} of".replace("%", " percent"), f"Range at {share['2021'][8]:.1%}".replace("%", " percent"),
        f"is at {share['2026'][0]:.1%}".replace("%", " percent"), f"the range at {100 * share['2026'][8] + 1e-9:.1f}",
        f"run {round(100 * season['woman_child_repression'][5])} percent above normal in June and {round(-100 * season['woman_child_repression'][11])} percent below",
        f"{len(fixed)} of the {f(71 * 306)} monthly and {f(5 * 306)} yearly figures",
        f"revises {revised} of its 306 figures slightly: {f(int(tables['2025-00'][17, 16]))} cases against {f(int(months25[17, 16]))}",
    ]
    wrong = [c for c in claims if c not in PAGE]
    recovery = [year(y, "recovery_total", 12) / year(y, "total_cases", 12) for y in (2021, 2022, 2023)]
    facts = {
        "recovery is about 42 percent in 2021-2023": 0.415 <= np.mean(recovery) < 0.425,
        "August to October 2024 lie below the range": all(gap["actual"][i] < gap["low"][i] for i in (1, 2, 3)),
        "theft fell by about a fifth": -0.23 < A["counterfactual"]["theft"]["gap_share"] < -0.18,
        "burglary peaks in August, theft in September": int(np.argmax(rest["burglary"])) == 7 and int(np.argmax(rest["theft"])) == 8,
        "August 2024 has the most murders even without older cases": int(np.argmax(A["murder"]["same_period"])) == A["months"].index("2024-08"),
    }
    wrong += [name for name, holds in facts.items() if not holds]
    print(f"{len(claims) + len(facts) - len(wrong)} of {len(claims) + len(facts)} statements hold")
    for item in wrong:
        print("  not matched:", item)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
