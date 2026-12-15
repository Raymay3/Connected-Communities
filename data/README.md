# Data

Only the processed tables in `data/processed/` are in git. Raw downloads are kept out because of their size.

## Sources

| Dataset | What we use | Year | Link |
|---|---|---|---|
| FCC National Broadband Map (Broadband Data Collection) | Fixed and mobile broadband availability | Dec 2025 | https://broadbandmap.fcc.gov/data-download/nationwide-data?version=dec2025 |
| American Community Survey (ACS) 5-year | Internet/computer access and socioeconomic context | 2020–2024 | https://www.census.gov/data/developers/data-sets/acs-5year.html |
| NCES PIAAC Skills Map | County adult literacy and numeracy estimates | 2012–2017 | https://nces.ed.gov/surveys/piaac/skillsmap/ |
| Census Business Trends and Outlook Survey (BTOS) | Business AI use by state and metro | 2023–2026 | https://www.census.gov/hfp/btos/data_downloads |
| IMLS Public Libraries Survey (PLS) | Library locations | FY 2024 | https://www.imls.gov/research-evaluation/surveys/public-libraries-survey-pls |
| NCES IPEDS Directory | College locations and Carnegie Classification | 2024–25 | https://nces.ed.gov/ipeds/datacenter/DataFiles.aspx |
| Carnegie Research Activity Designations | R1 / R2 / RCU definitions | 2025 | https://carnegieclassifications.acenet.edu/carnegie-classification/classification-methodology/2025-research-activity-designations/ |
| Purdue Digital Divide Index (DDI) | Model target (2024 release) | 2018–2024 releases | https://pcrd.purdue.edu/ddi |
| Census 2020 population centers | Population-weighted block-group centers for distances | 2020 | https://www.census.gov/geographies/reference-files/time-series/geo/centers-population.html |
| Census CBSA delineation | County → metro/micro area | 2023 | https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html |

## Joining

Every table has a `geoid` (Census FIPS code) and, where levels are mixed, a `geo_level`
(`nation`, `state`, `county`, `cbsa`). Read code columns as strings (`dtype=str`) to keep leading zeros.
Connecticut uses its 8 old counties (`09001`–`09015`).

## Processed tables

| File | What it is |
|---|---|
| `geo_index.csv` | The common geography key |
| `county_features.csv` | One row per county with every source |
| `model_county_features.csv` | Modeling features plus the DDI target |
| `model_county_features_scaled.csv` | The same features, standardized |
| `model_feature_dictionary.csv` | Each modeling feature's group, unit, source and DDI overlap |
| `ddi_county.csv` | Purdue DDI scores and inputs, one row per county per release (2018–2024) |
| `acs_2024_5yr_county.csv`, `acs_2024_5yr_nation_state.csv`, `acs_2024_5yr_dictionary.csv` | ACS indicators and their definitions |
| `btos_ai_by_geo.csv` | BTOS AI use by nation, state and metro |
| `library_outlets.csv`, `library_access_county.csv` | Libraries and distance to the nearest one |
| `ipeds_institutions.csv`, `ipeds_county.csv` | Colleges with Carnegie Classification, and county access |
| `ct_town_crosswalk.csv` | Connecticut town → old county / planning region |

See `notebooks/01_data_overview.ipynb` for a walkthrough of the data.
