# Data

Raw data is **not committed** (it's large and can be re-downloaded). Each source
has a script in `scripts/` that rebuilds it.

<!-- | Folder | Contents | In git? |
|---|---|---|
| `data/raw/` | Untouched source downloads | No |
| `data/interim/` | Cleaned / joined intermediates | No |
| `data/processed/` | Small final analysis tables | Yes, if small |

## Rebuild everything

```bash
# 1. Download (raw, ~2 GB total)
python scripts/download_fcc_bdc.py          # needs .env, see Source 1
python scripts/download_acs.py              # 22 tables + geography/label files, ~1.3 GB
python scripts/download_piaac.py
python scripts/download_btos.py             # ~70 MB
python scripts/download_pls.py              # library outlets + 2020 population centers, ~25 MB
python scripts/download_ipeds.py            # IPEDS directory (colleges, Carnegie), ~1 MB
python scripts/download_geo_reference.py    # CT and CBSA crosswalks, <1 MB

# 2. Build (run in this order)
python scripts/build_geo_index.py           # the common key everything joins on
python scripts/build_acs_indicators.py
python scripts/build_btos.py
python scripts/build_library_access.py
python scripts/build_ipeds.py
python scripts/build_county_features.py     # FCC + ACS + PIAAC + PLS + IPEDS + BTOS, one row per county
python scripts/build_ddi.py                 # Purdue DDI (the target), from the CSV in data/
python scripts/build_model_dataset.py       # model-ready county features + DDI target
``` -->

## Common geography index (the join key)

Every built table has a **`geoid`** column, with **`geo_level`** where a table mixes levels.
Join on both. `geoid` is a Census FIPS/GEOID **string**: read it with `dtype=str`, or pandas
drops the leading zeros (`01001` turns into `1001`). The same goes for `cbsa_code`,
`state_fips`, and the other code columns.

| `geo_level` | `geoid` | Example | Sources with this level |
|---|---|---|---|
| `nation` | `us` | `us` | FCC, ACS, PIAAC, BTOS |
| `state` | 2-digit FIPS | `26` Michigan | FCC, ACS, PIAAC, BTOS (via `btos_state` = `MI`) |
| `county` | 5-digit FIPS | `26161` Washtenaw | FCC, ACS, PIAAC |
| `cbsa` | 5-digit CBSA code | `11460` Ann Arbor metro | FCC, ACS, BTOS Top 25 MSA (via `btos_msa`) |
| `place` | 7-digit place FIPS | `2603000` Ann Arbor city | FCC, ACS |
| `tract` | 11-digit GEOID | `26161400100` | ACS (FCC needs the location-level files) |

- **`data/processed/geo_index.csv`** has nation, state, county and CBSA rows, with names,
  each county's state and CBSA, and `in_fcc` / `in_acs` / `in_piaac` / `in_btos` flags.
  Source-specific IDs, where they differ from `geoid`:
  - `acs_county_geoid`: the county as the ACS publishes it. It's blank for the old CT counties.
  - `piaac_geoid`: `02261` for Alaska's `02063` and `02066`.
  - `btos_state`, `btos_msa`: the state abbreviation and MSA name that BTOS uses.
- **`data/interim/geo_index_tract_place.csv`** has the tracts and places, with each tract's
  `county_geoid`. For CT tracts it also has `tract_geoid_2020`, the code FCC's 2020-block
  location files use.

**Connecticut.** FCC and PIAAC use the 8 old counties (`09001`–`09015`). The ACS has used
the 9 planning regions (`09110`–`09190`) since 2022. The index uses the **old counties**, and
`build_acs_indicators.py` rebuilds the ACS for them exactly from town (county subdivision)
data, because towns nest in both. The rebuilt CT county totals sum to the state total. Medians
and the Gini index can't be summed, so for CT counties they're household-weighted town
averages, with no MOE (flag `acs_ct_rebuilt`). The town crosswalk is in
`data/processed/ct_town_crosswalk.csv`.

**Alaska.** PIAAC predates the 2019 split of Valdez-Cordova (`02261`) into Chugach (`02063`)
and Copper River (`02066`). Both get the `02261` literacy rates.

**CBSAs.** The index uses the 2023 delineation, the one the ACS uses. FCC still uses the 2020
delineation. Its 58 CBSAs that 2023 dropped are kept as `cbsa` rows with `cbsa_delineation` =
`2020 only (FCC)`. BTOS names its Top 25 MSAs with 2020 titles; they're mapped to their CBSA codes.

**Coverage.** 3,232 counties in total. All 3,143 counties in the 50 states and DC have FCC, ACS,
PIAAC, PLS library access, IPEDS college access and BTOS state data. Puerto Rico has no PIAAC or PLS. The other territories (AS, GU, MP, VI) are
in FCC only.

## Built tables

| File | Rows | What it is |
|---|---|---|
| `processed/geo_index.csv` | 4,282 | The key (see above) |
| `processed/model_county_features.csv` | 3,143 | **Modeling dataset**: 66 separate engineered county features + Purdue DDI target (see below) |
| `processed/model_county_features_scaled.csv` | 3,143 | The same features standardized and ready to feed a model |
| `processed/model_feature_dictionary.csv` | 68 | Each modeling feature's group, unit, scaling parameters, near-duplicates and overlap with DDI inputs |
| `processed/ddi_county.csv` | 3,142 | Purdue DDI scores and inputs, keyed by `geoid` and `ddi_year` |
| `processed/county_features.csv` | 3,232 | **One row per county with every source**: `fcc_*`, `acs_*`, `piaac_*`, `lib_*`, `ipeds_*`, `btos_state_*`, `btos_msa_*`. Column definitions are in the overview notebook's data dictionary |
| `processed/acs_2024_5yr_county.csv`, `..._nation_state.csv` | 3,221 / 53 | ACS indicators: shares (0–1) with 90% MOEs, plus raw denominators |
| `processed/acs_2024_5yr_dictionary.csv` | 31 | Each ACS indicator's definition and the table lines it uses |
| `processed/library_access_county.csv` | 3,232 | Library count and population-weighted distance to the nearest library (PLS) |
| `processed/library_outlets.csv` | 16,823 | Open library buildings with coordinates and their county/tract `geoid` |
| `interim/library_access_tract.csv` | 83,848 | The same distances by tract |
| `processed/ipeds_institutions.csv` | 5,924 | Every active college/university: location, county `geoid`, Carnegie Classification (`carnegie` = R1/R2/RCU) |
| `processed/ipeds_county.csv` | 3,232 | College counts (all, R1, R2, RCU) and distance to the nearest college and R1/R2 university |
| `processed/btos_ai_by_geo.csv` | 78 | BTOS AI adoption for the nation, 52 states/DC/PR and 25 metros (latest cycle and 6-cycle average, with SEs) |
| `processed/ct_town_crosswalk.csv` | 174 | CT town → old county / planning region |
| `interim/acs_2024_5yr_tract.csv`, `..._place.csv` | 85,382 / 32,330 | The same ACS indicators for tracts and places |
| `interim/btos_geo_long.csv` | 578k | Every BTOS national/state/MSA estimate, tidy (one row per geography × question × answer × cycle) |

## Source 1: FCC National Broadband Map (Broadband Data Collection)

- **Page:** https://broadbandmap.fcc.gov/data-download/nationwide-data?version=dec2025
- **Release:** December 2025 (as-of date `2025-12-31`). The FCC republished it on
  Nov 3, 2026; every file name carries that version tag (`..._D25_03nov2026`).
- **Access:** FCC BDC Public Data API
- **Output:** `data/raw/fcc_bdc/2025-12-31/`
  - `catalog.csv`: all 10,613 files the FCC published for the release
  - `manifest.csv`: what we downloaded, with local paths and timestamps
  - `<category>/<subcategory>/...`: the extracted CSVs
- **Project use:** a baseline for broadband infrastructure and geographic
  disparities. We'll join it to GIS data on libraries, schools, community centers
  and digital-literacy sites to measure access, and it's one input to the
  community digital-readiness / vulnerability model.

### Setup (once per person)

1. Create a free account at https://broadbandmap.fcc.gov/login.
2. Click your username, then **Manage API Access**, and generate a token.
3. `cp .env.example .env` and fill in `FCC_USERNAME` (your account email) and `FCC_API_TOKEN`.

### Download

```bash
python scripts/download_fcc_bdc.py --list      # browse the release, writes catalog.csv
python scripts/download_fcc_bdc.py             # summary tables (default, ~560 MB)

# Location-level files for specific states (FIPS codes; 26 = Michigan)
python scripts/download_fcc_bdc.py --category State --subcategory "Served-Unserved" --state 26
python scripts/download_fcc_bdc.py --category State --subcategory "Location Coverage" \
    --technology-type "Fixed Broadband" --state 26
```

Re-running skips files that are already downloaded.

### What's downloaded: summary tables (117 CSVs, ~4.4M rows, ~560 MB)

All paths are under `data/raw/fcc_bdc/2025-12-31/summary/`. Row counts are
checked against the FCC catalog's `record_count`.

| Folder | Files | Rows | Geographies |
|---|---|---|---|
| `summary_by_geography_type_other_geographies/` | 1 fixed, 1 mobile (national) | 616,170 / 20,784 | National, State, County, CBSA (metro/micro), Congressional District, Tribal |
| `summary_by_geography_type_census_place/` | 56 fixed, 56 mobile (one per state/territory) | 3,126,810 / 104,973 | Census Place (cities, towns, CDPs) |
| `provider_summary_by_geography_type/` | 1 (national) | 488,324 | Each provider's coverage share by geography, including Census Place |
| `provider_summary/` | 1 fixed, 1 mobile (national) | 3,760 / 94 | Locations/units each provider covers, by technology |

**Fixed-broadband summary columns** (the main files for this project):

| Column | Meaning |
|---|---|
| `geography_type`, `geography_id`, `geography_desc` | Geography and its ID: state `26`, county `26161`, place `2600380`, CBSA `10100`, congressional district `2612`, tribal `0010R`, national `99` |
| `area_data_type` | `Total`, `Urban`, `Rural`, `Tribal`, `Nontribal` (rows are split by area type) |
| `biz_res` | `R` residential, `B` business |
| `technology` | `Any Technology`, `Any Terrestrial`, `All Wired`, `All Wired and Licensed Fixed Wireless`, `Fiber`, `Cable`, `Copper`, satellite and fixed-wireless variants |
| `total_units` | Broadband-serviceable units in the geography |
| `speed_02_02` ... `speed_1000_100` | Share (0–1) of units offered at least that download/upload speed in Mbps: 0.2/0.2, 10/1, 25/3, 100/20, 250/25, 1000/100 |

**Mobile summary columns:** `total_area` and `mobilebb_{3g,4g,5g_spd1,5g_spd2}_area_{st,iv}_pct`,
the share of area covered by each generation, outdoors while stationary (`st`)
or in a vehicle (`iv`). The 5G tiers are 7/1 Mbps (`spd1`) and 35/3 Mbps (`spd2`).

### Caveats

- **Filter `technology` before comparing places.** `Any Technology` includes
  satellite, which is offered almost everywhere, so it shows ~100% coverage at
  100/20 nationwide. Use `Any Terrestrial`, `All Wired`, or `All Wired and
  Licensed Fixed Wireless` (close to the BEAD "reliable broadband" definition)
  to see the actual divide. Example, Michigan residential at 100/20: Any
  Technology is 100% urban and rural, but All Wired is 97.9% urban and 75.8% rural.
- 100/20 Mbps is the FCC's current benchmark for a location being "served".
- These are **availability** (offered service), not adoption or subscriptions.
  Adoption comes from other sources (e.g. ACS internet subscription tables).
- The summary tables stop at county / census place. There is **no census tract
  or block group level**. For that, aggregate the location-level files below.

### Not downloaded (available in `catalog.csv`)

| Category / Subcategory | Size | Use |
|---|---|---|
| State / Served-Unserved / Fixed Broadband | 56 files, 116M rows nationally (Michigan: 4.0M) | Location-level served/unserved status; likely the leanest route to tract-level measures (columns not yet inspected) |
| State / Location Coverage / Fixed Broadband | 446 files, 974M rows nationally (Michigan: 32.5M across 8 technologies) | Every location × provider × technology with advertised speeds |
| State / Hexagon Coverage (mobile), Provider / * | GIS and per-provider files | Mobile coverage maps; provider-specific analysis |

## Source 2: American Community Survey (ACS) 5-year, digital access and socioeconomic context

- **Source:** U.S. Census Bureau, ACS 5-year table-based Summary File, 2020–2024. These are the
  same estimates as the [ACS 5-year API](https://www.census.gov/data/developers/data-sets/acs-5year.html).
- **Access:** the public bulk Summary Files, because the Census API now requires a key.
- **Output:** `data/raw/acs/` (1.2 GB): one `acsdt5y2024-<table>.dat` per table, plus
  `Geos20245YR.txt` (GEO_ID → name, FIPS parts) and `ACS20245YR_Table_Shells.txt` (line labels)
  - Digital access: B28001 (computer types), B28002 (internet subscription types), B28003
    (computer × subscription), B28004 (income × subscription, for affordability), B28005
    (age × computer/internet), B28006 (education × computer/internet), B28008 (persons),
    B28010, B28011
  - Context: B01001 (age), B01002, B01003, B15003 (education), B19013 (median income), B19083
    (Gini), C17002 (poverty ratio), B22003 (SNAP), B23025 (employment), B25003 (tenure), B25064
    (rent), C16002 (limited English), B18101 (disability)
  - Race/ethnicity tables are left out on purpose (see the proposal).
- **Indicators:** ~25 shares with MOEs, e.g.
  `pct_no_internet_subscription`, `pct_cellular_only`, `pct_no_desktop_laptop`,
  `pct_lowinc_no_internet`, `pct_age65_no_internet`, `pct_below_poverty`,
  `pct_limited_english_hh`. See `acs_2024_5yr_dictionary.csv`.
- **Format:** pipe-delimited, one row per geography at every level. The `GEO_ID` prefix
  gives the level: `0500000US26161` is a county, `1400000US` + 11 digits is a tract,
  `1500000US` + 12 digits is a block group. Columns are `<table>_E<line>` (estimate) and
  `<table>_M<line>` (margin of error), e.g. `B28002_E013` = "No Internet access".
- **Caveat:** Connecticut appears as its 9 planning regions (`09110`–`09190`), not the 8
  old counties that FCC and PIAAC use.

## Source 3: NCES PIAAC Skills Map (adult literacy and numeracy)

- **Source:** https://nces.ed.gov/surveys/piaac/skillsmap/
- **Output:** `data/raw/piaac/SAE_website_dataset.xlsx` (17 MB)
- **Contents:** model-based small area estimates from PIAAC 2012/2014/2017 for 3,142
  counties, every state, and the nation, overall (`grpName == "all"`) and by age and
  education group. `Lit_P1` is the share of adults 16–74 at or below Level 1 literacy
  (also `Lit_P2`, `Lit_P3`, `Lit_A` average score, and `Num_*` for numeracy), with
  credible intervals (`_CI_L`, `_CI_U`) and CVs. `POP_DOMAIN` is the population aged
  16–74. The `Variable List` sheet defines every column.
- **Caveats:** the estimates describe roughly 2012–2017. Counties follow pre-2019
  boundaries (e.g. Alaska's old `02261`) and the old Connecticut counties. Loving
  County, TX (`48301`) has no `POP_DOMAIN`.

## Source 4: Census Business Trends and Outlook Survey (BTOS)

- **Page:** https://www.census.gov/hfp/btos/data_downloads
- **Access:** the page is a JavaScript app, so the file list is hard-coded from its bundle.
  If a file 404s, check the page for a rename.
- **Output:** `data/raw/btos/` (72 MB), with `manifest.csv`
  - `current/`: National, Sector, Subsector, Employment Size Class, Sector × Size, State,
    Top 25 MSA, and URR (response rates). Biweekly from 2023 to the latest cycle (`202623`).
  - `v1/`: the original questionnaire (2022 to mid-2024), the only State × Sector and State × Size
    tables, `AI Core Questions.xlsx` (the original AI wording, 09/2023 to 10/2025), and
    `Archive Questions.xlsx` (retired questions, such as work from home)
  - `supplements/`: AI supplements (2023–24 and 2025–26), WFH supplement, `ai_supplement_estimates.csv`
  - `docs/`: methodology, the API reference, and the questionnaires
- **Format:** each workbook has `Response Estimates` and `Response Standard Errors` sheets,
  with one row per geography × question × answer and one column per cycle (`YYYYFF` = ISO year and
  fortnight). Values are text like `24.8%`. `S` means suppressed and `.` means not asked that
  cycle. `Collection and Reference Dates` maps cycles to dates.
- **Tidy tables:** the national, state and MSA tables are reshaped into
  `interim/btos_geo_long.csv`, and AI adoption is summarized in `processed/btos_ai_by_geo.csv`.
- **Caveats:**
  - BTOS surveys **businesses**, not households. Its finest geography is the state (and 25 metros),
    so in `county_features.csv` every county gets its state's value. Treat it as regional context,
    not a county measure.
  - Starting Nov 2025, BTOS reworded its AI questions and now calls AI "SI". The current and
    original-wording series (`ai_use_*` and `ai_use_orig_*`) aren't directly comparable.
  - Question IDs differ between `current`, `v1`, `ai_original` and `archive`; filter on
    `questionnaire` first.
  - No data was collected during the Oct 1 to Nov 13, 2025 shutdown (cycles 202521–202523).
  - `XX` = multi-unit firms that operate in several states (`geo_level` = `multistate`).

## Reference files: geography crosswalks

These are in `data/raw/geo_ref/`: the Census
Connecticut town crosswalk (old county ↔ planning region), the CT tract–town relationship file,
and the 2023 CBSA delineation (`list1_2023.xlsx`, county → metro/micro area).

## Source 5: IMLS Public Libraries Survey (PLS), library locations

- **Page:** https://www.imls.gov/research-evaluation/surveys/public-libraries-survey-pls
- **Release:** FY 2024 (published June 2026)
- **Also used:** the Census 2020 population-weighted block-group centers
  (`data/raw/geo_ref/CenPop2020_Mean_BG.txt`), as "where people live".
- **Output:** `data/raw/pls/`
  - `pls_fy24_outlet_pud24i.csv`: 17,615 outlets (central libraries, branches, bookmobiles,
    books-by-mail) with address, latitude/longitude, Census tract, hours and square feet
  - `PLS_FY24_AE_pud24i.csv`: 9,249 library systems (budgets, staff, circulation, visits)
  - `PLS_FY2024_documentation.pdf`: record layouts and codes
- **Method:**
  1. Keeps open central and branch libraries (16,823). It drops bookmobiles, books-by-mail,
     and the 76 outlets that were temporarily closed in FY 2024 (`STATSTRU` = 23).
  2. Finds each populated block group's nearest library (straight-line miles, in any county).
  3. Averages over each county and tract, weighted by population. Columns: `lib_outlets`,
     `lib_outlets_per_10k`, `lib_avg_dist_mi`, `lib_median_dist_mi`,
     `lib_pct_pop_within_1mi`, `lib_pct_pop_within_5mi`, `lib_pct_pop_over_10mi`, `lib_bookmobiles`
- **Result:** the average US resident lives 2.2 miles from a library, and 91% live within 5 miles.
  County averages range from 0.3 miles to 134 miles (Yakutat, AK).
- **Caveats:**
  - Distances are straight-line, not driving. They understate travel in rural areas and where
    rivers or mountains block the way.
  - The PLS lists only libraries that state library agencies report. 59 counties (e.g. Lincoln
    County, MO and Willacy County, TX) have none in the file, so their distance goes to the nearest
    reported library. Check those before reading them as true "library deserts".
  - Puerto Rico isn't in the PLS, and the territories have no block-group population centers,
    so they're blank.
  - The population weights are 2020 Census counts; the libraries are FY 2024.

## Source 6: IPEDS colleges and universities (Carnegie Classification)

- **Source:** NCES Integrated Postsecondary Education Data System, Institutional Characteristics
  "Directory Information" file, 2024-25 (`HD2024`), from https://nces.ed.gov/ipeds/datacenter/DataFiles.aspx
- **Files:** `HD2024.zip` and its data dictionary `HD2024_Dict.zip`, whose code-to-label lists are in the
  `Frequencies` sheet.
- **Contents:** one row per institution (6,072, of which 5,994 are active): name, address, latitude/longitude,
  county, sector, HBCU/tribal/land-grant flags, and the Carnegie Classifications:
  - **2025 Research Activity Designation** (`CARNEGIERSCH`). The criteria, per the Carnegie
    [methodology](https://carnegieclassifications.acenet.edu/carnegie-classification/classification-methodology/2025-research-activity-designations/),
    are yearly averages over FY2021–23 (or 2023 alone, if higher):
    - **R1** (187): at least $50M in R&D and at least 70 research doctorates
    - **R2** (139): at least $5M in R&D and at least 20 research doctorates
    - **Research Colleges and Universities (RCU)** (216): at least $2.5M in R&D, and not R1 or R2
  - The other 2025 dimensions: Institutional Classification, Size, Award Level Focus, Student Access and Earnings
  - The 2021 Basic Classification (`C21BASIC`), the version most older studies use
- **Tables:**
  - `processed/ipeds_institutions.csv`: active institutions (system offices dropped), with
    labels in place of codes and a `carnegie` column (`R1`, `R2`, `RCU`, `Not designated`)
  - `processed/ipeds_county.csv`: per county, `ipeds_colleges` (Carnegie-classified institutions),
    `ipeds_r1`, `ipeds_r2` and `ipeds_rcu`, plus `ipeds_dist_college_mi` and
    `ipeds_dist_r1r2_mi` (population-weighted straight-line miles to the nearest one, computed like
    the library distance)
- **Caveats:**
  - Connecticut: IPEDS codes CT institutions by planning region, so each one is assigned to the
    old county of its nearest 2020 block-group population center, to match the index.
  - Institutions in Micronesia, the Marshall Islands and Palau have no US county.
  - The location is the main campus address. Branch campuses with their own IPEDS ID get their own
    row; satellite sites that report under a parent don't.

## Modeling dataset (target: Purdue Digital Divide Index)

The county modeling data has one row per county in the 50 states
and DC (3,143), with **66 separate features**, one column per measure, ready to feed a model. The
dependent variable is the **Purdue Digital Divide Index**; we don't calculate a score of our own.

| File | What it is |
|---|---|
| `model_county_features.csv` | IDs (`geoid`, `county_name`, `state_fips`, `state_abbr`, `county_type`, `households`, `n_imputed`) + features in interpretable units + target (`ddi_score`, `ddi_infa`, `ddi_se`, `ddi_year`, `has_ddi`) |
| `model_county_features_scaled.csv` | Same IDs and target, features **model-ready**: continuous features clipped to their 1st–99th percentiles and standardized (mean 0, SD 1); 0/1 flags left as 0/1 |
| `model_feature_dictionary.csv` | Per feature: `group`, `unit`, `binary`, `n_imputed`, clip bounds, mean/SD used for scaling, `near_duplicates` (\|Spearman ρ\| ≥ 0.9), `ddi_overlap`, description |

**How the features are prepared:** there are no missing values (10 gaps, filled with the state median).
Skewed measures are logged (distances, counts, income, rent, population, density), and categories
are 0/1 flags. `group` is only a tag for organizing features:

| Group | Features |
|---|---|
| connectivity (7) | reliable, wired, gigabit and fiber availability; unserved 25/3; 5G and 4G area coverage (FCC) |
| adoption (13) | any/wired broadband, no subscription, no internet access, cellular-only, satellite, smartphone-only, no computer, no laptop, computer without internet, low-income and 65+ offline, availability–adoption gap (ACS, FCC) |
| skills (8) | low/high literacy, literacy and numeracy averages, low numeracy (PIAAC); bachelor's+, no diploma, no-diploma-without-broadband (ACS) |
| access (13) | **library distance**, share within 1/5 mi and over 10 mi, libraries per 10k (PLS); college and R1/R2 distance, colleges per 100k, R1/R2/RCU counts, has R1/R2, research-university score (**IPEDS Carnegie**) |
| business_ai (7) | **state AI use** (6-cycle and latest), expected use, employee generative AI use, metro-or-state AI use, in-BTOS-metro flag, AI-use momentum (BTOS) |
| context (18) | income, poverty, low income, under-$35k, unemployment, Gini, SNAP, age, 65+, limited English, disability, renters, rent, population, density, rurality, metro, micro |

**Near-duplicates** (flagged in the dictionary; drop one of each pair for linear models, keep them all for trees):
`broadband_any` / `no_internet_sub` (ρ = −1.00); the four PIAAC literacy/numeracy measures (|ρ| ≥ 0.93);
`state_ai_use` / `state_ai_expected` / `local_ai_use`; `reliable_100_20` / `unserved_25_3`;
`log_library_dist` / `library_within_5mi`; income / low-income shares; `median_age` / `age65plus`.

**How our features compare with the DDI's inputs.** The DDI is computed from its own input columns, so
it's worth knowing which of our features measure the same thing. The dictionary records this for every
feature in three columns: `ddi_overlap`, `ddi_input` (the DDI column it corresponds to), and
`ddi_comparison` (a plain-language explanation).

- **"same measure"** (6 features): exactly the same definition as the DDI input (same ACS table, same
  lines, same denominator), only from a newer survey period. The DDI 2018 inputs are ACS **2014–2018**
  5-year estimates, and ours are ACS **2020–2024**. This was checked by recomputing the DDI inputs from
  ACS 2014–2018 for all 67 Alabama counties: every value matched the published file to the decimal.

  | Our feature | DDI input | Shared definition | DDI mean (2014–18) | Ours (2020–24) | Correlation |
  |---|---|---|---|---|---|
  | `no_internet_access` | `pHhldNoIntAcc` | B28002 line 13 "No Internet access" / households | 22.7% | 10.8% | 0.80 |
  | `no_computer` | `pHhldNoCompDev` | B28001 line 11 "No computer" / households | 16.6% | 7.3% | 0.77 |
  | `age65plus` | `pAge65+` | B01001 ages 65+ / total population | 18.4% | 20.4% | 0.92 |
  | `poverty_rate` | `pPov` | below poverty / poverty universe (B17001; our C17002 gives identical values) | 15.6% | 14.2% | 0.84 |
  | `no_hs_diploma` | `pLTHS` | B15003 lines 2–16 / adults 25+ | 13.4% | 10.9% | 0.91 |
  | `disability_rate` | `pDis` | B18101 with a disability / civilian noninstitutionalized population | 15.9% | 16.5% | 0.79 |

  So a high correlation between these and the DDI is partly built in, because the DDI is made of
  them. The differences reflect real change between the two periods (internet and computer gaps
  roughly halved) plus sampling noise.
- **"related"** (10 features): the same idea, measured differently, so the values aren't directly comparable.
  - `no_internet_sub` is broader than the DDI's "no internet access": it also counts households with
    access but no paid subscription. `broadband_any` is roughly its opposite.
  - `median_age` vs the 65+ share; `low_income_rate` (below 200% of poverty) vs poverty.
  - `gini_index` vs the DDI's income inequality ratio (a different formula; the DDI's isn't verified).
  - The five FCC availability features vs the DDI's median advertised download/upload speeds. The DDI
    uses FCC Form 477 (Dec 2018) speeds in Mbps; ours are shares of homes offered a speed tier, from the
    FCC Broadband Data Collection (Dec 2025), which replaced Form 477 in 2022.
- **blank**: no counterpart in the DDI, for example library and college access, literacy, business AI use
  and mobile coverage. These show what goes with the digital divide beyond the DDI's own ingredients.

**First comparison** (gradient boosting, folds grouped by state, R²):

| Features | `ddi_score` | `ddi_se` | `ddi_infa` |
|---|---|---|---|
| All 66 | 0.65 | 0.87 | 0.22 |
| Without the 6 same-measure features | 0.64 | 0.84 | 0.23 |
| Without any DDI-related feature | 0.56 | 0.80 | 0.14 |

The overall DDI is driven mostly by its socioeconomic sub-score (ρ = 0.90), which our features
explain well, even without the overlapping ones. The infrastructure/adoption sub-score is poorly
explained: in the 2018 file it tracks the 2018 advertised median speeds, which have changed a lot since.

**Modeling notes:**
- **Years differ:** the target is the 2018 DDI (ACS 2014–2018, FCC Dec 2018), while the features are
  2020–2025. Household internet gaps narrowed a lot in between: with the same definition, no internet
  access averaged 22.7% in the DDI inputs vs 10.8% in ACS 2020–24. Export the 2024 tab of the workbook as CSV into `data/raw/`, and the scripts
  pick the latest year automatically.
- **Missing target:** Rio Arriba County, NM (35039) has no DDI value (`has_ddi` = 0); drop it when fitting.
- **Grouped cross-validation:** BTOS features are constant within a state, so group folds by `state_fips`.
- **Scaling:** the scaled file is standardized on all counties at once, which is fine for exploration.
  For strict validation, fit the scaler inside the CV pipeline on the raw file instead.

## Source 7: Purdue Digital Divide Index (DDI), the target

- **Source:** Purdue Center for Regional Development, https://pcrd.purdue.edu/ddi. The workbook "US Counties
  DDI 2018-2024 Scores and Underlying Data.xlsx" has one tab per year; the 2018 tab was exported to
  `data/raw/US Counties DDI 2018-2024 Scores and Underlying Data.xlsx - 2018.csv`.
- **Loading:** every exported tab (`*DDI*.csv` in `data/raw/`) is read, with the year
  taken from the file name, into `processed/ddi_county.csv`.
- **Columns:**
  - `ddi_score` (DDI, 0–100, **higher = wider digital divide**)
  - `ddi_infa`: infrastructure/adoption sub-score
  - `ddi_se`: socioeconomic sub-score
  - The inputs: median download/upload speed (FCC Form 477, Dec 2018), and from ACS 2014–2018: % no
    internet access, % no computing device, % 65+, % poverty, % less than high school, % disability,
    and the income inequality ratio
- **Coverage:** 3,141 counties in the 2018 file. Alaska's old Valdez-Cordova (`02261`) is copied to
  02063 and 02066 (`ddi_from_02261`). Rio Arriba County, NM is missing.
- **Caveat:** Purdue's methodology page is an ArcGIS StoryMap that couldn't be read automatically.
  Confirm the sub-score definitions against their documentation before citing them.
