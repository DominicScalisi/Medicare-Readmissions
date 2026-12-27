# Medicare Hospital Readmissions: Which Hospitals Readmit More Patients Than Expected?

An analysis of 3,055 U.S. hospitals in Medicare's **Hospital Readmissions Reduction Program (HRRP)**, using SQL (PostgreSQL) and Python (pandas, matplotlib).

## Skills shown

PostgreSQL, SQL joins, CTEs, conditional aggregation, `HAVING`, window functions (`RANK`), data cleaning of real government data, pandas `groupby`/`qcut`, rank correlation, and data visualization with matplotlib.

## Why this matters

Hospitals lose up to 3% of their Medicare payments when too many patients come back within 30 days of discharge. A hospital quality or finance team wants to know:

1. Which conditions drive the most readmissions?
2. Which states have the most hospitals readmitting more patients than expected?
3. Does hospital ownership (non-profit, for-profit, government) make a difference?
4. Do hospitals with higher CMS star ratings have fewer excess readmissions?
5. How does Florida compare with the rest of the country, and which Florida hospitals are above expected on Medicare's six tracked conditions?
6. (pandas) Do hospitals that treat more patients have fewer excess readmissions?

## Data

| File | Source | Rows | What it holds |
|---|---|---|---|
| `FY_2026_Hospital_Readmissions_Reduction_Program_Hospital.csv` | CMS Provider Data Catalog | 18,330 | One row per hospital and condition, discharges July 2021 to June 2024 |
| `Hospital_General_Information.csv` | CMS Provider Data Catalog | 5,435 | Hospital type, ownership, state and overall star rating |

Both files are public data published by the Centers for Medicare & Medicaid Services, a U.S. government agency. The two files join on the CMS Facility ID; 98.8% of HRRP hospitals match.

**Key measure: Excess Readmission Ratio (ERR).** CMS divides a hospital's predicted 30-day readmission rate by the rate expected for a typical hospital with similar patients. An ERR above 1.0 means more readmissions than expected, and that is what triggers the payment penalty.

Six conditions are scored: heart attack, heart failure, pneumonia, COPD, bypass surgery (CABG) and elective hip/knee replacement. 6,610 of the 18,330 rows have no ERR, mostly because the hospital had too few cases (see `data_quality.csv`); those rows are left out of every percentage below.

## Method

1. **Clean and load the data** (`load_data.py`): Read both CMS files with pandas, convert placeholder text such as "N/A", "Too Few to Report" and "Not Available" into true NULL values, and load the results into three PostgreSQL tables: `hospitals`, `readmissions` and a `conditions` lookup. The table design is in `01_schema.sql`.
2. **Answer questions 1 to 5 with SQL** (`02_analysis_queries.sql`): Combine the tables with joins, organize the logic with CTEs, group results with `CASE` statements, filter out small samples with `HAVING`, and rank Florida hospitals with a `RANK()` window function.
3. **Go further with pandas** (`analysis.py`): Split hospitals into case-volume quartiles within each condition (`groupby` + `qcut`), test the link between volume and readmissions with Spearman rank correlations, and create five charts. Every result table is also saved as a CSV file.

**How results are measured:** each finding reports the **percentage of hospital scores with an ERR above 1.0**. ERR is designed so the national average sits near 1.0, which means about 50% of scores land above it nationally. A group well above 50% has more readmissions than hospitals with similar patients.

## Findings

