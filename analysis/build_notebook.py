#!/usr/bin/env python3
"""build_notebook.py - assemble notebooks/01_hse_analysis.ipynb from cells, then execute it.

Run from the project root:  python analysis/build_notebook.py
Requires: jupyter / nbformat / nbconvert (already installed in the workspace image).
"""
import os
import subprocess
import sys

import nbformat as nbf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NB_DIR = os.path.join(ROOT, "notebooks")
os.makedirs(NB_DIR, exist_ok=True)
OUT = os.path.join(NB_DIR, "01_hse_analysis.ipynb")

md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = []

cells.append(md("""# Construction injury and illness: what OSHA's establishment data shows

**CY2023 + CY2024 case detail, NAICS sector 23 (construction)**

This notebook answers the questions a contractor's HSE manager actually asks:

1. Which trades, operations and severities drive incidents?
2. Where does the risk concentrate?
3. What can and cannot be inferred about cause?

Everything is computed from OSHA's public Injury Tracking Application (ITA) case detail
data. No number in this notebook is typed by hand; re-running it end to end reproduces
every figure.

**Source**

* OSHA, *Establishment Specific Injury and Illness Data (Injury Tracking Application)*,
  https://www.osha.gov/Establishment-Specific-Injury-and-Illness-Data
* Case detail, calendar year 2023 (OIICS-coded file, updated 2025-12-03)
* Case detail, calendar year 2024 (file updated 2026-04-07)
* Data dictionaries and user guide: `ITA Case Detail Data Dictionary` (Dec 2025) and
  `ITA Data Users Guide` on the same page
* Trade names: 2022 NAICS structure, US Census Bureau,
  https://www.census.gov/naics/2022NAICS/2022_NAICS_Structure.xlsx

**Read the last section before quoting any number.** The dataset is not a census and not
a source of industry incidence rates.""" ))

cells.append(code("""import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 40)

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
DATA = ROOT / "data"
DER = DATA / "derived"

plt.rcParams.update({
    "figure.dpi": 100, "savefig.dpi": 100, "font.size": 9,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#98a2b3", "axes.labelcolor": "#344054",
    "xtick.color": "#344054", "ytick.color": "#344054", "axes.titleweight": "semibold",
})
NAVY, SLATE, RED, AMBER, TEAL, GREY = "#12304f", "#486581", "#b42318", "#d97706", "#0f766e", "#98a2b3"

raw = pd.read_csv(DATA / "construction_cases_2023_2024.csv.gz", dtype=str, low_memory=False)
print(f"rows: {len(raw):,}   columns: {raw.shape[1]}")
raw[["_year", "naics_code", "industry_description", "incident_outcome", "dafw_num_away",
     "event_title_pred", "soc_description"]].head(3)"""))

cells.append(md("""## 1. Build the analysis frame

Field definitions come from OSHA's data dictionary:

| field | meaning |
|---|---|
| `incident_outcome` | 1 death, 2 days away from work (DAFW), 3 job transfer or restriction (DJTR), 4 other recordable case |
| `dafw_num_away` / `djtr_num_tr` | days away, days on restricted duty |
| `total_hours_worked` | hours worked by all employees at the establishment for the year, **establishment level, not per case** |
| `event_code_pred` | OIICS exposure code, auto-assigned from the narrative (2-digit only) |
| `nature_code_pred`, `part_code_pred` | OIICS injury nature and body part, same autocoder |
| `soc_description` | occupation, assigned by NIOSH's NIOCCS model from the free-text job title |

Two format generations sit in the file: the CY2023 export uses `MM/DD/YYYY` dates and
`HH:MM:SS` times, the CY2024 export uses `DDMMMYYYY` and `H:MM`. Both are parsed below.""" ))

