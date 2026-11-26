# Label agreement

Made by `evals/compare_labels.py`. Disagreement = a requirement only one labeller listed, or a different Kind or Status (labelling README, step 2). Evidence differences are shown, not counted.

| Case | Labellers | Disagreements | Minutes | Disagreements with Claude's draft |
|---|---|---|---|---|
| T2 | CB, LE | 1 of 7 | CB 15, LE 16 |  |
| T5 | CB, LE | 1 of 8 | CB 15, LE 8 |  |
| E1 | CB, LE | 0 of 8 | CB 15, LE 7 | CB: 0 of 8, LE: 0 of 8 |

**Total: 2 of 23** disagreements (9%).
**Cohen's kappa on Status**, aligned pairs of all cases: 0.90 (small sample: 22 pairs, read it as a rough number).

## Waiting

- T1: waiting for FN
- T3: waiting for FN
- T4: waiting for FN
- E2: waiting for FN
- E3: waiting for FN
- A1: waiting for FN
- A2: waiting for FN

## T2: 1 of 7


| CB (row) | LE (row) | Why it counts |
|---|---|---|
|  | 11: **Internship of 8-24 weeks starting in February or September 2027** · must_have · missing<br>notes: Can't be told from CV if fitting | only LE listed it |

Same Kind and Status, different evidence (not counted):

- CB row 10 / LE row 12 (Currently pursuing a Bachelor's or Master's, graduating within 1-2 years): CB "MSc Data Science and Management, LUISS Guido Carli, Rome. 2025–2027 (expected)" · LE "MSc Data Science and Management, 2025–2027 (expected)"
- CB row 11 / LE row 10 (Not an MBA student (non-MBA vacancy)): CB "MSc Data Science and Management, LUISS Guido Carli, Rome. 2025–2027 (expected)" · LE "MSc Data Science and Management"
- CB row 12 / LE row 13 (Strong academic performance): CB "Current GPA 28.5/30" · LE "Current GPA 28.5/30; Final grade 105/110"
- CB row 15 / LE row 14 (Evidence of leadership, teamwork, extracurriculars or other achievements): CB "Teaching Assistant (Statistics I)... Ran weekly exercise sessions for about 60 students" · LE "Teaching Assistant (Statistics I)"

## T5: 1 of 8


| CB (row) | LE (row) | Why it counts |
|---|---|---|
| 13: **Good knowledge of Excel (pivot tables, lookups)** · must_have · covered<br>evidence: Cleaned and merged sales and inventory data in Excel and SQL (PostgreSQL)<br>notes: Pivot tables/lookups not named; could be partial | 12: **Excel (pivot tables, lookups)** · must_have · partial<br>evidence: Excel<br>notes: Not further specified | different status |

Same Kind and Status, different evidence (not counted):

- CB row 12 / LE row 11 (Hands-on experience building dashboards in Tableau): CB "Built weekly sales dashboards in Power BI for 40 stores" · LE "Power BI"
- CB row 16 / LE row 15 (Python for data analysis): CB "Python (pandas, scikit-learn, matplotlib)" · LE "Logistic regression and random forest in Python (pandas, scikit-learn) on a 50k-row telecom dataset; AUC 0.84."

## E1: 0 of 8


No disagreements.

CB vs Claude's draft: 0 of 8 rows marked *no*.

LE vs Claude's draft: 0 of 8 rows marked *no*.
