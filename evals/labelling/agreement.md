# Label agreement

Made by `evals/compare_labels.py`. Disagreement = a requirement only one labeller listed, or a different Kind or Status (labelling README, step 2). Evidence differences are shown, not counted.

| Case | Labellers | Disagreements | Minutes | Disagreements with Claude's draft |
|---|---|---|---|---|
| T1 | LE, NZ | 2 of 6 | LE 15, NZ 12 |  |
| T2 | CB, LE | 1 of 7 | CB 15, LE 16 |  |
| T3 | LE, NZ | 5 of 13 | LE 18, NZ 14 |  |
| T4 | CB, NZ | 1 of 11 | CB 15, NZ 15 |  |
| T5 | CB, LE | 1 of 8 | CB 15, LE 8 |  |
| E1 | CB, LE | 0 of 8 | CB 15, LE 7 | CB: 0 of 8, LE: 0 of 8 |
| E2 | CB, NZ | 3 of 9 | CB 15, NZ 13 |  |
| E3 | LE, NZ | 0 of 6 | LE 7, NZ 10 |  |
| A1 | CB, NZ | 1 of 6 | CB 15, NZ 12 | CB: 1 of 5, NZ: 3 of 5 |
| A2 | LE, NZ | 0 of 7 | LE 4, NZ 10 | LE: 0 of 7, NZ: 4 of 7 |

**Total: 14 of 81** disagreements (17%).
**Cohen's kappa on Status**, aligned pairs of all cases: 0.84 (small sample: 74 pairs, read it as a rough number).

## T1: 2 of 6


| LE (row) | NZ (row) | Why it counts |
|---|---|---|
| 12: **Explain sophisticated data science concepts in an understandable manner** · must_have · covered<br>evidence: Presented findings to the regional sales manager every two weeks; Teaching Assistant (Statistics I) | 14: **Explain data science concepts to clients and colleagues** · must_have · partial<br>evidence: Presented findings to the regional sales manager every two weeks<br>notes: Presenting sales findings, not data science concepts | different status |
| 11: **Proficiency with numbers** · must_have · covered<br>evidence: Teaching Assistant (Statistics I)<br>notes: More evidence, e.g. Data Science Master |  | only LE listed it |

## T2: 1 of 7


| CB (row) | LE (row) | Why it counts |
|---|---|---|
|  | 11: **Internship of 8-24 weeks starting in February or September 2027** · must_have · missing<br>notes: Can't be told from CV if fitting | only LE listed it |

Same Kind and Status, different evidence (not counted):

- CB row 10 / LE row 12 (Currently pursuing a Bachelor's or Master's, graduating within 1-2 years): CB "MSc Data Science and Management, LUISS Guido Carli, Rome. 2025–2027 (expected)" · LE "MSc Data Science and Management, 2025–2027 (expected)"
- CB row 11 / LE row 10 (Not an MBA student (non-MBA vacancy)): CB "MSc Data Science and Management, LUISS Guido Carli, Rome. 2025–2027 (expected)" · LE "MSc Data Science and Management"
- CB row 12 / LE row 13 (Strong academic performance): CB "Current GPA 28.5/30" · LE "Current GPA 28.5/30; Final grade 105/110"
- CB row 15 / LE row 14 (Evidence of leadership, teamwork, extracurriculars or other achievements): CB "Teaching Assistant (Statistics I)... Ran weekly exercise sessions for about 60 students" · LE "Teaching Assistant (Statistics I)"

## T3: 5 of 13