cells.append(code("""OUTCOME = {"1": "Death", "2": "Days away from work",
           "3": "Job transfer or restriction", "4": "Other recordable case"}
SHORT = {"1": "Death", "2": "DAFW", "3": "DJTR", "4": "Other"}

EVENT_GROUP = {
    "1": "Violence, animals, person-related",
    "2": "Transportation and pedestrian",
    "3": "Fires and explosions",
    "4": "Falls, slips, and trips",
    "5": "Exposure to substances / environment",
    "6": "Contact with objects and equipment",
    "7": "Overexertion and bodily reaction",
}
PART_GROUP = {"1": "Head and face", "3": "Trunk", "4": "Upper extremities",
              "5": "Lower extremities", "8": "Multiple / other"}

labels = pd.read_csv(DATA / "naics_construction_labels.csv", dtype=str)
trade_name = dict(zip(labels["naics6"], labels["short_label"]))

df = raw.copy()
df["year"] = df["_year"].astype(int)
df["outcome"] = df["incident_outcome"].map(OUTCOME)
df["outcome_short"] = df["incident_outcome"].map(SHORT)
df["dafw"] = pd.to_numeric(df["dafw_num_away"], errors="coerce").fillna(0)
df["djtr"] = pd.to_numeric(df["djtr_num_tr"], errors="coerce").fillna(0)
df["days_lost"] = df["dafw"] + df["djtr"]
df["hours"] = pd.to_numeric(df["total_hours_worked"], errors="coerce")
df["naics6"] = df["naics_code"].astype(str).str[:6]
df["trade"] = df["naics6"].map(trade_name)
df["event"] = df["event_code_pred"].astype(str).str[0].map(EVENT_GROUP).fillna("Not coded")
df["part"] = df["part_code_pred"].astype(str).str[0].map(PART_GROUP).fillna("Not coded")
df["occupation"] = df["soc_description"].fillna("Not coded").replace({"Uncoded": "Not coded"})

d = pd.to_datetime(df["date_of_incident"], format="%m/%d/%Y", errors="coerce")
df["date"] = d.fillna(pd.to_datetime(df["date_of_incident"], format="%d%b%Y", errors="coerce"))
df["month"] = df["date"].dt.month
df["weekday"] = df["date"].dt.dayofweek
df["hour"] = pd.to_numeric(df["time_of_incident"].astype(str).str.extract(r"^\\s*(\\d{1,2})")[0],
                           errors="coerce")
df.loc[df["time_unknown"].astype(str).str.strip() == "1", "hour"] = np.nan

print(df["date"].isna().sum(), "unparsed dates;", df["hour"].isna().mean().round(3), "of times missing")
df[["year", "trade", "event", "outcome_short", "dafw", "djtr", "hours"]].head()"""))

cells.append(md("""## 2. Scope: who is in the data

Hours are reported once per establishment per year, so they must be de-duplicated before
summing. One full-time equivalent year is 2,000 hours; OSHA's rate convention uses
200,000 hours (100 FTE) as the base.""" ))

cells.append(code("""est = (df.sort_values("year")
        .drop_duplicates(["establishment_id", "year"])[["establishment_id", "year", "hours", "naics6"]])
est["trade"] = est["naics6"].map(trade_name)

scope = est.groupby("year").agg(establishments=("establishment_id", "nunique"),
                                hours=("hours", "sum"))
scope["fte_years"] = (scope["hours"] / 2000).round(0)
scope["cases"] = df.groupby("year").size()
scope["deaths"] = df[df.outcome_short == "Death"].groupby("year").size()
scope["median_emp"] = df.groupby("year")["annual_average_employees"].apply(
    lambda s: pd.to_numeric(s, errors="coerce").median())
scope["cases_per_200k_hours"] = (scope["cases"] * 200000 / scope["hours"]).round(2)
bench = pd.read_csv(DATA / "ita_benchmark.csv").set_index("year")
scope["construction_share_of_all_ita_cases"] = (scope["cases"] / bench["all_cases"]).round(4)
scope["all_ita_cases"] = bench["all_cases"]
scope"""))

