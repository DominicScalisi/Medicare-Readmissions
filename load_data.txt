"""Load the two CMS CSV files into a SQLite database (readmissions.db).

Cleans CMS placeholder text ("N/A", "Too Few to Report", "Not Available") into NULLs
so the SQL can treat missing values properly.

Run:  python load_data.py
"""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT  # the CMS CSV files sit next to this script
DB = ROOT / "readmissions.db"


def to_num(series):
    """Turn CMS text values into numbers; placeholders become NaN (NULL in SQLite)."""
    return pd.to_numeric(series.replace({"N/A": None, "Too Few to Report": None, "Not Available": None}),
                         errors="coerce")


def main():
    hosp = pd.read_csv(RAW / "Hospital_General_Information.csv", dtype=str)
    readm = pd.read_csv(RAW / "FY_2026_Hospital_Readmissions_Reduction_Program_Hospital.csv", dtype=str)

    hospitals = pd.DataFrame({
        "facility_id": hosp["Facility ID"],
        "facility_name": hosp["Facility Name"],
        "city": hosp["City/Town"],
        "state": hosp["State"],
        "county": hosp["County/Parish"],
        "hospital_type": hosp["Hospital Type"],
        "ownership": hosp["Hospital Ownership"],
        "emergency_services": hosp["Emergency Services"],
        "star_rating": to_num(hosp["Hospital overall rating"]).astype("Int64"),
    })

    readmissions = pd.DataFrame({
        "facility_id": readm["Facility ID"],
        "state": readm["State"],
        "measure_code": readm["Measure Name"],
        "discharges": to_num(readm["Number of Discharges"]).astype("Int64"),
        "footnote": readm["Footnote"],
        "excess_ratio": to_num(readm["Excess Readmission Ratio"]),
        "predicted_rate": to_num(readm["Predicted Readmission Rate"]),
        "expected_rate": to_num(readm["Expected Readmission Rate"]),
        "readmissions": to_num(readm["Number of Readmissions"]).astype("Int64"),
    })

    DB.unlink(missing_ok=True)
    with sqlite3.connect(DB) as con:
        con.executescript((ROOT / "01_schema.sql").read_text())
        hospitals.to_sql("hospitals", con, if_exists="append", index=False)
        readmissions.to_sql("readmissions", con, if_exists="append", index=False)
        for t in ("hospitals", "readmissions", "conditions"):
            n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            print(f"{t:<13} {n:>6} rows")
    print(f"Database written to {DB.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