| LE (row) | NZ (row) | Why it counts |
|---|---|---|
| 12: **Object-oriented programming** · must_have · partial<br>evidence: Python (pandas, scikit-learn, matplotlib); Customer churn prediction (university course, 2025): logistic regression and random forest in Python (pandas, scikit-learn)<br>notes: OOP not explicit; partial via Python projects | 11: **Object-oriented programming** · must_have · missing<br>notes: Split from Python (Rule 3: separate skills); CV doesn't mention OOP | different status |
| 14: **Knowledge of data management concepts (ETL, API, storage, SQL)** · must_have · covered<br>evidence: Spark word-count pipeline (university course, 2026): PySpark on a Docker cluster.; SQL (PostgreSQL)<br>notes: Much more evidence in the CV | 13: **Data management concepts (ETL, API, data storage, SQL)** · must_have · partial<br>evidence: Cleaned and merged sales and inventory data in Excel and SQL (PostgreSQL)<br>notes: SQL and data cleaning shown; no ETL tools, APIs or storage solutions. One row: list ending in "etc." | different status |
| 22: **Agreement issued by your school/university** · must_have · missing<br>notes: LUISS likely issues it | 20: **Internship agreement from school/ university** · must_have · partial<br>evidence: MSc Data Science and Management, LUISS Guido Carli, Rome. 2025–2027 (expected)<br>notes: Rule 4; enrolled, so can likely get one, but the CV doesn't show the agreement | different status |
| 17: **Critical evaluation of model outputs** · must_have · partial<br>evidence: logistic regression and random forest in Python (pandas, scikit-learn) on a 50k-row telecom dataset; AUC 0.84.<br>notes: Hard for a CV to validate this criteria |  | only LE listed it |
| 19: **Putting models into production** · nice_to_have · partial<br>evidence: Spark word-count pipeline (university course, 2026): PySpark on a Docker cluster.<br>notes: Uni project, that's why I put partial |  | only LE listed it |

Same Kind and Status, different evidence (not counted):

- LE row 13 / NZ row 12 (Theoretical grounding in Data Science and Machine Learning): LE "MSc Data Science and Management" · NZ "Customer churn prediction (university course, 2025): logistic regression and random forest in Python (pandas, scikit-learn) on a 50k-row telecom dataset; AUC 0.84."
- LE row 15 / NZ row 14 (Knowledge of versioning tools (GitHub)): LE "Basic: …, Git" · NZ "Basic: PySpark, Git"

## T4: 1 of 11


| CB (row) | NZ (row) | Why it counts |
|---|---|---|
|  | 18: **Vector databases (pgVector, OpenSearch)** · nice_to_have · missing<br>notes: Has PostgreSQL, but not pgVector | only NZ listed it |

Same Kind and Status, different evidence (not counted):

- CB row 12 / NZ row 12 (ML/DL foundations (neural networks, Transformers)): CB "logistic regression and random forest in Python (pandas, scikit-learn)" · NZ "Customer churn prediction (university course, 2025): logistic regression and random forest in Python (pandas, scikit-learn) on a 50k-row telecom dataset; AUC 0.84"
- CB row 13 / NZ row 13 (Thesis or projects in AI (e.g. on GitHub)): CB "Customer churn prediction (university course, 2025): logistic regression and random forest in Python... AUC 0.84" · NZ "Customer churn prediction (university course, 2025): logistic regression and random forest in Python (pandas, scikit-learn) on a 50k-row telecom dataset; AUC 0.84"
- CB row 18 / NZ row 19 (Docker and containers): CB "PySpark on a Docker cluster" · NZ "Spark word-count pipeline (university course, 2026): PySpark on a Docker cluster"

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

## E2: 3 of 9


| CB (row) | NZ (row) | Why it counts |
|---|---|---|
| 11: **Quantitative analysis, synthesis and written communication** · must_have · covered<br>evidence: Thesis: "Forecasting regional electricity demand with ARIMA models" | 12: **Synthesis and written communication** · must_have · partial<br>evidence: Presented findings to the regional sales manager every two weeks<br>notes: Oral presentation shown, written communication not | different status |
| 17: **Academic or project experience in market monitoring, modelling, market analysis or sector studies** · nice_to_have · partial<br>evidence: Thesis: "Forecasting regional electricity demand with ARIMA models"<br>notes: Forecasting, not market monitoring | 18: **Academic/ project experience in market monitoring, modelling, market analysis or sector studies** · nice_to_have · covered<br>evidence: Thesis: "Forecasting regional electricity demand with ARIMA models"<br>notes: "Preferibile"; "or"= one row; thesis=modelling | different status |
|  | 11: **Quantitative analysis** · must_have · covered<br>evidence: Thesis: "Forecasting regional electricity demand with ARIMA models"<br>notes: Split from synthesis/ communication (Rule 3) | only NZ listed it |

Same Kind and Status, different evidence (not counted):