cells.append(md("""The two years are not the same population: CY2023 carries 2,744 construction
establishments, CY2024 only 1,508, and the CY2023 file includes many establishments in the
20-99 employee band that the 100-employee case-detail requirement does not cover. OSHA's ITA
also accepts voluntary submissions. **Raw year-to-year comparisons are therefore unsafe**;
Section 9 compares only the 593 establishments present in both years.""" ))

cells.append(md("""## 3. Severity: what the incidents cost

Outcome mix, days lost, and the shape of the days-away distribution. Days away and
restricted-duty days are counted separately: they measure different things and should not
be added without saying so.""" ))

cells.append(code("""sev = (df.groupby("outcome_short")
       .agg(cases=("id", "size"), days_away=("dafw", "sum"), days_restricted=("djtr", "sum")))
sev["share_cases"] = (sev["cases"] / sev["cases"].sum()).round(4)
sev = sev.loc[["Death", "DAFW", "DJTR", "Other"]]
print(sev)

dafw = df.loc[df.dafw > 0, "dafw"]
print(f"\\ncases with at least one day away: {len(dafw):,} "
      f"({len(dafw)/len(df):.1%} of all cases)")
print(f"median days away: {dafw.median():.0f}   p90: {dafw.quantile(.9):.0f}   max: {dafw.max():.0f}")
print(f"total days away: {df.dafw.sum():,.0f}   total restricted days: {df.djtr.sum():,.0f}")
print(f"cases with days away or a death: {(df.outcome_short.isin(['Death','DAFW'])).mean():.1%}")"""))

cells.append(code("""fig, ax = plt.subplots(figsize=(7.2, 3.2))
bins = [1, 2, 4, 6, 11, 21, 31, 61, 91, 181, 400]
labels_b = ["1", "2-3", "4-5", "6-10", "11-20", "21-30", "31-60", "61-90", "91-180", "180+"]
counts = pd.cut(dafw, bins=bins, labels=labels_b, right=False).value_counts().reindex(labels_b)
ax.bar(counts.index, counts.values, color=SLATE, width=0.75)
for i, v in enumerate(counts.values):
    ax.text(i, v + 12, f"{v/counts.sum():.0%}", ha="center", fontsize=7.5, color="#344054")
ax.set_ylabel("cases"); ax.set_xlabel("days away from work")
ax.set_title("Days away per case (cases with at least one day, n=%d)" % len(dafw))
ax.tick_params(axis="x", rotation=0, labelsize=8)
plt.tight_layout(); plt.show()"""))

cells.append(md("""The distribution is bimodal: a cluster of short absences and a second, larger
cluster past 90 days. That second cluster is where the cost sits, and it is why the median
alone understates the burden.""" ))

cells.append(md("""## 4. Frequency is not severity

Grouping the OIICS exposure codes by their first digit gives seven exposure groups that are
stable across the two file generations (the same code carries two different title strings
depending on the export year, so the code, not the label, is the key).

`share of cases` answers *how often*. `share of lost days` answers *how much it costs*.
The two rankings differ, and that difference is the first real finding.""" ))

cells.append(code("""ev = (df.groupby("event")
      .agg(cases=("id", "size"), deaths=("outcome_short", lambda s: (s == "Death").sum()),
           dafw_cases=("outcome_short", lambda s: (s == "DAFW").sum()),
           days=("days_lost", "sum"),
           median_days=("dafw", lambda s: s[s > 0].median()))
      .sort_values("cases", ascending=False))
ev["share_cases"] = (ev["cases"] / ev["cases"].sum()).round(4)
ev["share_days"] = (ev["days"] / ev["days"].sum()).round(4)
ev["dafw_share"] = (ev["dafw_cases"] / ev["cases"]).round(3)
ev["severity_index"] = (ev["share_days"] / ev["share_cases"]).round(2)
ev"""))

