# Data files

| File | Rows | What it is | Produced by |
|---|---:|---|---|
| `construction_cases_2023_2024.csv.gz` | 18,701 | one row per recordable case at a construction establishment (NAICS 23xxxx), CY2023 + CY2024, 35 columns | `analysis/build_dataset.py` |
| `naics_construction_labels.csv` | 31 | official 2022 NAICS titles for every 6-digit construction code present | `analysis/make_labels.py` |
| `ita_benchmark.csv` | 2 | all-industry vs construction case counts and hours, per year | `analysis/build_dataset.py` |
| `derived/*.csv` | — | every aggregate table quoted in the README and the notebook | `analysis/analyze.py` |
| `dashboard_payload.json` | — | the aggregates `index.html` reads (includes an exact days-away array for client-side medians) | `analysis/analyze.py` |

## Columns kept in the case subset

`id`, `establishment_id`, `state`, `naics_code`, `naics_year`, `industry_description`,
`establishment_type`, `size`, `annual_average_employees`, `total_hours_worked`, `case_number`,
`job_description`, `soc_code`, `soc_description`, `soc_reviewed`, `soc_probability`,
`date_of_incident`, `incident_outcome`, `dafw_num_away`, `djtr_num_tr`, `type_of_incident`,
`time_of_incident`, `time_unknown`, `nature_*`, `part_*`, `event_*`, `source_*` (OIICS predicted
codes and titles), `NEW_NAR_BEFORE_INCIDENT`, `NEW_NAR_WHAT_HAPPENED`, `NEW_INCIDENT_LOCATION`,
`_year` (added by the build).

Field definitions: OSHA, *ITA Case Detail Data Dictionary* (December 2025),
<https://www.osha.gov/sites/default/files/case_detail_data_dictionary.pdf>

## Raw files (not committed)

`analysis/build_dataset.py` downloads these to `raw/` (~208 MB total):

- `ITA_Case_Detail_Data_2023_through_12-31-2023OIICS.zip` (125 MB)
- `ITA_Case_Detail_Data_2024_through_12-31-2025.zip` (83 MB)

Both are linked from
<https://www.osha.gov/Establishment-Specific-Injury-and-Illness-Data>. OSHA updates the files as
late submissions arrive, so a fresh download may differ slightly from the counts here; the
versions used were dated 2025-12-03 (CY2023) and 2026-04-07 (CY2024).

## Two format generations inside one file

The CY2023 export writes `date_of_incident` as `MM/DD/YYYY` and `time_of_incident` as
`HH:MM:SS.000`. The CY2024 export writes `DDMMMYYYY` (for example `29JUL2024`) and `H:MM`. Both
are parsed explicitly in `analysis/analyze.py` and in the notebook; a single `to_datetime` call
silently drops one of them.