- CB row 12 / NZ row 13 (Process data and information, structure it and identify trends): CB "Built weekly sales dashboards in Power BI for 40 stores" · NZ "Cleaned and merged sales and inventory data in Excel and SQL (PostgreSQL)"
- CB row 14 / NZ row 15 (Mastery of Excel): CB "Excel" · NZ "Cleaned and merged sales and inventory data in Excel and SQL (PostgreSQL)"
- CB row 16 / NZ row 17 (Familiarity with AI tools): CB "logistic regression and random forest in Python (pandas, scikit-learn)" · NZ "Python (pandas, scikit-learn, matplotlib)"

## E3: 0 of 6

- Enough information in this posting for a fair match score? LE: no · NZ: no

No disagreements.

Same Kind and Status, different evidence (not counted):

- LE row 11 / NZ row 11 (Class standing sophomore or above): LE "MSc Data Science and Management, LUISS Guido Carli, Rome. 2025–2027 (expected)" · NZ "BSc Economics and Management, Università di Bologna. 2021–2024. Final grade 105/110"
- LE row 12 / NZ row 12 (Strong academic record): LE "Current GPA 28.5/30; Final grade 105/110" · NZ "Current GPA 28.5/30"

## A1: 1 of 6


| CB (row) | NZ (row) | Why it counts |
|---|---|---|
|  | 15: **Experience with Kubernetes** · must_have · missing<br>notes: Split from row 3 | only NZ listed it |

Same Kind and Status, different evidence (not counted):

- CB row 10 / NZ row 10 (3+ years of professional experience with Apache Spark in production): CB "Spark word-count pipeline (university course, 2026): PySpark on a Docker cluster; Basic: PySpark" · NZ "Spark word-count pipeline (university course, 2026): PySpark on a Docker cluster"
- CB row 13 / NZ row 13 (Fluent English): CB "English C1, IELTS 7.5" · NZ "English (C1, IELTS 7.5)"

CB vs Claude's draft: 1 of 5 rows marked *no*.
- row 10: 3+ years of professional experience with Apache Spark in production · must_have · partial. Why: CV has course-level PySpark, related to Spark but far from 3+ years in production, so partial rather than missing

NZ vs Claude's draft: 3 of 5 rows marked *no*, 1 rows added.
- row 10: 3+ years of professional experience with Apache Spark in production · must_have · partial. Why: Related Spark use in a course project, not 3+ years in production -> partial (like the SAP/ERP example in the guide)
- row 12: Experience with Airflow · must_have · missing. Why: Rule 3: Airflow and Kubernetes are separate skills -> split; Kubernetes added as row 6
- row 13: Fluent English · must_have · covered. Why: Evidence must be copied exactly from the CV
- added, row 15: Experience with Kubernetes · must_have · missing

## A2: 0 of 7


No disagreements.

Same Kind and Status, different evidence (not counted):

- LE row 10 / NZ row 10 (Enrolled in a Master's in Data Science, Statistics, Economics or similar): LE "MSc Data Science and Management, LUISS (2025–2027)" · NZ "MSc Data Science and Management, LUISS Guido Carli, Rome. 2025–2027 (expected)"
- LE row 11 / NZ row 11 (Good knowledge of SQL): LE "Excel and SQL (PostgreSQL) in the internship; SQL in skills" · NZ "Cleaned and merged sales and inventory data in Excel and SQL (PostgreSQL)"
- LE row 12 / NZ row 12 (Experience with a BI tool (Power BI or Tableau)): LE "Power BI dashboards for 40 stores" · NZ "Built weekly sales dashboards in Power BI for 40 stores"
- LE row 13 / NZ row 13 (Fluent English): LE "English C1, IELTS 7.5" · NZ "English (C1, IELTS 7.5)"

LE vs Claude's draft: 0 of 7 rows marked *no*.

NZ vs Claude's draft: 4 of 7 rows marked *no*.
- row 10: Enrolled in a Master's in Data Science, Statistics, Economics or similar · must_have · covered. Why: Evidence must be copied exactly from the CV
- row 11: Good knowledge of SQL · must_have · covered. Why: Evidence was paraphrased; copied exact CV words
- row 12: Experience with a BI tool (Power BI or Tableau) · must_have · covered. Why: Evidence must be copied exactly from the CV
- row 13: Fluent English · must_have · covered. Why: Evidence must be copied exactly from the CV