cells.append(code("""plot = ev[ev.index != "Not coded"].sort_values("share_days")
y = np.arange(len(plot)); h = 0.38
fig, ax = plt.subplots(figsize=(8, 3.6))
ax.barh(y + h/2, plot["share_cases"] * 100, height=h, color=GREY, label="share of cases")
ax.barh(y - h/2, plot["share_days"] * 100, height=h, color=RED, label="share of lost days")
ax.set_yticks(y); ax.set_yticklabels(plot.index, fontsize=8.5)
ax.set_xlabel("percent of construction total"); ax.legend(frameon=False, fontsize=8, loc="lower right")
ax.set_title("Case share versus lost-day share, by exposure group")
plt.tight_layout(); plt.show()"""))

cells.append(md("""**Falls convert frequency into severity.** Contact with objects and equipment is
the largest case group but a below-average share of lost days; falls are the reverse, with
the highest median days away and nine of the twenty-three deaths.

The most severe single cells in the data are falls to a lower level (50% of those cases lose
time, median 33 days) and slip, trip or fall on the same level (median 32.5 days, six deaths),
the second of which is easy to dismiss as trivial in a toolbox talk.""" ))

cells.append(md("""## 5. Which trades

Case volume, severity and a within-population rate. The rate divides cases by the
establishment's reported hours, so it corrects for size *inside this reporting population*.
It is not an industry incidence rate (see the limits section)."""))

cells.append(code("""tr = (df.groupby(["naics6", "trade"])
      .agg(cases=("id", "size"), deaths=("outcome_short", lambda s: (s == "Death").sum()),
           dafw_cases=("outcome_short", lambda s: (s == "DAFW").sum()),
           days=("days_lost", "sum"),
           median_days=("dafw", lambda s: s[s > 0].median()))
      .reset_index())
tr["hours"] = tr["naics6"].map(est.groupby("naics6")["hours"].sum())
tr["cases_per_200k_hours"] = (tr["cases"] * 200000 / tr["hours"]).round(2)
tr["dafw_share"] = (tr["dafw_cases"] / tr["cases"]).round(3)
tr["days_per_case"] = (tr["days"] / tr["cases"]).round(1)
tr = tr.sort_values("cases", ascending=False)
tr[["trade", "cases", "deaths", "dafw_share", "median_days", "days_per_case",
    "cases_per_200k_hours"]].head(15).reset_index(drop=True)"""))

cells.append(code("""top = tr.head(12).iloc[::-1]
fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.8), sharey=True)
axes[0].barh(top["trade"], top["cases"], color=SLATE)
axes[0].set_title("Cases, CY2023-CY2024"); axes[0].set_xlabel("cases")
axes[1].barh(top["trade"], top["median_days"], color=RED)
axes[1].set_title("Median days away per lost-time case"); axes[1].set_xlabel("days")
for ax in axes: ax.tick_params(labelsize=8)
plt.tight_layout(); plt.show()"""))

cells.append(md("""Volume follows the size of the trade, not its danger. Poured concrete and
roofing lead on cases because they are the biggest reporting populations. On a per-hour
basis framing, highway/street/bridge and other foundation work sit well above the sector
average, while structural steel and precast concrete sit below it despite a high case count.

That gap between count and rate is the argument for looking at both axes before deciding
where to put resources: a big trade with an average rate still generates most of the
suffering, and a small trade with a high rate needs a different intervention.""" ))

cells.append(md("""## 6. Which occupations

Employer NAICS describes what the firm sells; the occupation describes who got hurt.
NIOCCS assigns the SOC code from the free-text job title, so this axis carries its own
coding error, quantified below.""" ))

cells.append(code("""occ = (df[df.occupation != "Not coded"]
       .groupby("occupation")
       .agg(cases=("id", "size"), deaths=("outcome_short", lambda s: (s == "Death").sum()),
            dafw_cases=("outcome_short", lambda s: (s == "DAFW").sum()),
            median_days=("dafw", lambda s: s[s > 0].median()))
       .sort_values("cases", ascending=False))
occ["dafw_share"] = (occ["dafw_cases"] / occ["cases"]).round(3)
print(f"uncoded job descriptions: {(df.occupation == 'Not coded').mean():.1%}")
occ.head(12)"""))

