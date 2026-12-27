"""Run the SQL analysis, add a pandas analysis, and save tables and charts.

Run (after load_data.py):  python analysis.py
Uses the same DATABASE_URL setting as load_data.py.
Outputs: one CSV table per question and five PNG charts, saved next to this script
"""
import os
import re
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parent
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg2:///readmissions")
OUT = ROOT     # result tables are saved next to the scripts
CHARTS = ROOT  # and so are the charts

BLUE, ORANGE = "#257de0", "#f47230"      # categorical slots 1 and 2 (colorblind-safe pair)
INK, MUTED, GRID = "#191919", "#666666", "#e5e5e5"

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
    "axes.spines.right": False, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "figure.dpi": 150,
})


def run_sql_file(con):
    """Run every '-- name:' query in 02_analysis_queries.sql and return {name: DataFrame}."""
    sql_text = (ROOT / "02_analysis_queries.sql").read_text()
    results = {}
    for block in re.split(r"^-- name: ", sql_text, flags=re.M)[1:]:
        name, body = block.split("\n", 1)
        results[name.strip()] = pd.read_sql(text(body), con)  # text() keeps the % in LIKE patterns literal
    return results


def finish(ax, fig, filename, note):
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    note = textwrap.fill(note, width=int(fig.get_figwidth() * 17))
    lines = note.count("\n") + 1
    fig.text(0.01, 0.01, note, fontsize=7.5, color=MUTED, va="bottom")
    fig.tight_layout(rect=(0, 0.02 + 0.13 * lines / fig.get_figheight(), 1, 1))
    fig.savefig(CHARTS / filename, facecolor="white")
    plt.close(fig)


SOURCE = "Source: CMS Hospital Readmissions Reduction Program FY 2026 (discharges Jul 2021-Jun 2024)"


def chart_states(df):
    df = df.sort_values("pct_above_expected")
    colors = [ORANGE if s == "FL" else BLUE for s in df["state"]]
    fig, ax = plt.subplots(figsize=(7, 8))
    ax.barh(df["state"], df["pct_above_expected"], color=colors, height=0.7)
    ax.axvline(50, color=MUTED, linestyle="--", linewidth=1)
    ax.text(50.5, -0.9, "50% (national midpoint)", fontsize=7.5, color=MUTED)
    ax.set_xlabel("% of hospital-condition scores above expected")
    ax.set_title("Share of readmission scores worse than expected, by state")
    ax.tick_params(axis="y", labelsize=8)
    finish(ax, fig, "q2_states.png", SOURCE + ". States with 100+ scored measures. Florida highlighted.")


def chart_simple_bars(df, label_col, value_col, title, xlabel, filename, note):
    fig, ax = plt.subplots(figsize=(7, 0.6 * len(df) + 1.4))
    ax.barh(df[label_col].astype(str), df[value_col], color=BLUE, height=0.6)
    for y, v in enumerate(df[value_col]):
        ax.text(v + 0.8, y, f"{v:.0f}%", va="center", fontsize=9, color=INK)
    ax.axvline(50, color=MUTED, linestyle="--", linewidth=1)
    ax.set_xlim(0, max(df[value_col]) * 1.15)
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    ax.invert_yaxis()
    finish(ax, fig, filename, note)


def chart_fl_vs_us(df):
    df = df.sort_values("fl_pct_above_expected")
    y = range(len(df))
    fig, ax = plt.subplots(figsize=(7, 4.2))
    h = 0.38
    ax.barh([i + h / 2 + 0.01 for i in y], df["rest_of_us_pct_above_expected"], height=h, color=BLUE, label="Rest of US")
    ax.barh([i - h / 2 - 0.01 for i in y], df["fl_pct_above_expected"], height=h, color=ORANGE, label="Florida")
    ax.set_yticks(list(y), df["condition"])
    ax.axvline(50, color=MUTED, linestyle="--", linewidth=1)
    ax.set_xlabel("% of hospitals readmitting more patients than expected")
    ax.set_title("Florida vs the rest of the US, by condition")
    ax.legend(frameon=False, loc="lower right")
    finish(ax, fig, "q5_florida_vs_us.png", SOURCE)