**1. Heart failure and pneumonia drive the volume.** About half of hospitals score above expected in every condition (as the ratio's design implies), but the conditions differ a lot in scale. Heart failure has the highest predicted readmission rate (19.4% on average) and the most reported readmissions (about 169,000), followed by pneumonia (about 131,000). Hip/knee replacement has the lowest rate (5.5%).

**2. Readmission performance varies widely by state.** New Jersey (65%), Massachusetts (63%) and Mississippi (61%) have the largest shares of scores above expected. Oregon (23%), Colorado (27%) and Washington (28%) have the smallest.

![States](q2_states.png)

**3. For-profit hospitals score worse.** 54% of for-profit hospitals' scores are above expected, against 50% for government hospitals and 46% for non-profits.

![Ownership](q3_ownership.png)

**4. Star ratings line up with readmissions.** 72% of 1-star hospitals' scores are above expected, against 31% for 5-star hospitals (Spearman correlation of -0.44 across 2,612 rated hospitals). Readmissions are one input to the star rating, so this confirms the two move together rather than proving one causes the other.

![Star rating](q4_star_rating.png)

**5. Florida readmits more than expected in all six conditions.** Florida ranks 5th of the 33 states with enough data, with 57.5% of scores above expected. The gap is widest for heart failure (67% of Florida hospitals above expected, against 48% elsewhere) and heart attack (65% against 48%). Three Florida hospitals score above expected in all six conditions; the ranked list is in `q5_florida_hospitals.csv`.

![Florida vs US](q5_florida_vs_us.png)

**6. Low-volume hospitals do worse.** Hospitals in the lowest volume quarter for a condition score above expected 68% of the time, against 46% in the highest quarter. The link is strongest for planned surgery: hip/knee replacement (Spearman -0.72) and bypass surgery (-0.52).

![Volume](q6_volume.png)

## What this suggests

- Heart failure is where readmission-reduction programs (discharge follow-up calls, medication reconciliation, early clinic visits) can matter most, because it combines the highest rate with the largest volume.
- For surgical conditions, the volume pattern supports sending planned procedures to higher-volume centers.
- A Florida health system would likely find more penalty exposure in cardiac conditions than in pneumonia or COPD.

## Limitations

- ERR is already adjusted for patient risk, but differences between groups are associations, not proof of cause.
- Percentages count hospital-condition scores equally, so a small hospital weighs as much as a large one.
- The reporting window (July 2021 to June 2024) includes COVID-era years.
- Ownership groups are my roll-up of CMS's 12 categories (see the `CASE` statement in Q3).

## How to run it

Requires Python 3.9+ and PostgreSQL 14 or newer.

1. **Install PostgreSQL.** On a Mac, [Postgres.app](https://postgresapp.com) is the quickest option. On Windows, use the installer from [postgresql.org](https://www.postgresql.org/download/).
2. **Create an empty database** called `readmissions`:

   ```bash
   createdb readmissions
   ```

   On Windows, run `createdb -U postgres readmissions` from the PostgreSQL command prompt, or create the database in pgAdmin.

3. **Install the Python packages, load the data and run the analysis:**

   ```bash
   pip install -r requirements.txt
   python load_data.py     # creates the tables and loads the two CMS CSV files
   python analysis.py      # runs the SQL, prints results, rewrites the CSV tables and PNG charts
   ```

The scripts connect to a local database named `readmissions` as your own user. If your PostgreSQL needs a username and password (the Windows installer sets one up for the `postgres` user), set `DATABASE_URL` before running the scripts:

```bash
# Mac or Linux
export DATABASE_URL="postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/readmissions"
# Windows PowerShell
$env:DATABASE_URL = "postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/readmissions"
```

To explore the database directly:

```bash
psql readmissions
```

## Project structure

| File | What it is |
|---|---|
| `FY_2026_Hospital_Readmissions_Reduction_Program_Hospital.csv`, `Hospital_General_Information.csv` | The two CMS data files |
| `01_schema.sql` | Table definitions and condition lookup |
| `02_analysis_queries.sql` | One named query per question |
| `load_data.py` | Cleaning and loading into PostgreSQL |
| `analysis.py` | Runs the SQL, the pandas analysis and the charts |
| `q*.csv`, `data_quality.csv` | Result tables |
| `q*.png` | The charts used above |
| `requirements.txt` | Python packages needed |