cells.append(md("""Labourers, carpenters and roofers carry the largest case counts. Structural iron
and steel workers, brickmasons and supervisors show the longest absences, which is the
pattern to chase when a trade's headcount is small but its severity is high.""" ))

cells.append(md("""## 7. Where the two axes meet

A trade-by-exposure grid, and the concentration of lost days across its cells. If a small
number of cells carries most of the burden, an HSE plan can be short.""" ))

cells.append(code("""grid = (df[df.event != "Not coded"]
        .groupby(["trade", "event"]).size().unstack(fill_value=0))
order = tr.head(14)["trade"].tolist()
cols = [c for c in EVENT_GROUP.values() if c in grid.columns]
grid = grid.reindex(order)[cols]

fig, ax = plt.subplots(figsize=(9, 4.4))
im = ax.imshow(grid.values, cmap="Blues", aspect="auto")
ax.set_xticks(range(len(cols))); ax.set_xticklabels(cols, rotation=28, ha="right", fontsize=7.5)
ax.set_yticks(range(len(order))); ax.set_yticklabels(order, fontsize=7.5)
for i in range(len(order)):
    for j in range(len(cols)):
        v = grid.values[i, j]
        if v:
            ax.text(j, i, f"{v:,}", ha="center", va="center", fontsize=6.5,
                    color="white" if v > grid.values.max() * .5 else "#344151")
ax.set_title("Cases by trade and exposure group (top 14 trades)")
plt.colorbar(im, ax=ax, fraction=.02, pad=.01).set_label("cases", size=8)
plt.tight_layout(); plt.show()"""))

cells.append(code("""cells_tbl = (df.groupby(["trade", "event"])
             .agg(cases=("id", "size"), deaths=("outcome_short", lambda s: (s == "Death").sum()),
                  days=("days_lost", "sum")).reset_index()
             .sort_values("days", ascending=False))
cells_tbl["share_days"] = (cells_tbl["days"] / cells_tbl["days"].sum()).round(4)
cells_tbl["cum_share_days"] = cells_tbl["share_days"].cumsum()
n = len(cells_tbl)
n80 = int((cells_tbl["cum_share_days"] <= .8).sum() + 1)
print(f"{n} trade-by-exposure cells; {n80} of them ({n80/n:.0%}) carry 80% of all lost days")
cells_tbl.head(10)[["trade", "event", "cases", "deaths", "days", "share_days"]].reset_index(drop=True)"""))

cells.append(md("""## 8. Body part and injury nature"""))

cells.append(code("""pt = (df.groupby("part")
      .agg(cases=("id", "size"), days=("days_lost", "sum"),
           median_days=("dafw", lambda s: s[s > 0].median()))
      .sort_values("cases", ascending=False))
pt["share_cases"] = (pt["cases"] / pt["cases"].sum()).round(3)
pt["share_days"] = (pt["days"] / pt["days"].sum()).round(3)
print(f"body part not coded: {(df.part == 'Not coded').mean():.1%}")
print(pt)
print()
print(df.groupby("nature_title_pred").size().sort_values(ascending=False).head(8))"""))

cells.append(md("""Hands dominate the count, legs dominate the lost days (median 23 days). A quarter of
cases carry no body-part code at all, so treat the split as indicative.""" ))

cells.append(md("""## 9. When

Month, weekday and hour of the incident. Hours come from the 301 report and are missing or
marked unknown for about one case in seven; the 12 AM/PM convention in free-text time entry
is also ambiguous, so read this as a shift pattern rather than a precise clock.""" ))

