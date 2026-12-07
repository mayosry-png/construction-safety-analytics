#!/usr/bin/env python3
"""
analyze.py - Aggregate the construction case-detail subset into analysis tables.

Inputs : data/construction_cases_2023_2024.csv.gz
         data/naics_construction_labels.csv
Outputs: data/derived/*.csv            analysis tables (notebook, README)
         data/dashboard_payload.json   aggregates consumed by index.html

Every number quoted in the project comes from this script; nothing is typed by hand.
"""
import json
import os
import re
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DER = os.path.join(DATA, "derived")
os.makedirs(DER, exist_ok=True)

OUTCOME = {"1": "Death", "2": "Days away from work", "3": "Job transfer or restriction",
           "4": "Other recordable case"}
OUTCOME_SHORT = {"1": "Death", "2": "DAFW", "3": "DJTR", "4": "Other"}

EVENT_GROUP = {
    "1": "Violence, animals, and other person-related incidents",
    "2": "Transportation and pedestrian incidents",
    "3": "Fires and explosions",
    "4": "Falls, slips, and trips",
    "5": "Exposure to harmful substances, environments, or electricity",
    "6": "Contact with objects and equipment",
    "7": "Overexertion and bodily reaction",
    "9": "Not coded",
}
NATURE_GROUP = {
    "1": "Traumatic injury (wounds, fractures, sprains, burns)",
    "2": "Systemic disease or condition",
    "3": "Infectious or parasitic disease",
    "4": "Neoplasm or tumour",
    "5": "Symptoms, signs, and ill-defined conditions",
    "6": "Mental disorder",
    "9": "Not coded",
}
PART_GROUP = {
    "1": "Head and face",
    "3": "Trunk (back, chest, abdomen, pelvis)",
    "4": "Upper extremities (arm, hand, wrist)",
    "5": "Lower extremities (leg, foot)",
    "8": "Multiple or other body parts",
    "9": "Not coded",
}

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from activity_rules import RULES as ACTIVITY_RULES, OTHER as ACTIVITY_OTHER, classify as classify_activity  # noqa: E402


def load():
    df = pd.read_csv(os.path.join(DATA, "construction_cases_2023_2024.csv.gz"),
                     dtype=str, low_memory=False)
    df["year"] = df["_year"].astype(int)
    df["outcome"] = df["incident_outcome"].map(OUTCOME).fillna("Unknown")
    df["outcome_short"] = df["incident_outcome"].map(OUTCOME_SHORT).fillna("Unknown")
    df["dafw"] = pd.to_numeric(df["dafw_num_away"], errors="coerce").fillna(0)
    df["djtr"] = pd.to_numeric(df["djtr_num_tr"], errors="coerce").fillna(0)
    df["days_away_or_restricted"] = df["dafw"] + df["djtr"]
    df["hours"] = pd.to_numeric(df["total_hours_worked"], errors="coerce")

    df["event_div"] = df["event_code_pred"].astype(str).str[0].map(EVENT_GROUP).fillna(EVENT_GROUP["9"])
    df["nature_div"] = df["nature_code_pred"].astype(str).str[0].map(NATURE_GROUP).fillna(NATURE_GROUP["9"])
    df["part_div"] = df["part_code_pred"].astype(str).str[0].map(PART_GROUP).fillna(PART_GROUP["9"])

    labels = pd.read_csv(os.path.join(DATA, "naics_construction_labels.csv"), dtype=str)
    df["naics6"] = df["naics_code"].astype(str).str[:6]
    df["trade"] = df["naics6"].map(dict(zip(labels["naics6"], labels["short_label"]))) \
        .fillna("Code not in the 2022 NAICS list (" + df["naics6"] + ")")

    occ = df["soc_description"].fillna("Not coded").replace({"Uncoded": "Not coded",
                                                             "Unclassified": "Not coded"})
    df["occupation"] = occ

    # CY2023 files use MM/DD/YYYY and HH:MM:SS.000; the CY2024 file uses DDMMMYYYY and H:MM
    d = pd.to_datetime(df["date_of_incident"], format="%m/%d/%Y", errors="coerce")
    alt = pd.to_datetime(df["date_of_incident"], format="%d%b%Y", errors="coerce")
    d = d.fillna(alt)
    df["month"] = d.dt.month
    df["weekday"] = d.dt.dayofweek
    df["hour"] = pd.to_numeric(
        df["time_of_incident"].astype(str).str.extract(r"^\s*(\d{1,2})")[0], errors="coerce")
    df.loc[(df["hour"] < 0) | (df["hour"] > 23), "hour"] = np.nan
    df.loc[df["time_unknown"].astype(str).str.strip() == "1", "hour"] = np.nan

    df["activity"] = df["NEW_NAR_BEFORE_INCIDENT"].map(classify_activity)
    return df


