#!/usr/bin/env python3
"""
build_dataset.py - Download OSHA ITA case-detail data and build the construction subset.

Source (public, no key required):
  https://www.osha.gov/Establishment-Specific-Injury-and-Illness-Data
  CY2023 case detail: /sites/default/largefiles/ITA_Case_Detail_Data_2023_through_12-31-2023OIICS.zip
  CY2024 case detail: /sites/default/files/ITA_Case_Detail_Data_2024_through_12-31-2025.zip

Output:
  data/construction_cases_2023_2024.csv.gz  - one row per recordable case at a
      construction establishment (NAICS 23xxxx), selected columns, both years.
  data/ita_benchmark.csv                    - per year: case counts and hours for
      construction vs all industries, for context.

Run:  python analysis/build_dataset.py
"""
import csv
import gzip
import io
import os
import sys
import urllib.request
import zipfile

RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "raw")
DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

SOURCES = {
    2023: ("ITA_Case_Detail_Data_2023_through_12-31-2023OIICS.zip",
           "https://www.osha.gov/sites/default/largefiles/ITA_Case_Detail_Data_2023_through_12-31-2023OIICS.zip"),
    2024: ("ITA_Case_Detail_Data_2024_through_12-31-2025.zip",
           "https://www.osha.gov/sites/default/files/ITA_Case_Detail_Data_2024_through_12-31-2025.zip"),
}

KEEP = [
    "_year",
    "id", "establishment_id", "state", "naics_code", "naics_year", "industry_description",
    "establishment_type", "size", "annual_average_employees", "total_hours_worked",
    "case_number", "job_description", "soc_code", "soc_description", "soc_reviewed",
    "soc_probability", "date_of_incident", "incident_outcome", "dafw_num_away",
    "djtr_num_tr", "type_of_incident", "time_of_incident", "time_unknown",
    "nature_code_pred", "nature_title_pred", "part_code_pred", "part_title_pred",
    "event_code_pred", "event_title_pred", "source_code_pred", "source_title_pred",
    "NEW_NAR_BEFORE_INCIDENT", "NEW_NAR_WHAT_HAPPENED", "NEW_INCIDENT_LOCATION",
]


def fetch(name, url):
    os.makedirs(RAW, exist_ok=True)
    path = os.path.join(RAW, name)
    if os.path.exists(path) and os.path.getsize(path) > 1_000_000:
        print(f"  have {name} ({os.path.getsize(path)/1e6:.0f} MB)")
        return path
    print(f"  downloading {name} ...")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=600) as r, open(path, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    print(f"  saved {name} ({os.path.getsize(path)/1e6:.0f} MB)")
    return path


def csv_member(zip_path):
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".csv")]
        assert len(names) == 1, names
        return names[0]


def main():
    os.makedirs(DATA, exist_ok=True)
    out_path = os.path.join(DATA, "construction_cases_2023_2024.csv.gz")
    bench = {}
    with gzip.open(out_path, "wt", newline="", encoding="utf-8") as fout:
        w = csv.DictWriter(fout, fieldnames=KEEP, extrasaction="ignore")
        w.writeheader()
        for year, (name, url) in SOURCES.items():
            zp = fetch(name, url)
            member = csv_member(zp)
            n_all = n_con = 0
            est_hours = {}          # establishment_id -> hours (dedupe: hours are per establishment)
            est_con = set()
            with zipfile.ZipFile(zp) as z, z.open(member) as fh:
                rdr = csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8", errors="replace"))
                for row in rdr:
                    n_all += 1
                    naics = (row.get("naics_code") or "").strip()
                    if naics.startswith("23"):
                        n_con += 1
                        row["_year"] = year
                        w.writerow(row)
                        eid = row.get("establishment_id")
                        est_con.add(eid)
                        if eid and eid not in est_hours:
                            try:
                                est_hours[eid] = float(row.get("total_hours_worked") or 0)
                            except ValueError:
                                est_hours[eid] = 0.0
            print(f"  {year}: {n_all:,} case rows, {n_con:,} construction "
                  f"({n_con/n_all*100:.1f}%), {len(est_con):,} construction establishments")
            bench[year] = {"all_cases": n_all, "construction_cases": n_con,
                           "construction_establishments": len(est_con),
                           "construction_hours": sum(est_hours.values())}

    with open(os.path.join(DATA, "ita_benchmark.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["year", "all_cases", "construction_cases",
                    "construction_establishments", "construction_hours"])
        for y, b in sorted(bench.items()):
            w.writerow([y, b["all_cases"], b["construction_cases"],
                        b["construction_establishments"], int(b["construction_hours"])])
    print("wrote", out_path)
    print(bench)


if __name__ == "__main__":
    sys.exit(main())