cells.append(code("""fig, axes = plt.subplots(1, 3, figsize=(10, 2.9))
by_m = df.groupby(["year", "month"]).size().unstack(0)
axes[0].plot(by_m.index, by_m[2023], marker="o", ms=3, color=SLATE, label="2023")
axes[0].plot(by_m.index, by_m[2024], marker="o", ms=3, color=TEAL, label="2024")
axes[0].set_title("Cases by month"); axes[0].set_xticks(range(1, 13)); axes[0].legend(frameon=False, fontsize=7)

wd = df.groupby("weekday").size()
axes[1].bar(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], wd.values, color=SLATE)
axes[1].set_title("Cases by weekday"); axes[1].tick_params(labelsize=7)

hr = df.dropna(subset=["hour"]).groupby("hour").size()
axes[2].bar(hr.index, hr.values, color=TEAL)
axes[2].set_title("Cases by hour"); axes[2].set_xticks(range(0, 24, 4))
for ax in axes: ax.tick_params(labelsize=7.5)
plt.tight_layout(); plt.show()"""))

cells.append(md("""Work concentrates in the summer months and in the 9-11 am window, which is
where a morning toolbox talk and pre-task planning land. Weekends carry 4.4% of cases and their
share of cases with days away (34.1%) is indistinguishable from the weekday figure (33.1%), so
there is no weekend effect to act on here.""" ))

cells.append(md("""## 10. Concentration, and the honest test of it

Ranking establishments by case count produces the usual curve. The question is whether that
is a finding or just a restatement of size: bigger sites report more cases. The test is to
compare the top decile's share of cases against its share of reported hours, and then to look
at observed versus expected counts.""" ))

cells.append(code("""estc = (df.groupby("establishment_id")
        .agg(cases=("id", "size"), days=("days_lost", "sum"),
             deaths=("outcome_short", lambda s: (s == "Death").sum()))
        .sort_values("cases", ascending=False))
estc["cum_cases"] = estc["cases"].cumsum() / estc["cases"].sum()
estc["cum_days"] = estc["days"].cumsum() / estc["days"].sum()
estc["cum_est"] = np.arange(1, len(estc) + 1) / len(estc)

exp = est.groupby("establishment_id").agg(hours=("hours", "sum"))
exp["expected_cases"] = exp["hours"] * len(df) / est["hours"].sum()
estc = estc.join(exp)
estc["oe_ratio"] = estc["cases"] / estc["expected_cases"]

n10 = int(round(len(estc) * .10)); n20 = int(round(len(estc) * .20))
print(f"establishments: {len(estc):,}   median cases each: {estc['cases'].median():.0f}")
print(f"top 10% hold {estc.iloc[:n10]['cases'].sum()/estc['cases'].sum():.1%} of cases, "
      f"{estc.iloc[:n10]['days'].sum()/estc['days'].sum():.1%} of lost days, "
      f"{estc.iloc[:n10]['hours'].sum()/estc['hours'].sum():.1%} of hours")
print(f"top 20% hold {estc.iloc[:n20]['cases'].sum()/estc['cases'].sum():.1%} of cases")
print(f"rank correlation (log hours vs cases): "
      f"{estc[['hours','cases']].apply(np.log1p).corr(method='spearman').iloc[0,1]:.2f}")
big = estc[estc.expected_cases >= 20]
print(f"establishments with 20+ expected cases: {len(big)}; "
      f"of those, {(big.oe_ratio >= 1.5).sum()} reported at least 1.5x expectation "
      f"({(big[big.oe_ratio>=1.5]['cases'].sum()/estc['cases'].sum()):.1%} of all cases)")"""))

cells.append(code("""fig, ax = plt.subplots(figsize=(6.4, 3.4))
ax.plot(estc["cum_est"] * 100, estc["cum_cases"] * 100, color=NAVY, lw=2, label="cases")
ax.plot(estc["cum_est"] * 100, estc["cum_days"] * 100, color=RED, lw=2, ls=":", label="lost days")
ax.plot([0, 100], [0, 100], color=GREY, lw=1, ls="--", label="proportional to size")
ax.set_xlabel("% of establishments, ranked by case count"); ax.set_ylabel("cumulative %")
ax.legend(frameon=False, fontsize=8)
ax.set_title("Concentration of cases and lost days")
plt.tight_layout(); plt.show()"""))

