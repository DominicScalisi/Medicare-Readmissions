"""Load the two CMS CSV files into a PostgreSQL database.

Cleans CMS placeholder text ("N/A", "Too Few to Report", "Not Available") into NULLs
so the SQL can treat missing values properly.

Run:  python load_data.py
Connects to the database in the DATABASE_URL environment variable, or to a local
database named "readmissions" if DATABASE_URL is not set.
"""
import os
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parent
RAW = ROOT  # the CMS CSV files sit next to this script
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg2:///readmissions")


def to_num(series):
    """Turn CMS text values into numbers; placeholders become NaN (NULL in the database)."""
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

    engine = create_engine(DATABASE_URL)
    with engine.begin() as con:   # one transaction: all tables load, or none do
        con.exec_driver_sql((ROOT / "01_schema.sql").read_text())
        hospitals.to_sql("hospitals", con, if_exists="append", index=False, method="multi", chunksize=1000)
        readmissions.to_sql("readmissions", con, if_exists="append", index=False, method="multi", chunksize=1000)
        for t in ("hospitals", "readmissions", "conditions"):
            n = con.exec_driver_sql(f"SELECT COUNT(*) FROM {t}").scalar()
            print(f"{t:<13} {n:>6} rows")
    print(f"Loaded into PostgreSQL database: {engine.url.database}")

if __name__ == "__main__":
    main()