def agg_table(df, by):
    d = df.assign(
        is_death=(df["outcome"] == "Death").astype(int),
        is_dafw=(df["outcome"] == "Days away from work").astype(int),
        is_djtr=(df["outcome"] == "Job transfer or restriction").astype(int),
        is_other=(df["outcome"] == "Other recordable case").astype(int),
        dafw_pos=df["dafw"].where(df["dafw"] > 0),
    )
    g = d.groupby(by, dropna=False)
    out = g.agg(cases=("id", "size"), deaths=("is_death", "sum"), dafw_cases=("is_dafw", "sum"),
                djtr_cases=("is_djtr", "sum"), other_cases=("is_other", "sum"),
                days_away=("dafw", "sum"), days_restricted=("djtr", "sum"),
                days_away_or_restricted=("days_away_or_restricted", "sum"),
                median_days_away=("dafw_pos", "median"), p90_days_away=("dafw_pos", lambda s: s.quantile(0.9)))
    out = out.reset_index()
    out["share_cases"] = out["cases"] / out["cases"].sum()
    out["share_days"] = out["days_away_or_restricted"] / out["days_away_or_restricted"].sum()
    out["dafw_share"] = out["dafw_cases"] / out["cases"]
    out["serious_share"] = (out["deaths"] + out["dafw_cases"]) / out["cases"]
    return out.sort_values("cases", ascending=False)