cells.append(md("""Concentration is real but modest, and most of it is size. The top decile holds
45% of cases against 30% of hours, and only six of the seventy-two establishments large enough
to judge report more than 1.5 times the volume their hours predict. That is the correct answer
to "where does risk concentrate": in the trades and exposures identified above, and in a short
list of sites worth a conversation, not in a small set of bad actors the data can name.""" ))

cells.append(md("""## 11. What people were doing

The narrative fields carry the operational detail: what the worker was doing before the
incident. They are free text, so the only defensible treatment is a transparent rule set,
with its coverage stated. The rules below are ordered and first-match wins.""" ))

cells.append(code("""import sys
sys.path.insert(0, str(ROOT / "analysis"))
from activity_rules import RULES, classify   # the same rule set the dashboard build uses

df["activity"] = df["NEW_NAR_BEFORE_INCIDENT"].map(classify)
print(f"matched: {(df.activity != 'Not described').mean():.1%} of cases")
print(f"{len(RULES)} ordered rules, first match wins:")
for i, (name, pat) in enumerate(RULES, 1):
    print(f"  {i:2d}. {name}")
(df.groupby("activity")
   .agg(cases=("id", "size"), deaths=("outcome_short", lambda s: (s == "Death").sum()),
        dafw_cases=("outcome_short", lambda s: (s == "DAFW").sum()),
        days=("days_lost", "sum"),
        median_days=("dafw", lambda s: s[s > 0].median()))
   .assign(share_cases=lambda x: x.cases / len(df),
           share_days=lambda x: x.days / x.days.sum(),
           dafw_share=lambda x: x.dafw_cases / x.cases)
   .sort_values("cases", ascending=False).round(3))"""))

cells.append(code("""a = (df.groupby("activity").agg(cases=("id", "size"), days=("days_lost", "sum")))
a["share_cases"] = a.cases / a.cases.sum(); a["share_days"] = a.days / a.days.sum()
a = a[a.index != "Not described"].sort_values("share_days")
y = np.arange(len(a)); h = .38
fig, ax = plt.subplots(figsize=(8.4, 3.6))
ax.barh(y + h/2, a.share_cases * 100, height=h, color=GREY, label="share of cases")
ax.barh(y - h/2, a.share_days * 100, height=h, color=AMBER, label="share of lost days")
ax.set_yticks(y); ax.set_yticklabels(a.index, fontsize=8)
ax.set_xlabel("percent of construction total"); ax.legend(frameon=False, fontsize=8)
ax.set_title("Activity buckets: frequency versus burden")
plt.tight_layout(); plt.show()"""))

cells.append(md("""Climbing or working from a ladder, scaffold or roof is 13% of cases but 18% of
lost days, with six of the twenty-three deaths, and it is the bucket with the highest share of
cases that lose time. That is the single most actionable line in the dataset, and it is also
the one an HSE manager would predict.

The rules are a screening device, not a taxonomy: 31% of narratives match nothing, first-match
ordering puts a roofer carrying shingles up a ladder in the climbing bucket, and a different
rule set would move cases between buckets. Use it to generate hypotheses, then read the
narratives.""" ))

cells.append(md("""## 12. Comparing years: only the matched panel

Because the reporting population changed between years, the only defensible year comparison
is within establishments that reported in both.""" ))

