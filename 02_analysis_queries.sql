-- Questions answered with SQL (PostgreSQL).
-- Each query is separated by a "-- name:" line so analysis.py can run them one by one.
-- Excess Readmission Ratio (ERR) = predicted / expected readmission rate.
-- ERR above 1.0 means the hospital readmits more patients than CMS expects for its case mix,
-- which is what drives Medicare payment penalties under HRRP.

-- name: q1_by_condition
-- Q1. Which conditions have the most hospitals readmitting more patients than expected?
SELECT c.condition,
       COUNT(r.excess_ratio)                                              AS hospitals_scored,
       SUM(CASE WHEN r.excess_ratio > 1 THEN 1 ELSE 0 END)                AS hospitals_above_expected,
       ROUND(100.0 * AVG(CASE WHEN r.excess_ratio > 1 THEN 1.0 ELSE 0 END), 1) AS pct_above_expected,
       ROUND(AVG(r.excess_ratio)::NUMERIC, 4)                                      AS avg_excess_ratio,
       ROUND(AVG(r.predicted_rate)::NUMERIC, 2)                                    AS avg_predicted_rate_pct,
       SUM(r.readmissions)                                                AS reported_readmissions
FROM readmissions r
JOIN conditions c USING (measure_code)
WHERE r.excess_ratio IS NOT NULL
GROUP BY c.condition
ORDER BY pct_above_expected DESC;

-- name: q2_by_state
-- Q2. Which states have the largest share of hospital-condition scores above expected?
-- (States with at least 100 scored measures, to avoid small-sample noise.)
SELECT r.state,
       COUNT(DISTINCT r.facility_id)                                     AS hospitals,
       COUNT(*)                                                          AS measures_scored,
       ROUND(100.0 * AVG(CASE WHEN r.excess_ratio > 1 THEN 1.0 ELSE 0 END), 1) AS pct_above_expected,
       ROUND(AVG(r.excess_ratio)::NUMERIC, 4)                                     AS avg_excess_ratio
FROM readmissions r
WHERE r.excess_ratio IS NOT NULL
GROUP BY r.state
HAVING COUNT(*) >= 100
ORDER BY pct_above_expected DESC, r.state;

-- name: q3_by_ownership
-- Q3. Does hospital ownership relate to excess readmissions?
-- Ownership groups are rolled up from CMS's 12 categories into 4.
WITH owned AS (
    SELECT r.facility_id,
           r.excess_ratio,
           CASE
               WHEN h.ownership LIKE 'Voluntary non-profit%' THEN 'Non-profit'
               WHEN h.ownership IN ('Proprietary', 'Physician') THEN 'For-profit'
               WHEN h.ownership LIKE 'Government%' OR h.ownership = 'Tribal' THEN 'Government (state/local)'
               ELSE 'Other'
           END AS ownership_group
    FROM readmissions r
    JOIN hospitals h USING (facility_id)
    WHERE r.excess_ratio IS NOT NULL
)
SELECT ownership_group,
       COUNT(DISTINCT facility_id)                                      AS hospitals,
       COUNT(*)                                                         AS measures_scored,
       ROUND(100.0 * AVG(CASE WHEN excess_ratio > 1 THEN 1.0 ELSE 0 END), 1) AS pct_above_expected,
       ROUND(AVG(excess_ratio)::NUMERIC, 4)                                      AS avg_excess_ratio
FROM owned
GROUP BY ownership_group
ORDER BY pct_above_expected DESC;

-- name: q4_by_star_rating
-- Q4. Do hospitals with higher CMS overall star ratings have fewer excess readmissions?
-- Note: readmission measures are one input into the star rating, so this is a sanity check
-- of how strongly they move together, not an independent cause-and-effect test.
SELECT COALESCE(CAST(h.star_rating AS TEXT), 'Not rated')              AS star_rating,
       COUNT(DISTINCT r.facility_id)                                   AS hospitals,
       ROUND(100.0 * AVG(CASE WHEN r.excess_ratio > 1 THEN 1.0 ELSE 0 END), 1) AS pct_above_expected,
       ROUND(AVG(r.excess_ratio)::NUMERIC, 4)                                   AS avg_excess_ratio
FROM readmissions r
JOIN hospitals h USING (facility_id)
WHERE r.excess_ratio IS NOT NULL
GROUP BY h.star_rating
ORDER BY h.star_rating IS NULL, h.star_rating;

-- name: q5_florida_hospitals
-- Q5. Florida spotlight: which Florida hospitals are above expected on Medicare's six tracked conditions?
-- Ranked with a window function; ties broken by average excess ratio.
WITH fl AS (
    SELECT h.facility_name,
           h.city,
           COUNT(r.excess_ratio)                                AS conditions_scored,
           SUM(CASE WHEN r.excess_ratio > 1 THEN 1 ELSE 0 END)  AS conditions_above_expected,
           ROUND(AVG(r.excess_ratio)::NUMERIC, 4)                        AS avg_excess_ratio,
           SUM(r.discharges)                                    AS discharges
    FROM readmissions r
    JOIN hospitals h USING (facility_id)
    WHERE r.state = 'FL' AND r.excess_ratio IS NOT NULL
    GROUP BY h.facility_id, h.facility_name, h.city
    HAVING COUNT(r.excess_ratio) >= 4
)
SELECT RANK() OVER (ORDER BY conditions_above_expected DESC, avg_excess_ratio DESC) AS rank,
       *
FROM fl
ORDER BY rank, facility_name
LIMIT 15;

-- name: q5b_florida_vs_us
-- Q5 (context). Florida compared with the rest of the US, by condition.
SELECT c.condition,
       ROUND(AVG(CASE WHEN r.state = 'FL' THEN r.excess_ratio END)::NUMERIC, 4)  AS fl_avg_excess_ratio,
       ROUND(AVG(CASE WHEN r.state <> 'FL' THEN r.excess_ratio END)::NUMERIC, 4) AS rest_of_us_avg_excess_ratio,
       ROUND(100.0 * AVG(CASE WHEN r.state = 'FL' THEN CASE WHEN r.excess_ratio > 1 THEN 1.0 ELSE 0 END END), 1)  AS fl_pct_above_expected,
       ROUND(100.0 * AVG(CASE WHEN r.state <> 'FL' THEN CASE WHEN r.excess_ratio > 1 THEN 1.0 ELSE 0 END END), 1) AS rest_of_us_pct_above_expected
FROM readmissions r
JOIN conditions c USING (measure_code)
WHERE r.excess_ratio IS NOT NULL
GROUP BY c.condition
ORDER BY fl_pct_above_expected DESC;

-- name: data_quality
-- Data quality check: how much of the HRRP file has no score, and why (CMS footnotes).
SELECT COALESCE(footnote, 'none')               AS footnote,
       COUNT(*)                                 AS rows,
       SUM(CASE WHEN excess_ratio IS NULL THEN 1 ELSE 0 END)              AS rows_without_ratio
FROM readmissions
GROUP BY footnote
ORDER BY rows DESC;
