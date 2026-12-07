#!/usr/bin/env python3
"""make_labels.py - build data/naics_construction_labels.csv from the official NAICS structure.

Source: US Census Bureau, 2022 NAICS structure,
        https://www.census.gov/naics/2022NAICS/2022_NAICS_Structure.xlsx

The ITA files carry an employer-typed industry_description that varies between establishments for
the same code ("Footing and foundation concrete contractors", "Concrete pouring", ...), so the
6-digit NAICS code is the stable key and the official title is the label.
"""
import os
import re
import urllib.request

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw")
DATA = os.path.join(ROOT, "data")
URL = "https://www.census.gov/naics/2022NAICS/2022_NAICS_Structure.xlsx"
UA = "Mozilla/5.0 (compatible; hse-analytics/1.0)"


def fetch():
    os.makedirs(RAW, exist_ok=True)
    path = os.path.join(RAW, "2022_NAICS_Structure.xlsx")
    if not os.path.exists(path):
        req = urllib.request.Request(URL, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
            f.write(r.read())
    return path


def main():
    path = fetch()
    raw = pd.read_excel(path, header=None, skiprows=3, usecols=[1, 2])
    raw.columns = ["code", "title"]
    raw = raw.dropna(subset=["code", "title"])
    raw["code"] = raw["code"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    raw["title"] = raw["title"].astype(str).str.replace("\u00a0", " ").str.strip()
    six = raw[raw["code"].str.fullmatch(r"\d{6}") & raw["code"].str.startswith("23")].copy()
    six["title"] = six["title"].str.replace(r"\s*[T*]+\s*$", "", regex=True).str.strip()
    six["short_label"] = six["title"].str.replace(r"\s+Contractors?$", "", flags=re.I)
    dups = six["short_label"].duplicated(keep=False)
    six.loc[dups, "short_label"] = six.loc[dups, "title"]
    six = six.sort_values("code")
    out = six[["code", "title", "short_label"]].rename(
        columns={"code": "naics6", "title": "official_label"})
    dest = os.path.join(DATA, "naics_construction_labels.csv")
    out.to_csv(dest, index=False)
    print(f"wrote {dest}: {len(out)} construction codes")


if __name__ == "__main__":
    main()