def spearman(x, y):
    """Spearman rank correlation without SciPy: Pearson correlation of the ranks."""
    return round(x.rank().corr(y.rank()), 3)


def volume_analysis(con):
    """pandas: does a hospital's case volume for a condition relate to its excess ratio?"""
    df = pd.read_sql(text(
        """SELECT r.facility_id, c.condition, r.discharges, r.excess_ratio
           FROM readmissions r JOIN conditions c USING (measure_code)
           WHERE r.excess_ratio IS NOT NULL AND r.discharges IS NOT NULL"""), con)
    # Volume quartile within each condition, so a heart-failure hospital is compared with heart-failure peers
    df["volume_quartile"] = df.groupby("condition")["discharges"].transform(
        lambda s: pd.qcut(s, 4, labels=["Q1 (lowest)", "Q2", "Q3", "Q4 (highest)"]))
    table = (df.groupby("volume_quartile", observed=True)
               .agg(measures=("excess_ratio", "size"),
                    median_discharges=("discharges", "median"),
                    pct_above_expected=("excess_ratio", lambda s: round(100 * (s > 1).mean(), 1)),
                    avg_excess_ratio=("excess_ratio", lambda s: round(s.mean(), 4)))
               .reset_index())
    by_condition = df.groupby("condition").apply(
        lambda g: spearman(g["discharges"], g["excess_ratio"]),
        include_groups=False).rename("spearman_volume_vs_ratio").reset_index()
    return table, by_condition


def star_correlation(con):
    """pandas: hospital-level correlation between star rating and average excess ratio."""
    df = pd.read_sql(text(
        """SELECT h.star_rating, AVG(r.excess_ratio) AS avg_ratio
           FROM readmissions r JOIN hospitals h USING (facility_id)
           WHERE r.excess_ratio IS NOT NULL AND h.star_rating IS NOT NULL
           GROUP BY h.facility_id, h.star_rating"""), con)
    return spearman(df["star_rating"], df["avg_ratio"]), len(df)


def main():
    with create_engine(DATABASE_URL).connect() as con:
        res = run_sql_file(con)
        vol_table, vol_corr = volume_analysis(con)
        star_rho, star_n = star_correlation(con)

    res["q6_volume_quartiles"] = vol_table
    res["q6_volume_spearman"] = vol_corr
    for name, df in res.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"\n=== {name} ===\n{df.to_string(index=False)}")
    print(f"\nSpearman correlation, star rating vs hospital average excess ratio: {star_rho} (n={star_n} hospitals)")

    chart_states(res["q2_by_state"])
    chart_simple_bars(res["q3_by_ownership"], "ownership_group", "pct_above_expected",
                      "Readmission scores worse than expected, by ownership",
                      "% of hospital-condition scores above expected", "q3_ownership.png", SOURCE)
    stars = res["q4_by_star_rating"].copy()
    stars["label"] = stars["star_rating"].map(lambda s: f"{s} star" if s != "Not rated" else s)
    chart_simple_bars(stars, "label", "pct_above_expected",
                      "Higher-rated hospitals have fewer excess readmissions",
                      "% of hospital-condition scores above expected", "q4_star_rating.png",
                      SOURCE + ". Star ratings from CMS Hospital General Information.")
    chart_fl_vs_us(res["q5b_florida_vs_us"])
    chart_simple_bars(vol_table, "volume_quartile", "pct_above_expected",
                      "Excess readmissions by hospital case volume",
                      "% of scores above expected", "q6_volume.png",
                      SOURCE + ". Volume quartiles computed within each condition.")
    print("\nCharts (.png) and tables (.csv) saved next to this script")


if __name__ == "__main__":
    main()
