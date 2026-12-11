# Connected-Communities

A data science capstone project exploring digital literacy and the digital divide through GIS, machine learning, and interactive visualizations. Analyzes broadband access, affordability, infrastructure, and geographic disparities to identify underserved communities and support smarter urban planning.

## Project Overview

**Connected Communities** is a University of Michigan Master of Applied Data Science (MADS) capstone project investigating geographic disparities in digital access and readiness across the United States.

The project integrates publicly available datasets to examine digital infrastructure, socioeconomic conditions, and access to community learning resources. It combines geographic analysis, statistical modeling, and visualization to identify disparities and support more informed digital inclusion planning.

A central analytical objective is to determine whether access to public libraries and research universities adds predictive value beyond the Purdue Digital Divide Index (DDI) when examining state-level business AI adoption.

## Research Objectives

The project aims to:

- Identify geographic disparities in digital access and AI readiness.
- Construct a county-level AI Readiness Score.
- Identify each county's primary readiness barrier and relative risk classification.
- Evaluate whether public library and research university access improves predictions of business AI adoption beyond the DDI baseline.
- Examine the sensitivity of readiness classifications to alternative component weights.
- Explore demographic and geographic disparities in readiness scores.
- Support geographic exploration through visualizations and dashboard-ready datasets.

## Data Sources

The analysis combines data from several publicly available sources, including:

| Source | Purpose |
|---|---|
| Purdue Digital Divide Index (2018) | Digital infrastructure and socioeconomic indicators |
| American Community Survey (ACS) | Population, income, education, and demographic context |
| U.S. Census Business Trends and Outlook Survey (BTOS) | State-level business and employee AI adoption |
| Institute of Museum and Library Services (IMLS) | Public library locations and access |
| Integrated Postsecondary Education Data System (IPEDS) | Research university locations and classifications |
| FCC National Broadband Map | Broadband availability and geographic context |
| NCES PIAAC Skills Map | Adult literacy and numeracy context |

The datasets cover different years and geographic resolutions. These differences are considered when interpreting the analytical results.

See the Data section below for the repository's source documentation.

## Methodology

### AI Readiness Score

The county-level AI Readiness Score uses four equally weighted components:

1. **Infrastructure and Adoption Readiness:** Derived from the reversed infrastructure subindex of the Purdue DDI.
2. **Socioeconomic Readiness:** Derived from the reversed socioeconomic subindex of the Purdue DDI.
3. **Public Library Access:** Based on distance to public libraries and the number of library outlets per 10,000 residents.
4. **Research University Access:** Based on distance to R1 and R2 research universities.

Each component is normalized to a percentile scale ranging from 0 to 100. The components are averaged using equal weights, and the resulting composite is re-ranked to produce the final AI Readiness Score.

Higher scores represent greater **relative readiness** among counties with sufficient data.

Counties in the bottom quartile are classified as *At risk of falling behind*. The lowest-scoring component identifies each county's main relative readiness barrier.

### Predictive Modeling

County-level predictors are aggregated to the state level using population-weighted averages to align with the available BTOS adoption outcomes.

The modeling analysis evaluates:

- A naive mean-prediction baseline
- Income-only and population-density-only models
- A DDI-only reference model
- DDI models extended with library or research university access
- The full four-component readiness index

Ordinary least squares regression is evaluated using leave-one-out cross-validation across 50 states and the District of Columbia.

Performance is measured using cross-validated R², root mean squared error (RMSE), and Spearman rank correlation. Paired bootstrap resampling provides uncertainty estimates and supports comparisons against the DDI-only reference model.

Additional analyses include drop-one-component sensitivity tests, Monte Carlo random weighting, PCA-based weighting, latest-round BTOS outcome robustness, and exploratory ridge regression with nested cross-validation.

### Geographic Analysis and Visualization

The project is designed to support geographic comparisons of digital inclusion and readiness through spatial analysis and interactive visualizations.

The modeling workflow exports county-level readiness scores, component percentiles, barrier classifications, and geographic identifiers for integration with the team's spatial analysis and dashboard components.

*Additional GIS methodology and dashboard documentation will be incorporated as those components are finalized.*

## Key Modeling Findings

- Valid AI Readiness Scores were constructed for **3,142 of 3,143 counties**.
- **786 counties** were classified in the bottom readiness quartile.
- The addition of public library and research university access did not demonstrate a statistically clear predictive improvement over the DDI-only baseline in the predefined primary model comparisons.
- The strongest predefined model for business AI adoption combined the DDI baseline with research university access, achieving a cross-validated R² of **0.0834**.
- Exploratory ridge regression achieved a cross-validated R² of **0.2970** for business AI adoption. This exploratory model remains separate from the official descriptive readiness index.
- Sensitivity analyses showed that alternative component selections and weights can meaningfully affect county rankings and at-risk classifications.