def main():
    df = load()
    est = (df.sort_values("year").drop_duplicates(["establishment_id", "year"])
             [["establishment_id", "year", "hours", "naics6"]])
    total_hours = est["hours"].sum()
    total_fte = total_hours / 2000.0

    def kpi_block(sub, hours):
        return {
            "cases": int(len(sub)),
            "establishments": int(sub["establishment_id"].nunique()),
            "hours": float(hours),
            "fte_years": float(hours / 2000),
            "deaths": int((sub["outcome"] == "Death").sum()),
            "dafw_cases": int((sub["outcome"] == "Days away from work").sum()),
            "djtr_cases": int((sub["outcome"] == "Job transfer or restriction").sum()),
            "other_cases": int((sub["outcome"] == "Other recordable case").sum()),
            "days_away": float(sub["dafw"].sum()),
            "days_restricted": float(sub["djtr"].sum()),
            "median_days_away_dafw": float(sub.loc[sub["dafw"] > 0, "dafw"].median()),
            "p90_days_away_dafw": float(sub.loc[sub["dafw"] > 0, "dafw"].quantile(0.90)),
            "share_dafw_or_worse": float(sub["outcome"].isin(["Death", "Days away from work"]).mean()),
            "case_rate_per_200k_hours": float(len(sub) * 200000 / hours),
            "dart_rate_per_200k_hours": float(sub["outcome"].isin(
                ["Death", "Days away from work", "Job transfer or restriction"]).sum() * 200000 / hours),
        }

    kpi = kpi_block(df, total_hours)
    kpi["establishment_years"] = int(len(est))
    kpi["event_coded_share"] = float(df["event_code_pred"].notna().mean())
    kpi["part_coded_share"] = float(df["part_code_pred"].notna().mean())
    kpi["occupation_coded_share"] = float((df["occupation"] != "Not coded").mean())
    kpi["activity_matched_share"] = float((df["activity"] != ACTIVITY_OTHER).mean())
    kpi_year = {str(y): kpi_block(sub, est.loc[est["year"] == y, "hours"].sum())
                for y, sub in df.groupby("year")}

    # ---- severity mix
    sev = agg_table(df, ["year", "outcome_short"])
    sev.to_csv(os.path.join(DER, "severity_mix.csv"), index=False)

    # ---- trades
    trade = agg_table(df, ["naics6", "trade"])
    trade["hours"] = trade["naics6"].map(est.groupby("naics6")["hours"].sum())
    trade["fte_years"] = trade["hours"] / 2000
    trade["cases_per_200k_hours"] = trade["cases"] * 200000 / trade["hours"]
    trade["dart_per_200k_hours"] = (trade["dafw_cases"] + trade["djtr_cases"] + trade["deaths"]) \
        * 200000 / trade["hours"]
    trade["days_per_case"] = trade["days_away_or_restricted"] / trade["cases"]
    trade = trade.sort_values("cases", ascending=False)
    trade.to_csv(os.path.join(DER, "by_trade.csv"), index=False)

    # ---- occupations
    occ = agg_table(df, ["occupation"])
    occ = occ[occ["cases"] >= 50].sort_values("cases", ascending=False)
    occ.to_csv(os.path.join(DER, "by_occupation.csv"), index=False)

    # ---- events, nature, body part
    ev = agg_table(df, ["event_div"])
    ev.to_csv(os.path.join(DER, "by_event_group.csv"), index=False)

    # detailed event codes: same code appears with two title vintages, keep the modal title
    modal = (df.dropna(subset=["event_code_pred"])
               .groupby(["event_code_pred", "event_title_pred"]).size()
               .reset_index(name="n").sort_values("n", ascending=False)
               .drop_duplicates("event_code_pred").set_index("event_code_pred")["event_title_pred"])
    evd = agg_table(df.assign(event_code=df["event_code_pred"].fillna("Not coded")), ["event_code"])
    evd["event_title"] = evd["event_code"].map(modal).fillna("Not coded")
    evd.to_csv(os.path.join(DER, "by_event_detail.csv"), index=False)

    nat = agg_table(df, ["nature_div"])
    nat.to_csv(os.path.join(DER, "by_nature_group.csv"), index=False)
    part = agg_table(df, ["part_div"])
    part.to_csv(os.path.join(DER, "by_body_part_group.csv"), index=False)

    # ---- activity buckets
    act = agg_table(df, ["activity"])
    act.to_csv(os.path.join(DER, "by_activity.csv"), index=False)
    act_ev = agg_table(df, ["activity", "event_div"])
    act_ev.to_csv(os.path.join(DER, "activity_event.csv"), index=False)

    # ---- trade x event
    te = agg_table(df, ["trade", "event_div"])
    te.to_csv(os.path.join(DER, "trade_event_matrix.csv"), index=False)

    # ---- days-away distribution
    dd = df.loc[df["dafw"] > 0, "dafw"]
    bins = [0, 1, 3, 5, 10, 20, 30, 60, 90, 180, 10 ** 6]
    blabels = ["1 day", "2-3 days", "4-5 days", "6-10 days", "11-20 days", "21-30 days",
               "31-60 days", "61-90 days", "91-180 days", "180+ days"]
    dist = (pd.cut(dd, bins=bins, labels=blabels, right=True)
              .value_counts().reindex(blabels).rename_axis("bucket").reset_index(name="cases"))
    dist["share"] = dist["cases"] / dist["cases"].sum()
    dist.to_csv(os.path.join(DER, "days_away_distribution.csv"), index=False)

    # ---- seasonality, weekday, hour
    season = df.groupby(["year", "month"]).size().rename("cases").reset_index()
    season.to_csv(os.path.join(DER, "seasonality.csv"), index=False)
    wd = df.groupby("weekday").size().rename("cases").reset_index()
    wd["weekday_name"] = wd["weekday"].map(dict(enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])))
    wd.to_csv(os.path.join(DER, "weekday.csv"), index=False)
    hr = df.dropna(subset=["hour"]).groupby("hour").size().rename("cases").reset_index()
    hr.to_csv(os.path.join(DER, "hour_of_day.csv"), index=False)

    # ---- establishment concentration
    estc = (df.groupby("establishment_id")
              .agg(cases=("id", "size"), days=("days_away_or_restricted", "sum"),
                   deaths=("outcome", lambda s: int((s == "Death").sum())))
              .sort_values("cases", ascending=False))
    estc["cum_cases"] = estc["cases"].cumsum() / estc["cases"].sum()
    estc["cum_days"] = estc["days"].cumsum() / estc["days"].sum()
    estc["cum_est"] = np.arange(1, len(estc) + 1) / len(estc)
    curve = estc.iloc[np.unique(np.linspace(0, len(estc) - 1, 150).astype(int))]
    curve.to_csv(os.path.join(DER, "establishment_concentration.csv"), index=False)

    # exposure per establishment, to test whether case concentration is just size
    est_exp = (est.groupby("establishment_id")
                  .agg(hours=("hours", "sum"), years=("year", "nunique")))
    est_exp["expected_cases"] = est_exp["hours"] * (len(df) / total_hours)
    est_all = estc.join(est_exp, how="left")
    est_all["oe_ratio"] = est_all["cases"] / est_all["expected_cases"]
    rho = est_all[["hours", "cases"]].apply(lambda s: np.log1p(s)).corr(method="spearman").iloc[0, 1]
    n10 = max(1, int(round(len(estc) * 0.10)))
    n20 = max(1, int(round(len(estc) * 0.20)))
    top10_ids = estc.index[:n10]
    high_oe = est_all[(est_all["expected_cases"] >= 20) & (est_all["oe_ratio"] >= 1.5)]
    conc = {
        "establishments": int(len(estc)),
        "top10pct_share_cases": float(estc.iloc[:n10]["cases"].sum() / estc["cases"].sum()),
        "top10pct_share_days": float(estc.iloc[:n10]["days"].sum() / estc["days"].sum()),
        "top10pct_share_hours": float(est_all.loc[top10_ids, "hours"].sum() / est_all["hours"].sum()),
        "top20pct_share_cases": float(estc.iloc[:n20]["cases"].sum() / estc["cases"].sum()),
        "top20pct_share_days": float(estc.iloc[:n20]["days"].sum() / estc["days"].sum()),
        "share_est_one_case": float((estc["cases"] == 1).mean()),
        "share_est_10plus": float((estc["cases"] >= 10).mean()),
        "median_cases_per_est": float(estc["cases"].median()),
        "mean_cases_per_est": float(estc["cases"].mean()),
        "max_cases_one_est": int(estc["cases"].max()),
        "share_est_with_death": float((estc["deaths"] > 0).mean()),
        "spearman_log_hours_cases": float(rho),
        "n_est_expected20": int((est_all["expected_cases"] >= 20).sum()),
        "n_est_high_ratio": int(len(high_oe)),
        "share_cases_in_high_ratio_est": float(high_oe["cases"].sum() / estc["cases"].sum()),
    }
    est_all.reset_index().to_csv(os.path.join(DER, "establishment_rates.csv"), index=False)

    cells = te.sort_values("days_away_or_restricted", ascending=False).copy()
    cells["cum_share_days"] = cells["days_away_or_restricted"].cumsum() / cells["days_away_or_restricted"].sum()
    cells["cum_share_cases"] = cells["cases"].cumsum() / cells["cases"].sum()
    cells["rank"] = np.arange(1, len(cells) + 1)
    cells["cell_share"] = cells["rank"] / len(cells)
    cells.to_csv(os.path.join(DER, "trade_event_pareto.csv"), index=False)
    n_cells = len(cells)
    top10_cells_share = float(cells.iloc[:max(1, int(round(n_cells * 0.10)))]["days_away_or_restricted"].sum()
                              / cells["days_away_or_restricted"].sum())
    n_cells_80 = int((cells["cum_share_days"] <= 0.80).sum() + 1)

    # ---- matched panel across years
    p = (df.groupby(["establishment_id", "year"])
           .agg(cases=("id", "size"),
                dafw=("outcome", lambda s: int((s == "Days away from work").sum())),
                days=("days_away_or_restricted", "sum")).reset_index())
    wide = p.pivot(index="establishment_id", columns="year", values=["cases", "dafw", "days"]).dropna()
    panel = {
        "establishments_in_both_years": int(len(wide)),
        "cases_2023": float(wide[("cases", 2023)].sum()),
        "cases_2024": float(wide[("cases", 2024)].sum()),
        "change_pct": float((wide[("cases", 2024)].sum() / wide[("cases", 2023)].sum() - 1) * 100),
        "share_declining": float((wide[("cases", 2024)] < wide[("cases", 2023)]).mean()),
        "share_increasing": float((wide[("cases", 2024)] > wide[("cases", 2023)]).mean()),
        "share_unchanged": float((wide[("cases", 2024)] == wide[("cases", 2023)]).mean()),
        "dafw_2023": float(wide[("dafw", 2023)].sum()),
        "dafw_2024": float(wide[("dafw", 2024)].sum()),
        "dafw_change_pct": float((wide[("dafw", 2024)].sum() / wide[("dafw", 2023)].sum() - 1) * 100),
    }
    wide.reset_index().to_csv(os.path.join(DER, "matched_panel.csv"), index=False)

    # ---- deaths
    deaths = df[df["outcome"] == "Death"][["year", "trade", "event_div", "event_title_pred",
                                           "nature_div", "part_div", "occupation", "activity", "state"]]
    deaths.to_csv(os.path.join(DER, "deaths.csv"), index=False)
    death_by_event = (df[df["outcome"] == "Death"]["event_div"].value_counts()
                        .rename("deaths").reset_index())
    death_by_event.columns = ["event_div", "deaths"]
    death_by_event.to_csv(os.path.join(DER, "deaths_by_event.csv"), index=False)

    # ---- dashboard payload
    cube = (df.groupby(["trade", "event_div", "year"])
              .agg(cases=("id", "size"),
                   deaths=("outcome", lambda s: int((s == "Death").sum())),
                   dafw=("outcome", lambda s: int((s == "Days away from work").sum())),
                   djtr=("outcome", lambda s: int((s == "Job transfer or restriction").sum())),
                   other=("outcome", lambda s: int((s == "Other recordable case").sum())),
                   days=("days_away_or_restricted", "sum"),
                   dafw_days=("dafw", "sum"),
                   median_days=("dafw", lambda s: s[s > 0].median()))
              .reset_index())
    cube.to_csv(os.path.join(DER, "cube_trade_event_year.csv"), index=False)
    occ_cube = (df[df["occupation"] != "Not coded"]
                .groupby(["occupation", "event_div", "year"])
                .agg(cases=("id", "size"),
                     deaths=("outcome", lambda s: int((s == "Death").sum())),
                     dafw=("outcome", lambda s: int((s == "Days away from work").sum())),
                     djtr=("outcome", lambda s: int((s == "Job transfer or restriction").sum())),
                     days=("days_away_or_restricted", "sum")).reset_index())

    payload = {
        "kpi": kpi,
        "kpi_year": kpi_year,
        "cube": cube.to_dict(orient="records"),
        "occ_cube": occ_cube.to_dict(orient="records"),
        "panel": panel,
        "severity": sev.to_dict(orient="records"),
        "days_dist": dist.to_dict(orient="records"),
        "seasonality": season.to_dict(orient="records"),
        "weekday": wd.to_dict(orient="records"),
        "hour": hr.to_dict(orient="records"),
        "body_part": part.to_dict(orient="records"),
        "nature": nat.to_dict(orient="records"),
        "event_group": ev.to_dict(orient="records"),
        "event_detail": evd.to_dict(orient="records"),
        "activity": act.to_dict(orient="records"),
        "deaths_by_event": death_by_event.to_dict(orient="records"),
        "curve": curve[["cum_est", "cum_cases", "cum_days"]].round(4).to_dict(orient="records"),
        "trade_meta": trade[["trade", "naics6", "hours", "fte_years", "cases",
                             "cases_per_200k_hours"]].to_dict(orient="records"),
        "pareto": {"cells_total": int(n_cells), "cells_for_80pct_days": n_cells_80,
                   "top10pct_cells_share_days": top10_cells_share},
    }
    # exact days-away values, so the dashboard can compute medians for any filter
    trades_order = list(trade["trade"])
    events_order = list(EVENT_GROUP.values())
    t_idx = {t: i for i, t in enumerate(trades_order)}
    e_idx = {e: i for i, e in enumerate(events_order)}
    y_idx = {"2023": 0, "2024": 1}
    pts = df.loc[df["dafw"] > 0, ["trade", "event_div", "year", "dafw"]]
    payload["dafw_points"] = [[t_idx[t], e_idx[e], y_idx[str(y)], int(d)]
                              for t, e, y, d in pts.itertuples(index=False)]
    payload["trades_order"] = trades_order
    payload["events_order"] = events_order
    tyh = est.groupby(["naics6", "year"])["hours"].sum().reset_index()
    tyh["trade"] = tyh["naics6"].map(dict(zip(trade["naics6"], trade["trade"])))
    payload["trade_year_hours"] = [{"trade": r.trade, "year": str(int(r.year)),
                                    "hours": float(r.hours)}
                                   for r in tyh.itertuples(index=False)]
    payload["concentration"] = conc
    with open(os.path.join(DATA, "dashboard_payload.json"), "w") as f:
        json.dump(payload, f, indent=1, default=float)

    print(json.dumps({"kpi": kpi, "kpi_year": kpi_year, "concentration": conc,
                      "panel": panel, "pareto": payload["pareto"]}, indent=1))
    print("\nTop trades:\n", trade[["trade", "cases", "deaths", "dafw_share", "days_away_or_restricted",
                                    "cases_per_200k_hours", "median_days_away"]].head(12).to_string())
    print("\nEvent groups:\n", ev[["event_div", "cases", "share_cases", "deaths", "dafw_share",
                                   "share_days", "median_days_away"]].to_string())
    print("\nEvent detail:\n", evd[["event_code", "event_title", "cases", "deaths", "dafw_share",
                                    "share_days", "median_days_away"]].head(12).to_string())
    print("\nActivity:\n", act[["activity", "cases", "share_cases", "deaths", "dafw_share",
                                "share_days", "median_days_away"]].to_string())
    print("\nOccupation:\n", occ[["occupation", "cases", "deaths", "dafw_share",
                                  "median_days_away"]].head(12).to_string())
    print("\nBody part:\n", part[["part_div", "cases", "share_cases", "share_days",
                                  "median_days_away"]].to_string())
    print("\nDays dist:\n", dist.to_string())
    print("\nSeasonality:\n", season.pivot(index="month", columns="year", values="cases").to_string())
    print("\nWeekday:\n", wd.to_string())
    print("\nHour:\n", hr.head(20).to_string())
    print("\nDeaths by event:\n", death_by_event.to_string())


if __name__ == "__main__":
    main()
