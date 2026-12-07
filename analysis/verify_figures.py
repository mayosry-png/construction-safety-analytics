#!/usr/bin/env python3
"""verify_figures.py - recompute every figure quoted in README.md and check it appears there.

A light regression test: if a data refresh or a code change moves a number, the README fails
this check instead of going quietly stale.

Run: python analysis/verify_figures.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
from activity_rules import classify  # noqa: E402

readme = (ROOT / "README.md").read_text()
df = pd.read_csv(ROOT / "data/construction_cases_2023_2024.csv.gz", dtype=str, low_memory=False)
EVENT = {"1": "violence", "2": "transport", "3": "fires", "4": "falls", "5": "exposure",
         "6": "contact", "7": "overexertion"}

df["year"] = df._year.astype(int)
df["n6"] = df.naics_code.astype(str).str[:6]
df["dafw"] = pd.to_numeric(df.dafw_num_away, errors="coerce").fillna(0)
df["djtr"] = pd.to_numeric(df.djtr_num_tr, errors="coerce").fillna(0)
df["days"] = df.dafw + df.djtr
df["hours"] = pd.to_numeric(df.total_hours_worked, errors="coerce")
df["ev"] = df.event_code_pred.astype(str).str[0].map(EVENT).fillna("nc")
est = df.sort_values("year").drop_duplicates(["establishment_id", "year"])
H = est.hours.sum()

checks = []


def chk(label, value, fmt="{}"):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    checks.append((label, fmt.format(value)))


# headline scope
chk("cases", len(df), "{:,}")
chk("establishments", df.establishment_id.nunique(), "{:,}")
chk("establishment-years", len(est), "{:,}")
chk("hours (bn)", H / 1e9, "{:.2f}")
chk("FTE-years (m)", H / 2000 / 1e6, "{:.2f}")
for code, label in [("1", "deaths"), ("2", "DAFW cases"), ("3", "DJTR cases"), ("4", "other cases")]:
    chk(label, (df.incident_outcome == code).sum(), "{:,}")
chk("days away", df.dafw.sum(), "{:,.0f}")
chk("days restricted", df.djtr.sum(), "{:,.0f}")
chk("median days away", df.loc[df.dafw > 0, "dafw"].median(), "{:.0f}")
chk("p90 days away", df.loc[df.dafw > 0, "dafw"].quantile(.9), "{:.0f}")
chk("max days away", df.dafw.max(), "{:.0f}")
chk("share days away or death", df.incident_outcome.isin(["1", "2"]).mean(), "{:.1%}")
chk("share over 30 days", (df.loc[df.dafw > 0, "dafw"] > 30).mean(), "{:.0%}")
for y in (2023, 2024):
    chk(f"{y} cases", (df.year == y).sum(), "{:,}")
    chk(f"{y} establishments", df[df.year == y].establishment_id.nunique(), "{:,}")

# exposure groups
g = df.groupby("ev").agg(cases=("id", "size"), days=("days", "sum"),
                         deaths=("incident_outcome", lambda s: (s == "1").sum()),
                         dafw=("incident_outcome", lambda s: (s == "2").sum()),
                         med=("dafw", lambda s: s[s > 0].median()))
g["sc"] = g.cases / g.cases.sum()
g["sd"] = g.days / g.days.sum()
for k in ["contact", "falls", "overexertion", "exposure", "transport", "nc", "violence", "fires"]:
    r = g.loc[k]
    chk(f"{k} cases", r.cases, "{:,}")
    chk(f"{k} share of cases", r.sc, "{:.1%}")
    chk(f"{k} share of days", r.sd, "{:.1%}")
    chk(f"{k} median days", r.med, "{:g}")
    chk(f"{k} deaths", r.deaths, "{:g}")
for k in ["falls", "overexertion", "contact"]:
    chk(f"{k} severity index", g.loc[k, "sd"] / g.loc[k, "sc"], "{:.2f}")

for code, label in [("41", "fall to lower level"), ("43", "fall on same level")]:
    s = df[df.event_code_pred == code]
    chk(label + " cases", len(s), "{:,}")
    chk(label + " share losing time", (s.incident_outcome == "2").mean(), "{:.1%}")
    chk(label + " median", s.loc[s.dafw > 0, "dafw"].median(), "{:g}")
    chk(label + " deaths", (s.incident_outcome == "1").sum(), "{:g}")

# trades
tr = df.groupby("n6").agg(cases=("id", "size"), days=("days", "sum"),
                          deaths=("incident_outcome", lambda s: (s == "1").sum()),
                          dafw=("incident_outcome", lambda s: (s == "2").sum()),
                          med=("dafw", lambda s: s[s > 0].median()))
tr["hours"] = tr.index.map(est.groupby("n6").hours.sum())
tr["rate"] = tr.cases * 200000 / tr.hours
for n6 in ["238110", "238160", "237310", "238130", "238120", "238140", "238220", "238210"]:
    r = tr.loc[n6]
    chk(f"{n6} cases", r.cases, "{:,}")
    chk(f"{n6} deaths", r.deaths, "{:g}")
    chk(f"{n6} share losing time", r.dafw / r.cases, "{:.1%}")
    chk(f"{n6} median days", r.med, "{:g}")
    chk(f"{n6} rate", r.rate, "{:.2f}")
chk("sector rate", len(df) * 200000 / H, "{:.2f}")

# occupations
occ = df.soc_description.fillna("Not coded").replace({"Uncoded": "Not coded"})
chk("uncoded occupations", (occ == "Not coded").mean(), "{:.1%}")
counted = 0
for name, n in occ.value_counts().items():
    if name == "Not coded":
        continue
    if counted >= 4:
        break
    chk("occupation count " + name[:22], n, "{:,}")
    counted += 1
for name in ["Structural Iron and Steel Workers", "Brickmasons and Blockmasons",
             "First-Line Supervisors of Construction Trades and Extraction Workers"]:
    s = df[occ == name]
    chk("occupation median " + name[:18], s.loc[s.dafw > 0, "dafw"].median(), "{:g}")

# activity buckets
df["act"] = df.NEW_NAR_BEFORE_INCIDENT.map(classify)
a = df.groupby("act").agg(cases=("id", "size"), days=("days", "sum"),
                          deaths=("incident_outcome", lambda s: (s == "1").sum()),
                          dafw=("incident_outcome", lambda s: (s == "2").sum()),
                          med=("dafw", lambda s: s[s > 0].median()))
a["sc"] = a.cases / a.cases.sum()
a["sd"] = a.days / a.days.sum()
chk("activity matched", (df.act != "Not described").mean(), "{:.1%}")
for name in a.index:
    r = a.loc[name]
    tag = name[:24]
    chk("activity cases " + tag, r.cases, "{:,}")
    chk("activity share " + tag, r.sc, "{:.1%}")
    chk("activity days " + tag, r.sd, "{:.1%}")
    chk("activity time-lost share " + tag, r.dafw / r.cases, "{:.1%}")
    chk("activity median " + tag, r.med, "{:g}")
    chk("activity deaths " + tag, r.deaths, "{:g}")

# concentration
estc = (df.groupby("establishment_id")
          .agg(cases=("id", "size"), days=("days", "sum")).sort_values("cases", ascending=False))
estc["hours"] = estc.index.map(est.groupby("establishment_id").hours.sum())
estc["exp_cases"] = estc.hours * len(df) / H
n10, n20 = int(round(len(estc) * .1)), int(round(len(estc) * .2))
chk("top10 share of cases", estc.iloc[:n10].cases.sum() / estc.cases.sum(), "{:.1%}")
chk("top10 share of days", estc.iloc[:n10].days.sum() / estc.days.sum(), "{:.1%}")
chk("top10 share of hours", estc.iloc[:n10].hours.sum() / estc.hours.sum(), "{:.1%}")
chk("single-case establishments", (estc.cases == 1).mean(), "{:.1%}")
chk("ten-plus establishments", (estc.cases >= 10).mean(), "{:.1%}")
big = estc[estc.exp_cases >= 20]
chk("establishments with 20+ expected", len(big), "{:,}")
chk("establishments above 1.5x", (big.cases / big.exp_cases >= 1.5).sum(), "{:,}")
chk("rank correlation", estc[["hours", "cases"]].apply(np.log1p).corr(method="spearman").iloc[0, 1],
    "{:.2f}")

# trade x exposure cells
cells = (df.groupby(["n6", "ev"])
           .agg(cases=("id", "size"), days=("days", "sum"),
                deaths=("incident_outcome", lambda s: (s == "1").sum()))
           .sort_values("days", ascending=False))
cum = (cells.days / cells.days.sum()).cumsum()
n80 = int((cum <= .8).sum() + 1)
chk("cells", len(cells), "{:,}")
chk("cells carrying 80% of days", n80, "{:,}")
chk("cells carrying 80% of days (pct)", n80 / len(cells), "{:.0%}")
chk("largest cell cases", cells.iloc[0].cases, "{:,}")
chk("largest cell days", cells.iloc[0].days, "{:,.0f}")

# timing
d = pd.to_datetime(df.date_of_incident, format="%m/%d/%Y", errors="coerce").fillna(
    pd.to_datetime(df.date_of_incident, format="%d%b%Y", errors="coerce"))
df["month"], df["wd"] = d.dt.month, d.dt.dayofweek
df["hour"] = pd.to_numeric(df.time_of_incident.astype(str).str.extract(r"^\s*(\d{1,2})")[0],
                           errors="coerce")
df.loc[df.time_unknown.astype(str).str.strip() == "1", "hour"] = np.nan
m = df.groupby("month").size()
chk("August cases", m.loc[8], "{:,}")
chk("December cases", m.loc[12], "{:,}")
chk("share 09-11", df.hour.between(9, 11).sum() / df.hour.notna().sum(), "{:.1%}")
chk("weekend share", (df.wd >= 5).mean(), "{:.1%}")
chk("share without a usable time", df.hour.isna().mean(), "{:.1%}")

# matched panel
p = df.groupby(["establishment_id", "year"]).size().unstack().dropna()
chk("panel establishments", len(p), "{:,}")
chk("panel cases 2023", p[2023].sum(), "{:,.0f}")
chk("panel cases 2024", p[2024].sum(), "{:,.0f}")
chk("panel change", p[2024].sum() / p[2023].sum() - 1, "{:+.1%}")
chk("panel declining", (p[2024] < p[2023]).mean(), "{:.1%}")
chk("panel flat", (p[2024] == p[2023]).mean(), "{:.1%}")
chk("panel increasing", (p[2024] > p[2023]).mean(), "{:.1%}")

# coding coverage
chk("no body-part code", df.part_code_pred.isna().mean(), "{:.1%}")
chk("no exposure code", df.event_code_pred.isna().mean(), "{:.1%}")

missing = [(label, value) for label, value in checks if value not in readme]
print(f"checked {len(checks)} figures against README.md")
if missing:
    print(f"MISSING {len(missing)}:")
    for label, value in missing:
        print(f"  {label:42s} -> '{value}'")
    sys.exit(1)
print("all figures found in README.md")
