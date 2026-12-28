![Turning 3D chart of registered cases per month from January 2021 to November 2026, with the August 2024 drop marked](docs/readme-hero.svg)

<div align="center">

# The month the case books went quiet

[![Live site](https://img.shields.io/badge/Live_site-257DE0?style=for-the-badge)](https://crime-statistics-visual.vercel.app)
[![Story as PDF](https://img.shields.io/badge/Story_as_PDF-F47230?style=for-the-badge)](public/report.pdf)
[![Merged data](https://img.shields.io/badge/Merged_data-Excel-1D6F42?style=for-the-badge)](public/data/crime_statistics_merged.xlsx)
[![Findings](https://img.shields.io/badge/Findings-10233F?style=for-the-badge)](#what-the-data-shows)
[![Run the site](https://img.shields.io/badge/Run_the_site-10233F?style=for-the-badge)](#run-the-site)
[![Methods](https://img.shields.io/badge/Methods-10233F?style=for-the-badge)](#methods)
[![Licence](https://img.shields.io/badge/Licence-MIT-10233F?style=for-the-badge)](LICENSE)

**71 MONTHS** · **17 POLICE UNITS** · **15 CRIME TYPES** · **1,137,684 CASES** · **EVERY TABLE CHECKED AGAINST ITS PRINTED TOTALS**

[![TypeScript, Vite, Python, Node.js, Vercel](https://skillicons.dev/icons?i=ts,vite,py,nodejs,vercel&theme=dark)](https://skillicons.dev)

</div>

An analysis of every monthly crime table published by Bangladesh Police from January 2021 to November 2026.

## What the data shows

- **August 2024 lost half its cases.** 8,833 were registered, against about 17,405 expected from the earlier pattern. From July to December 2024 the shortfall is about 17,700, most of it narcotics cases.
- **Robbery and kidnapping stayed on a higher level.** Robbery has averaged 5.1 cases a day since October 2024, kidnapping 2.8 a day since September 2024.
- **The murder count needs care.** Footnotes under the scans say that 158 cases in August 2024 and 633 in February to September 2025 were older incidents. The published 9 percent fall in 2026 is not evidence of fewer murders.
- **The rise in 2026 is a rise in drug cases.** Narcotics grew by 18,471 cases. All other categories together went slightly down.

Registered cases are not the same as crimes committed. The site lists the other limits.

## From scan to story

![Five steps in 3D: download 28 scanned PDFs, read 71 monthly tables, prove them against 53 printed sums each, analyse, publish 12 live charts](docs/readme-pipeline.svg)

The source has no text layer, only scanned pages. A digit reader built for these tables turns them into numbers, and a table is accepted only when its rows and columns match the totals printed on it.

## Files

| Path | Content |
| --- | --- |
| `public/data/crime_statistics_merged.xlsx` | Workbook: merged data, national totals, long format, murder footnotes, sources |
| `public/data/crime_statistics_merged.csv` | One row per unit and month, tagged like `30 Jun 2025` |
| `public/data/crime_statistics_long.csv` | One row per unit, month and crime type |
| `public/report.pdf` | The story as a printable report |
| `data/raw/` | The original scans and `sources.csv` with their addresses |
| `data/manual_checks.csv`, `data/ocr_repairs.csv` | Every figure that was corrected, and how |
| `pipeline/` | Download, reading, merging, analysis and checks |
| `docs/` | The animated pictures on this page, drawn from the data by `pipeline/make_banner.py` |
| `src/`, `index.html` | The website (Vite, TypeScript, ECharts) |

## Run the site

```
npm install
npm run dev
```

`npm run build` writes the static site to `dist/`. On Vercel, import the repository and keep the defaults: `vercel.json` holds the settings and no environment variables are needed.

## Rebuild the data

Python 3.12 or newer.

```
python -m venv .venv
.venv/Scripts/python -m pip install -r pipeline/requirements.txt
.venv/Scripts/python pipeline/download.py
.venv/Scripts/python pipeline/extract.py
.venv/Scripts/python pipeline/merge.py
.venv/Scripts/python pipeline/analyse.py
.venv/Scripts/python pipeline/check_story.py
.venv/Scripts/python pipeline/make_banner.py
```

On Linux and macOS use `.venv/bin/python`. `extract.py` stops with an error if any table does not add up to its printed totals. `check_story.py` recomputes the numbers quoted on the page.

## Methods

Robust seasonal-trend decomposition, exact change point search, log-linear counterfactual with simulated ranges, Mann-Kendall trend tests with autocorrelation and multiple testing corrections, outlier scores per unit and crime, principal components with k-means, and six month forecasts chosen by a rolling origin test between five models, including ridge regression and gradient boosted trees.

## Sources and licences

The code is released under the MIT licence, see [LICENSE](LICENSE). It does not cover the data, the original scans or the fonts, which keep their own terms.

Data: Bangladesh Police, https://www.police.gov.bd/en/january_2020. Fonts: Tinos and Noto Serif Bengali under the SIL Open Font License, texts in `public/fonts/`.