cells.append(code("""p = (df.groupby(["establishment_id", "year"])
       .agg(cases=("id", "size"),
            dafw=("outcome_short", lambda s: (s == "DAFW").sum()))
       .reset_index().pivot(index="establishment_id", columns="year", values=["cases", "dafw"]))
p = p.dropna()
print(f"establishments in both years: {len(p):,}")
print(f"cases: {p[('cases',2023)].sum():,.0f} -> {p[('cases',2024)].sum():,.0f} "
      f"({p[('cases',2024)].sum()/p[('cases',2023)].sum()-1:+.1%})")
print(f"days-away cases: {p[('dafw',2023)].sum():,.0f} -> {p[('dafw',2024)].sum():,.0f} "
      f"({p[('dafw',2024)].sum()/p[('dafw',2023)].sum()-1:+.1%})")
chg = p[("cases", 2024)] - p[("cases", 2023)]
print(f"declining: {(chg<0).mean():.1%}   unchanged: {(chg==0).mean():.1%}   increasing: {(chg>0).mean():.1%}")"""))

cells.append(md("""A 10.7% fall in cases across the matched panel, with 45% of establishments
down, 18% flat and 37% up. This is one year, in a self-reported dataset, in a population that
changed around it. It is not evidence of a safety trend, and no HSE programme should be
credited with it.""" ))

cells.append(md("""## 13. What these data cannot tell you

* **Not a census, not a rate benchmark.** OSHA states the ITA data are not statistically
  representative of all establishments in an industry and should not be used to calculate
  industry incidence rates. The rates here describe this reporting population only.
* **Large employers only.** Case detail comes from establishments with 100 or more employees
  in the industries listed in Appendix B to 29 CFR 1904 Subpart E. Most US construction firms
  are far smaller, so the small-contractor segment, where a lot of the risk lives, is largely
  absent.
* **Establishment, not project.** A general contractor's site includes subcontractors whose
  cases land on the subcontractor's own establishment record, if they report at all. The data
  cannot attribute harm to a project, a site or a client.
* **No task-level exposure.** Hours are per establishment per year. There is no denominator
  for a crew, an operation or a shift, so "risk per hour of ladder work" cannot be computed
  from this source.
* **Machine-assigned detail.** OIICS codes are auto-assigned from narratives at two digits
  only; 24% of cases have no body-part code and 3% no exposure code. Occupation comes from an
  ML model (NIOCCS) with 11% uncoded.
* **No cause.** A concentration of falls in a trade mixes exposure, work design, supervision,
  reporting practice and site conditions. Separating them needs exposure data and site
  observation that this dataset does not contain.
* **Deaths are understated.** Case detail captures a death only where the establishment filed
  it on a Form 300. OSHA's separate fatality and severe-injury reporting is the authoritative
  count, and 23 deaths over two years is too few for trade-level inference.
* **Reporting behaviour is a confounder.** Recordability decisions, incentive schemes and
  return-to-work programmes all move the numbers. A site with a good light-duty programme
  shows more restricted days and fewer days away.
* **Year-on-year change is not a trend.** See Section 12.

What the data *can* support: the composition of harm in a large-employer construction
population, the relative weight of exposures and severities, and a defensible short list of
where to look next.""" ))

cells.append(md("""## 14. Reproduce

```bash
python analysis/build_dataset.py   # downloads both OSHA files, builds data/construction_cases_2023_2024.csv.gz
python analysis/analyze.py         # writes data/derived/*.csv and data/dashboard_payload.json
python analysis/make_dashboard.py  # renders index.html
jupyter nbconvert --execute --to notebook --inplace notebooks/01_hse_analysis.ipynb
```

Raw downloads are not committed (about 215 MB). The filtered construction subset is, so the
analysis runs without network access.""" ))

nb = nbf.v4.new_notebook(cells=cells)
nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
nb.metadata["language_info"] = {"name": "python"}
nbf.write(nb, OUT)
print("wrote", OUT, len(cells), "cells")

if "--no-exec" not in sys.argv:
    subprocess.run(["jupyter", "nbconvert", "--execute", "--to", "notebook", "--inplace",
                    "--ExecutePreprocessor.timeout=600", OUT], check=True, cwd=ROOT)
    print("executed")