The AI Readiness Score is therefore presented primarily as a **descriptive geographic index**, not as a validated probability of future AI adoption.

## Repository Structure

```text
Connected-Communities/
├── data/
│   ├── README.md
│   └── processed/
│       └── ... processed analytical datasets
├── notebooks/
│   ├── 01_data_overview.ipynb
│   └── 02_modeling.ipynb
├── outputs/
│   ├── figures/
│   │   └── ... report-ready visualizations
│   └── modeling/
│       └── ... modeling results and CSV exports
├── requirements.txt
└── README.md
```

## Setup

```bash
pip install -r requirements.txt
```

Python 3.12 was used for the modeling notebook.

For a fresh local setup, clone the repository and install the dependencies:

```bash
git clone https://github.com/Raymay3/Connected-Communities.git
cd Connected-Communities
python -m pip install -r requirements.txt
```

Open the notebooks in VS Code or another Jupyter-compatible environment and select the appropriate Python kernel.

### Reproducing the Modeling Analysis

1. Ensure that the processed datasets are available in `data/processed/`.
2. Open `notebooks/02_modeling.ipynb`.
3. Select the Python environment containing the installed dependencies.
4. Restart the kernel and run all cells in order.
5. Review the modeling results and generated outputs in `outputs/modeling/` and `outputs/figures/`.

The notebook uses relative paths and creates the modeling output directories when needed.

## Data

See [`data/README.md`](data/README.md) for sources.

Processed datasets are stored in `data/processed/`. Raw source downloads are generally excluded from Git because of their size.

County geographic identifiers use five-character Census FIPS codes. These identifiers should be read as strings to preserve leading zeros.

## Modeling Outputs

### Analytical Datasets

The modeling workflow produces the following CSV files in `outputs/modeling/`:

| File | Description |
|---|---|
| `county_readiness_scores.csv` | County readiness scores, components, barriers, and risk classifications |
| `state_readiness_scores.csv` | Population-weighted state predictors and adoption outcomes |
| `model_evaluation.csv` | Regression performance metrics and bootstrap intervals |
| `model_predictions.csv` | State-level observed and cross-validated predicted outcomes |
| `outcome_robustness.csv` | Comparison of averaged and latest-round BTOS outcomes |
| `readiness_sensitivity.csv` | Summary of alternative index construction results |
| `county_sensitivity.csv` | County-level sensitivity scores and risk classification frequencies |
| `demographic_fairness.csv` | Readiness distributions across selected demographic groups |
| `demographic_fairness_gaps.csv` | Differences between demographic comparison groups |

**For GIS and dashboard integration, start with `outputs/modeling/county_readiness_scores.csv`.**

The `geoid` column identifies counties and can be used to join readiness results to geographic boundary data.

### Report-Ready Figures

Four visualizations are exported to `outputs/figures/`:

| File | Description |
|---|---|
| `01_model_performance.png` | Cross-validated model performance and confidence intervals |
| `02_improvement_over_ddi.png` | Predictive improvement relative to the DDI baseline |
| `03_readiness_sensitivity.png` | Stability of readiness rankings and risk classifications |
| `04_demographic_fairness.png` | Readiness and risk patterns across selected demographic groups |

## Limitations and Responsible Interpretation

Several considerations are important when interpreting the results:

- The underlying sources represent different time periods, including the 2018 DDI release, 2024 ACS estimates, and 2026 BTOS measures.
- Business AI adoption is evaluated at the state level, limiting the geographic precision of predictive conclusions.
- Readiness scores are relative rankings, not adoption probabilities or causal estimates.
- Model evaluation is limited to 51 geographic observations.
- Bootstrap confidence intervals are conditional on existing out-of-sample predictions and do not fully capture model-training uncertainty or spatial dependence.
- Alternative component weighting choices can affect county rankings and risk classifications.
- The demographic fairness analysis considers age, disability, limited English proficiency, poverty, educational attainment, and rurality. Racial and ethnic indicators were intentionally excluded under the team's agreed project scope.
- The project does not establish causal relationships between geographic resources and AI adoption.

Results should be used to guide further investigation rather than make definitive judgments about individual communities.

## Project Team

University of Michigan — Master of Applied Data Science  
SIADS 699 Capstone Project

| Team Member | Primary Contributions |
|---|---|
| Anita Nti | Project leadership, spatial analysis, and GIS methodology |
| Garret Obenchain | Data acquisition, preprocessing, integration, and feature engineering |
| Gabriella Gass | AI readiness index construction, statistical modeling, model evaluation, sensitivity analysis, and documentation |
| Sergio Lopez | Interactive dashboard development and data visualization |

## Project Status

The data preparation and predictive modeling components are complete. Spatial analysis, interactive dashboard integration, and final project documentation are being finalized.