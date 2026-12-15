#### AI READINESS WORKING COPY
# Import the tools for data cleaning, geographic calculations, mapping and the
# Streamlit interface. Streamlit reruns this script when the user changes a control.

from pathlib import Path
import json
import html
import numpy as np
import pandas as pd
import folium
import streamlit as st

from folium.plugins import MarkerCluster
from branca.colormap import LinearColormap
from types import SimpleNamespace
from streamlit_folium import st_folium

from sklearn.neighbors import BallTree
from shapely.geometry import shape


# Use the wide layout to give the map and comparison charts more horizontal space.
st.set_page_config(page_title="AI Readiness Dashboard", layout="wide")
st.title("AI Readiness Dashboard")

#### 1. SET DATASET REFERENCE YEARS
# Use 2024 as the target year and keep the actual source years visible. These settings
# document the data vintages; they do not filter or update the CSV files.

REFERENCE_YEAR = 2024
DDI_YEAR = 2024
ACS_YEAR = 2024
FCC_YEAR = 2025
IMLS_YEAR = 2024
IPEDS_YEAR = 2024

# Keep track of the years represented by the datasets.
# The reference year does not change the original data.

# Build a source-year table for the README so users can distinguish the target year from
# actual data vintages.
dataset_years = pd.DataFrame({
    "Dataset": [
        "Digital Divide Index",
        "ACS",
        "FCC Broadband",
        "Public Libraries",
        "Colleges and Universities"
    ],
    "Year": [
        DDI_YEAR,
        "2020-2024",
        FCC_YEAR,
        IMLS_YEAR,
        "2024-2025"
    ]
})




#### 2. LOAD DATASETS
# Load the national county features, facility locations and county boundaries. Keep
# geographic IDs as strings so leading zeros are not lost.

# Resolve paths from the application location instead of the current working directory.
# This allows the same application to run locally and on Streamlit Cloud.
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

# County modeling features

# The preprocessed county file supplies the baseline model features; this app does not
# train a new model.
features = pd.read_csv(
    DATA_DIR / "model_county_features_scaled.csv",
    dtype={"geoid": str},
    low_memory=False,
    usecols=lambda column: column not in {"low_literacy", "high_literacy", "literacy_avg", "low_numeracy", "numeracy_avg"}
)

# Public libraries

# Read outlet-level records rather than system-level records because each outlet has its
# own location.
libraries = pd.read_csv(
    DATA_DIR / "pls_fy24_outlet_pud24i.csv",
    encoding="cp1252",
    dtype={"LIBID": str},
    low_memory=False
)

# Colleges and universities

# Preserve institution and county identifiers as text for geographic matching.
colleges = pd.read_csv(
    DATA_DIR / "college_details.csv",
    encoding="utf-8-sig",
    dtype={"UNITID": str, "COUNTYCD": str},
    low_memory=False
)

# County geographic boundaries

# Load polygon geometry separately from the statistical data so results can be joined by
# county ID.
with open(
    DATA_DIR / "us_county_boundaries.geojson",
    encoding="utf-8"
) as file:
    county_boundaries = json.load(file)


#### 3. DATA CLEANING FUNCTIONS
# Standardize county IDs to five digits and clean county names so the different sources
# can be matched consistently.

# Coerce invalid IDs to missing values, remove numeric formatting, and restore five-
# character FIPS codes.
def standardize_fips(series):
    return (
        pd.to_numeric(series, errors="coerce")
        .astype("Int64")
        .astype("string")
        .str.zfill(5)
    )


# Remove punctuation, spaces and the COUNTY suffix to reduce mismatches between naming
# conventions.
def normalize_county(series):
    return (
        series.astype("string")
        .str.upper()
        .str.strip()
        .str.replace(r"\s+COUNTY$", "", regex=True)
        .str.replace(r"[^A-Z0-9]", "", regex=True)
    )


#### 4. PREPARE COUNTY DATA
# Keep the national dataset for percentile comparisons and create a separate subset for
# the study area. Check for duplicate county IDs before joining resources.

features["FIPS"] = standardize_fips(features["geoid"])

features = features.set_index("FIPS")

# A duplicate county ID would make score lookups ambiguous, so stop rather than silently
# double-count.
assert features.index.is_unique

# Offer states represented in the national dataset, including DC when available.
state_names = dict(zip(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(),
    "Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|District of Columbia|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming".split("|")
))
state_options = sorted(features["state_abbr"].dropna().unique(), key=lambda code: state_names.get(code, code))
selected_state = st.sidebar.selectbox(
    "State", state_options,
    index=state_options.index("FL") if "FL" in state_options else 0,
    format_func=lambda code: state_names.get(code, code)
)
# Reset scenario controls when switching states to avoid carrying over removals.
if st.session_state.get("scenario_state") != selected_state:
    for key in list(st.session_state):
        if key.startswith("remove_") or key in {"removed_libraries", "removed_colleges", "county_selection"}:
            del st.session_state[key]
    st.session_state.scenario_state = selected_state

state_counties = features[features["state_abbr"] == selected_state].copy()
state_counties["county_key"] = normalize_county(state_counties["county_name"])
# Do not guess a county ID when normalized names are ambiguous.
unique_counties = state_counties[~state_counties["county_key"].duplicated(keep=False)]
county_lookup = dict(zip(unique_counties["county_key"], unique_counties.index))


#### 5. PREPARE PUBLIC LIBRARY DATA
# Match library county names to county IDs within the study area. Keep outside
# facilities in the data so nearby resources across state lines can still be
# considered.

libraries["FIPS"] = normalize_county(
    libraries["CNTY"]
).map(county_lookup)

# Restrict name-based matches to the study area to avoid matching identically named
# counties elsewhere.
libraries["FIPS"] = libraries["FIPS"].where(
    libraries["STABR"] == selected_state
)

# Keep facilities outside the selected area for distance calculations.


#### 6. PREPARE COLLEGE DATA
# Use the county ID supplied by IPEDS for local counts. Locations outside the study
# area remain available for the distance calculation.

colleges["FIPS"] = standardize_fips(
    colleges["COUNTYCD"]
)

colleges["FIPS"] = colleges["FIPS"].where(
    colleges["STABBR"] == selected_state
)


#### 7. CLEAN RESOURCE LOCATIONS
# Convert coordinates to numbers, exclude invalid locations and assign each facility a
# unique ID for the removal controls.

def clean_resources(dataframe, prefix):

    dataframe = dataframe.copy()

    dataframe["LATITUDE"] = pd.to_numeric(
        dataframe["LATITUDE"],
        errors="coerce"
    )

    dataframe["LONGITUD"] = pd.to_numeric(
        dataframe["LONGITUD"],
        errors="coerce"
    )

    # Apply a broad coordinate range check; this is not a precise geographic boundary
    # test.
    valid = (
        dataframe["LATITUDE"].between(18, 72)
        & dataframe["LONGITUD"].between(-180, -60)
    )

    print(
        f"{prefix}: {valid.sum():,} mapped, "
        f"{(~valid).sum():,} excluded"
    )

    dataframe = (
        dataframe.loc[valid]
        .reset_index(drop=True)
    )

    # Use a row-based identifier so outlets with the same name can be selected
    # independently.
    dataframe["RESOURCE_ID"] = (
        prefix + "_" + dataframe.index.astype(str)
    )

    return dataframe


libraries = clean_resources(libraries, "LIB")

colleges = clean_resources(colleges, "COL")


#### 8. IDENTIFY RESEARCH UNIVERSITIES
# Use the research classification field when present. If it is missing, the broader
# college dataset is a temporary proxy, not an exact research university list.

# Use research classifications when they are available.
# Otherwise keep the college data as an accessibility proxy.

if "CARNEGIERSCH" in colleges.columns:

    # Convert classification codes to numbers before selecting the configured research
    # categories.
    research_codes = pd.to_numeric(
        colleges["CARNEGIERSCH"],
        errors="coerce"
    )

    # Retain only records with the selected classification codes when that field is
    # available.
    colleges = colleges[
        research_codes.isin([1, 2])
    ].copy()

    university_method = "Research classification proxy"

else:

    university_method = "All postsecondary institutions proxy"

    print(
        "Research classifications are not available. "
        "College accessibility will be used as a temporary proxy."
    )


#### 9. SELECT COUNTY BOUNDARIES
# Match the map polygons to the county IDs used in the analysis and check that the
# expected number of boundaries is available.

state_boundaries = [
    feature
    for feature in county_boundaries["features"]
    if str(
        feature["properties"]["GEOID"]
    ).zfill(5) in state_counties.index
]

# Report boundary vintage mismatches rather than silently dropping counties.
matched_ids = {str(feature["properties"]["GEOID"]).zfill(5) for feature in state_boundaries}
missing_boundaries = state_counties.index.difference(list(matched_ids))
if len(missing_boundaries):
    st.warning(f"{len(missing_boundaries)} counties lack matching map boundaries. Distance estimates for them are unavailable.")
if not state_boundaries:
    st.error("No matching county boundaries are available for this state.")
    st.stop()


#### 10. DISPLAY DATASET SUMMARY
# Report the source years and resource counts to help check that the inputs were loaded
# correctly.

print("Reference year:", REFERENCE_YEAR)
print("DDI year:", DDI_YEAR)

print(f"Counties: {len(state_counties):,}")

print(
    f"Public libraries: "
    f"{libraries['FIPS'].isin(state_counties.index).sum():,}"
)

print(
    f"Colleges and universities: "
    f"{colleges['FIPS'].isin(state_counties.index).sum():,}"
)

print(f"County boundaries: {len(state_boundaries):,}")

print("University method:", university_method)


#### 11. DEFINE READINESS FEATURES
# Check that the county dataset contains the features needed for the index and convert
# them to numeric values before ranking.

# Five input features feed four components because the two library measures are
# combined.
MODEL_FEATURES = [
    "ddi_infa",
    "ddi_se",
    "log_library_dist",
    "libraries_per_10k",
    "log_r1r2_dist"
]

required_columns = MODEL_FEATURES + [
    "ddi_score",
    "households",
    "has_ddi"
]

# Fail early with a useful list of missing inputs rather than producing incomplete
# scores.
missing_columns = [
    column
    for column in required_columns
    if column not in features.columns
]

if missing_columns:

    raise ValueError(
        f"Missing model columns: {missing_columns}"
    )

# Invalid numeric entries become missing values instead of being treated as zero.
for column in required_columns:

    features[column] = pd.to_numeric(
        features[column],
        errors="coerce"
    )

state_counties = features[
    features["state_abbr"] == selected_state
].copy()


#### 12. CREATE PERCENTILE FUNCTIONS
# Rank values on a 0–100 scale, reversing the direction for measures where lower is
# better. Keep the original reference distribution fixed when evaluating a scenario.

# Convert each feature to a national percentile.
# Reverse the ranking when lower values are better.

def percentile_rank(series, higher=True):

    series = series.replace(
        [np.inf, -np.inf],
        np.nan
    )

    # Exclude missing observations from the percentile denominator.
    count = series.count()

    # Use a neutral midpoint when there are too few observations to establish a ranking.
    if count <= 1:

        return series.where(series.isna(), 50)

    return (
        (series.rank(ascending=higher) - 1)
        / (count - 1)
        * 100
    )


# Compare modified values against the original distribution.

def reference_rank(values, reference, higher=True):

    # Reverse the comparison for measures such as distance, where smaller values
    # indicate better access.
    direction = 1 if higher else -1

    reference = reference.replace(
        [np.inf, -np.inf],
        np.nan
    )

    reference_values = np.sort(
        reference.dropna().to_numpy() * direction
    )

    if len(reference_values) == 0:

        return pd.Series(
            np.nan,
            index=values.index
        )

    modified_values = values.to_numpy() * direction

    # Find the lower insertion position in the sorted reference distribution.
    left = np.searchsorted(
        reference_values,
        modified_values,
        side="left"
    )

    # Find the upper insertion position so tied values can receive an average rank.
    right = np.searchsorted(
        reference_values,
        modified_values,
        side="right"
    )

    # Convert insertion positions to percentiles and bound out-of-range values to the
    # 0–100 scale.
    percentiles = np.clip(
        (left + right - 1)
        / 2
        * 100
        / max(len(reference_values) - 1, 1),
        0,
        100
    )

    return pd.Series(
        percentiles,
        index=values.index
    ).where(values.notna())


#### 13. CALCULATE BASELINE AI READINESS
# Build the four equally weighted components from the national county data. Combine the
# library measures first, then rank the weighted composite to obtain the final
# readiness percentile.

baseline_readiness = pd.DataFrame(
    index=features.index
)

# Lower digital divide scores indicate better conditions.

baseline_readiness["Infrastructure"] = percentile_rank(
    features["ddi_infa"],
    higher=False
)

baseline_readiness["Socioeconomic"] = percentile_rank(
    features["ddi_se"],
    higher=False
)

# Shorter distances and more libraries improve accessibility.

baseline_readiness["Library Distance"] = percentile_rank(
    features["log_library_dist"],
    higher=False
)

baseline_readiness["Library Availability"] = percentile_rank(
    features["libraries_per_10k"],
    higher=True
)

# Average the distance and availability ranks; require both measures rather than
# silently dropping one.
baseline_readiness["Library Raw"] = baseline_readiness[
    [
        "Library Distance",
        "Library Availability"
    ]
].mean(
    axis=1,
    skipna=False
)

# Rank the combined library measure so it is comparable with the other components.
baseline_readiness["Library"] = percentile_rank(
    baseline_readiness["Library Raw"]
)

baseline_readiness["University"] = percentile_rank(
    features["log_r1r2_dist"],
    higher=False
)

# Give each of the four components the same weight.

# Combine the four component percentiles, or apply the eligibility mask in the
# subsequent assignment.
baseline_readiness["Composite"] = (
    baseline_readiness["Infrastructure"] * 0.25
    + baseline_readiness["Socioeconomic"] * 0.25
    + baseline_readiness["Library"] * 0.25
    + baseline_readiness["University"] * 0.25
)

# Combine the four component percentiles, or apply the eligibility mask in the
# subsequent assignment.
baseline_readiness["Composite"] = (
    baseline_readiness["Composite"]
    .where(features["has_ddi"] == 1)
)

# The final score is a relative national percentile, not a probability of AI adoption.
baseline_readiness["Readiness"] = percentile_rank(
    baseline_readiness["Composite"]
)




#### 14. CREATE COUNTY REFERENCE POINTS
# Choose one point inside each county polygon as the starting location for distance
# estimates. This is a geographic approximation rather than a population-weighted
# origin.

# Use one representative point per county for now.
# Population-weighted locations can be added later.

county_points = {}

for feature in state_boundaries:

    fips = str(
        feature["properties"]["GEOID"]
    ).zfill(5)

    # Convert the GeoJSON geometry into a Shapely object for spatial operations.
    geometry = shape(feature["geometry"])

    # Choose a point inside the polygon; this avoids assuming the geometric centroid
    # lies inside it.
    point = geometry.representative_point()

    county_points[fips] = [
        point.y,
        point.x
    ]

county_points = pd.DataFrame(
    county_points,
    index=["LATITUDE", "LONGITUD"]
).T

# Align the distance origins with the county index used throughout the model.
county_points = county_points.reindex(
    state_counties.index
)


#### 15. CALCULATE DISTANCE TO RESOURCES
# Use a haversine BallTree to find the nearest remaining facility. Distances are
# straight-line kilometers, not driving distances or travel times.

def calculate_distances(county_points, resources):

    # Represent the absence of any available destination as infinite distance.
    if resources.empty:

        return pd.Series(
            np.inf,
            index=county_points.index
        )

    # The haversine metric requires latitude and longitude in radians, not degrees.
    resource_coordinates = np.radians(
        resources[
            ["LATITUDE", "LONGITUD"]
        ].to_numpy()
    )

    valid_origins = county_points[["LATITUDE", "LONGITUD"]].notna().all(axis=1)
    if not valid_origins.any():
        return pd.Series(np.nan, index=county_points.index)
    county_coordinates = np.radians(
        county_points.loc[valid_origins, ["LATITUDE", "LONGITUD"]].to_numpy()
    )

    # Index facility coordinates for efficient nearest-neighbor searches on the sphere.
    tree = BallTree(
        resource_coordinates,
        metric="haversine"
    )

    # Request only the closest facility for each county reference point.
    distances, indices = tree.query(
        county_coordinates,
        k=1
    )

    # Convert the distances from radians to kilometers.

    return pd.Series(
        distances[:, 0] * 6371,
        index=county_points.index[valid_origins]
    ).reindex(county_points.index)


#### 16. CALCULATE RESOURCE AVAILABILITY
# Count libraries per 10,000 households as a temporary availability measure. Save the
# original distances and density before any facilities are removed.

def calculate_library_density(active_libraries):

    # Count individual outlets by county and explicitly retain counties with no outlets.
    library_counts = (
        active_libraries.groupby("FIPS")
        .size()
        .reindex(state_counties.index, fill_value=0)
    )

    # Use households as a temporary measure of availability.

    # Exclude nonpositive denominators to avoid division by zero.
    households = state_counties["households"].where(
        state_counties["households"] > 0
    )

    library_density = (
        library_counts / households * 10000
    )

    return library_density


# Store the original access measures as the comparison reference for every scenario.
baseline_library_distance = calculate_distances(
    county_points,
    libraries
)

baseline_university_distance = calculate_distances(
    county_points,
    colleges
)

baseline_library_density = calculate_library_density(
    libraries
)


 
#### 17. SELECT COUNTIES AND RESOURCES
# Store applied removals in session state so they survive Streamlit reruns. County and
# search filters control the visible choices; applying a selection preserves removals
# outside those choices.

# Initialize removal sets only once per session so ordinary widget changes do not erase
# the scenario.
if "removed_libraries" not in st.session_state:
    st.session_state.removed_libraries = set()
    st.session_state.removed_colleges = set()

removed_libraries = st.session_state.removed_libraries
removed_colleges = st.session_state.removed_colleges

# Display readable county names while retaining FIPS codes as the selected values.
selected_counties = st.sidebar.multiselect(
    "Counties", list(state_counties.sort_values("county_name").index),
    format_func=lambda fips: state_counties.loc[fips, "county_name"],
    key="county_selection"
)

# An empty selection means all counties, rather than an empty map.
def get_selected_counties():
    return selected_counties or list(state_counties.index)

resource_search = st.sidebar.text_input("Find a library or college")

# Clear both the applied removals and the associated checkbox state.
if st.sidebar.button("Reset All Resources"):
    removed_libraries.clear()
    removed_colleges.clear()
    for key in list(st.session_state):
        if key.startswith("remove_"):
            del st.session_state[key]

# Group checkbox changes so the user can apply several removals together.
with st.sidebar.form("resource_removal"):
    selected_resources = []
    for dataframe, name_column, removed, label in [
        (libraries, "LIBNAME", removed_libraries, "Public Libraries"),
        (colleges, "INSTNM", removed_colleges, "Colleges and Universities")
    ]:
        # Limit the facility choices to the selected counties before applying the name
        # search.
        subset = dataframe[dataframe["FIPS"].isin(get_selected_counties())]
        subset = subset[subset[name_column].astype(str).str.contains(resource_search, case=False, regex=False)]
        # Remember which facilities are visible so hidden selections are not
        # accidentally reset.
        visible_ids = set(subset["RESOURCE_ID"])
        with st.expander(label):
            checked_ids = set()
            with st.container(height=260):
                for _, row in subset.sort_values(name_column).iterrows():
                    resource_id = row["RESOURCE_ID"]
                    if st.checkbox(f"{row[name_column]} - {row['CITY']}", value=resource_id in removed, key="remove_" + resource_id):
                        checked_ids.add(resource_id)
        selected_resources.append((removed, visible_ids, checked_ids))
    # Update only the visible subset of the stored removal sets when the form is
    # submitted.
    if st.form_submit_button("Apply Removals"):
        for removed, visible_ids, checked_ids in selected_resources:
            removed.difference_update(visible_ids)
            removed.update(checked_ids)

#### 20. CREATE MAP CONTROLS
# Let the user choose the displayed measure, polygon opacity and marker visibility.
# Hiding a marker does not remove the facility from the model.

map_selector = SimpleNamespace(value=st.sidebar.selectbox("Map Layer", ["Simulated Readiness", "Baseline Readiness", "Readiness Change", "Published DDI"]))
opacity_slider = SimpleNamespace(value=st.sidebar.slider("Opacity", 0.0, 1.0, 0.7))
show_libraries = SimpleNamespace(value=st.sidebar.checkbox("Show Public Libraries", True))
show_colleges = SimpleNamespace(value=st.sidebar.checkbox("Show Colleges and Universities", True))
show_removed = SimpleNamespace(value=st.sidebar.checkbox("Show Removed Resources", False))

#### 23. CALCULATE MODIFIED AI READINESS
# Exclude selected facilities and recalculate access. Use changes in local proxy
# percentiles to adjust the national baseline components, leaving DDI inputs unchanged.
# This is a scenario approximation, not a causal model.


def calculate_scenario():

    # Create a scenario-specific copy without deleting records from the original source.
    active_libraries = libraries[
        ~libraries["RESOURCE_ID"].isin(removed_libraries)
    ].copy()

    # Apply the same exclusion logic to the institution records.
    active_colleges = colleges[
        ~colleges["RESOURCE_ID"].isin(removed_colleges)
    ].copy()

    # Recalculate access after removing the selected facilities.

    modified_library_distance = calculate_distances(
        county_points,
        active_libraries
    )

    modified_university_distance = calculate_distances(
        county_points,
        active_colleges
    )

    modified_library_density = calculate_library_density(
        active_libraries
    )

    # Compare the original and modified accessibility measures.

    # Use log1p to compress large distances while allowing a distance of zero.
    baseline_library_distance_log = np.log1p(
        baseline_library_distance
    )

    modified_library_distance_log = np.log1p(
        modified_library_distance
    )

    baseline_university_distance_log = np.log1p(
        baseline_university_distance
    )

    modified_university_distance_log = np.log1p(
        modified_university_distance
    )

    # Measure the shift against the original local distance distribution, not a newly
    # ranked scenario distribution.
    library_distance_change = (
        reference_rank(
            modified_library_distance_log,
            baseline_library_distance_log,
            higher=False
        )
        - reference_rank(
            baseline_library_distance_log,
            baseline_library_distance_log,
            higher=False
        )
    )

    # Higher outlet density is favorable, so the ranking direction differs from
    # distance.
    library_density_change = (
        reference_rank(
            modified_library_density,
            baseline_library_density,
            higher=True
        )
        - reference_rank(
            baseline_library_density,
            baseline_library_density,
            higher=True
        )
    )

    # Estimate the change in university access using the same fixed-reference approach.
    university_distance_change = (
        reference_rank(
            modified_university_distance_log,
            baseline_university_distance_log,
            higher=False
        )
        - reference_rank(
            baseline_university_distance_log,
            baseline_university_distance_log,
            higher=False
        )
    )

    # Start with the national baseline component scores for the study counties.
    modified_readiness = baseline_readiness.loc[
        state_counties.index
    ].copy()

    # Apply the estimated accessibility changes to the original scores.

    # Add the local proxy rank shift to the baseline component and keep the result
    # within valid bounds.
    modified_readiness["Library Distance"] = (
        modified_readiness["Library Distance"]
        + library_distance_change
    ).clip(0, 100)

    modified_readiness["Library Availability"] = (
        modified_readiness["Library Availability"]
        + library_density_change
    ).clip(0, 100)

    modified_readiness["Library Raw"] = (
        modified_readiness[
            [
                "Library Distance",
                "Library Availability"
            ]
        ].mean(
            axis=1,
            skipna=False
        )
    )

    # Compare the revised combined library measure with the original national library
    # distribution.
    modified_readiness["Library"] = reference_rank(
        modified_readiness["Library Raw"],
        baseline_readiness["Library Raw"]
    )

    modified_readiness["University"] = (
        modified_readiness["University"]
        + university_distance_change
    ).clip(0, 100)

    # Leave infrastructure and socioeconomic conditions unchanged.

    modified_readiness["Composite"] = (
        modified_readiness["Infrastructure"] * 0.25
        + modified_readiness["Socioeconomic"] * 0.25
        + modified_readiness["Library"] * 0.25
        + modified_readiness["University"] * 0.25
    )

    modified_readiness["Composite"] = (
        modified_readiness["Composite"]
        .where(state_counties["has_ddi"] == 1)
    )

    # Use the original national distribution for comparison.

    # Keep the national comparison population fixed so scenario scores remain comparable
    # to baseline scores.
    modified_readiness["Readiness"] = reference_rank(
        modified_readiness["Composite"],
        baseline_readiness["Composite"]
    )

    original_readiness = baseline_readiness.loc[
        state_counties.index,
        "Readiness"
    ]

    simulated_readiness = modified_readiness["Readiness"].where(county_points.notna().all(axis=1))

    # Resetting all facilities should return the original scores.

    # Explicitly restore the original final scores when no removals are applied.
    if not removed_libraries and not removed_colleges:

        simulated_readiness = original_readiness.copy()

    # Collect the map, chart and table inputs in one county-indexed result table.
    results = pd.DataFrame({
        "County": state_counties["county_name"],
        "Published DDI": state_counties["ddi_score"],
        "Baseline Readiness": original_readiness,
        "Simulated Readiness": simulated_readiness,
        "Readiness Change": (
            simulated_readiness - original_readiness
        ),
        "Baseline Library Distance": baseline_library_distance,
        "Modified Library Distance": modified_library_distance,
        "Baseline University Distance": baseline_university_distance,
        "Modified University Distance": modified_university_distance
    })

    # Retain individual component scores to explain which parts of the index changed.
    for component in ["Infrastructure", "Socioeconomic", "Library", "University"]:
        results["Baseline " + component] = baseline_readiness.loc[state_counties.index, component]
        results["Simulated " + component] = modified_readiness[component]

    # Compare the original and remaining library counts.

    results["Baseline Libraries"] = (
        libraries.groupby("FIPS")
        .size()
        .reindex(state_counties.index, fill_value=0)
    )

    results["Active Libraries"] = (
        active_libraries.groupby("FIPS")
        .size()
        .reindex(state_counties.index, fill_value=0)
    )

    results["Removed Libraries"] = (
        results["Baseline Libraries"]
        - results["Active Libraries"]
    )

    # Compare the original and remaining college counts.

    results["Baseline Colleges"] = (
        colleges.groupby("FIPS")
        .size()
        .reindex(state_counties.index, fill_value=0)
    )

    results["Active Colleges"] = (
        active_colleges.groupby("FIPS")
        .size()
        .reindex(state_counties.index, fill_value=0)
    )

    results["Removed Colleges"] = (
        results["Baseline Colleges"]
        - results["Active Colleges"]
    )

    # Return both the numerical results and the remaining facility records needed for
    # map markers.
    return results, active_libraries, active_colleges


#### 24. CREATE MAP COLOR SCALES
# Use green for higher readiness and lower digital divide. Use a separate diverging
# scale for changes so losses and gains are easy to distinguish.

def create_color_scale():

    # Use zero as the midpoint; values beyond the fixed endpoints receive the endpoint
    # colors.
    if map_selector.value == "Readiness Change":

        return LinearColormap(
            colors=["red", "white", "green"],
            vmin=-5,
            vmax=5,
            caption="Readiness Change"
        )

    # Reverse the color direction because a larger digital divide score is unfavorable.
    elif map_selector.value == "Published DDI":

        return LinearColormap(
            colors=["green", "yellow", "red"],
            vmin=0,
            vmax=100,
            caption=f"Published DDI ({DDI_YEAR})"
        )

    return LinearColormap(
        colors=["red", "yellow", "green"],
        vmin=0,
        vmax=100,
        caption=map_selector.value
    )


#### 25. CREATE INTERACTIVE MAP
# Join the scenario results to county polygons and add facility markers. Only selected
# counties are displayed, although the scenario calculations cover the full study area.

def create_map(results, active_libraries, active_colleges):

    selected_counties = get_selected_counties()

    # Set the initial map view and use OpenStreetMap as the base tile layer.
    m = folium.Map(
        location=county_points.dropna().mean().tolist(),
        zoom_start=5,
        tiles="OpenStreetMap",
        prefer_canvas=True,
        control_scale=True
    )

    color_scale = create_color_scale()

    selected_features = []

    # List the result fields that will be copied into each polygon for styling and hover
    # details.
    map_columns = [
        "Published DDI",
        "Baseline Readiness",
        "Simulated Readiness",
        "Readiness Change",
        "Baseline Libraries",
        "Active Libraries",
        "Removed Libraries",
        "Baseline Colleges",
        "Active Colleges",
        "Removed Colleges",
        "Baseline University Distance",
        "Modified University Distance"
    ]

    for feature in state_boundaries:

        fips = str(
            feature["properties"]["GEOID"]
        ).zfill(5)

        if fips not in selected_counties:

            continue

        # Copy the original properties so rendering does not mutate the source geometry.
        properties = feature["properties"].copy()

        for column in map_columns:

            value = results.loc[fips, column]

            # Convert finite values to ordinary numbers and missing or infinite values
            # to null for GeoJSON.
            properties[column] = (
                round(float(value), 3)
                if pd.notna(value) and np.isfinite(value)
                else None
            )

        selected_features.append({
            **feature,
            "properties": properties
        })

    # Package the selected polygons as a valid GeoJSON feature collection.
    selected_boundaries = {
        "type": "FeatureCollection",
        "features": selected_features
    }


    #### COUNTY HEATMAP STYLING
    # Choose each polygon color from the selected metric and show missing values in
    # gray.

    def county_style(feature):

        value = feature["properties"][map_selector.value]

        return {
            "fillColor": (
                color_scale(value)
                if value is not None
                else "gray"
            ),
            "color": "#555555",
            "weight": 1,
            "fillOpacity": opacity_slider.value
        }


    #### COUNTY HEATMAP
    # Attach the county results to hover tooltips so the user can inspect individual
    # scores and resource counts.

    county_layer = folium.GeoJson(
        selected_boundaries,
        name=map_selector.value,
        style_function=county_style,

        highlight_function=lambda feature: {
            "weight": 3,
            "color": "black",
            "fillOpacity": 0.85
        },

        tooltip=folium.GeoJsonTooltip(
            fields=["NAME"] + map_columns,

            aliases=[
                "County:",
                "Published DDI:",
                "Baseline Readiness:",
                "Simulated Readiness:",
                "Readiness Change:",
                "Original Libraries:",
                "Active Libraries:",
                "Removed Libraries:",
                "Original Colleges:",
                "Active Colleges:",
                "Removed Colleges:",
                "Original university distance (km):",
                "Modified university distance (km):"
            ],

            sticky=True
        )
    ).add_to(m)

    if selected_features:

        m.fit_bounds(county_layer.get_bounds())

    color_scale.add_to(m)


    #### PUBLIC LIBRARY MARKERS
    # Group active library markers to reduce clutter and show facility details in
    # popups.

    if show_libraries.value:

        library_cluster = MarkerCluster(
            name="Public Libraries",
            options={
                "chunkedLoading": True,
                "removeOutsideVisibleBounds": True,
                "maxClusterRadius": 60
            }
        ).add_to(m)

        displayed_libraries = active_libraries[
            active_libraries["FIPS"].isin(selected_counties)
        ]

        for _, row in displayed_libraries.iterrows():

            # Escape facility text before embedding it in HTML to avoid interpreting
            # source text as markup.
            popup = folium.Popup(
                f"""
                <b>{html.escape(str(row['LIBNAME']))}</b>
                <br>Type: Public Library
                <br>County: {html.escape(str(row['CNTY']))}
                <br>City: {html.escape(str(row['CITY']))}
                <br>Address: {html.escape(str(row['ADDRESS']))}
                """,
                max_width=300
            )

            folium.Marker(
                location=[
                    row["LATITUDE"],
                    row["LONGITUD"]
                ],
                popup=popup,
                tooltip=html.escape(str(row["LIBNAME"])),
                icon=folium.Icon(
                    color="blue",
                    icon="book",
                    prefix="fa"
                )
            ).add_to(library_cluster)


    #### COLLEGE AND UNIVERSITY MARKERS
    # Display active institutions using a separate marker layer so they can be
    # distinguished from libraries.

    if show_colleges.value:

        college_cluster = MarkerCluster(
            name="Colleges and Universities",
            options={
                "chunkedLoading": True,
                "removeOutsideVisibleBounds": True,
                "maxClusterRadius": 60
            }
        ).add_to(m)

        displayed_colleges = active_colleges[
            active_colleges["FIPS"].isin(selected_counties)
        ]

        for _, row in displayed_colleges.iterrows():

            # Escape facility text before embedding it in HTML to avoid interpreting
            # source text as markup.
            popup = folium.Popup(
                f"""
                <b>{html.escape(str(row['INSTNM']))}</b>
                <br>Type: Postsecondary Institution
                <br>County: {html.escape(str(row['COUNTYNM']))}
                <br>City: {html.escape(str(row['CITY']))}
                <br>Address: {html.escape(str(row['ADDR']))}
                """,
                max_width=300
            )

            folium.Marker(
                location=[
                    row["LATITUDE"],
                    row["LONGITUD"]
                ],
                popup=popup,
                tooltip=html.escape(str(row["INSTNM"])),
                icon=folium.Icon(
                    color="purple",
                    icon="graduation-cap",
                    prefix="fa"
                )
            ).add_to(college_cluster)


    #### REMOVED RESOURCE MARKERS
    # Keep removed facilities available as an optional red marker layer for checking
    # the scenario.

    removed_cluster = MarkerCluster(
        name="Removed Resources",
        show=show_removed.value
    ).add_to(m)

    # Retrieve removed records from the original dataset so their former locations can
    # still be shown.
    removed_library_rows = libraries[
        libraries["RESOURCE_ID"].isin(removed_libraries)
        & libraries["FIPS"].isin(selected_counties)
    ]

    removed_college_rows = colleges[
        colleges["RESOURCE_ID"].isin(removed_colleges)
        & colleges["FIPS"].isin(selected_counties)
    ]

    for _, row in removed_library_rows.iterrows():

        folium.Marker(
            location=[
                row["LATITUDE"],
                row["LONGITUD"]
            ],
            tooltip=(
                "Removed: "
                + html.escape(str(row["LIBNAME"]))
            ),
            icon=folium.Icon(
                color="red",
                icon="times",
                prefix="fa"
            )
        ).add_to(removed_cluster)

    for _, row in removed_college_rows.iterrows():

        folium.Marker(
            location=[
                row["LATITUDE"],
                row["LONGITUD"]
            ],
            tooltip=(
                "Removed: "
                + html.escape(str(row["INSTNM"]))
            ),
            icon=folium.Icon(
                color="red",
                icon="times",
                prefix="fa"
            )
        ).add_to(removed_cluster)


    #### MAP LAYER CONTROLS
    # Allow map layers to be toggled independently without changing the applied
    # removals.

    folium.LayerControl(
        collapsed=False
    ).add_to(m)

    return m



#### 26. DISPLAY SCENARIO RESULTS
# Calculate the current scenario and subset the results for the selected counties.
# Summary scores are unweighted county means, not population-weighted state scores.

results, active_libraries, active_colleges = calculate_scenario()
# Apply the county filter to the summary only after computing the full scenario.
selected_results = results.loc[get_selected_counties()]
selected_baseline = selected_results["Baseline Readiness"].mean()
selected_modified = selected_results["Simulated Readiness"].mean()
# Report the difference in percentile points, not a relative percentage change.
readiness_change = selected_modified - selected_baseline
st.caption(f"{state_names.get(selected_state, selected_state)} | 2024-centered assessment | Published DDI: {DDI_YEAR} | {university_method}")
st.caption("Accessibility estimates are approximate. Published DDI remains unchanged.")

#### 27. INTERACTIVE MAP
# Render the map first, immediately below the dashboard heading and source-year
# captions.

m = create_map(results, active_libraries, active_colleges)
# Embed the map without returning interaction objects that are not needed for this
# dashboard.
st_folium(m, height=650, use_container_width=True, returned_objects=[])

#### 28. SCENARIO SUMMARY
# Show baseline and simulated readiness with progress bars, then compare estimated
# resource distances. Keep the published DDI separate because the scenario does not
# change it.

with st.container(border=True):
    st.subheader("Scenario Summary")
    st.write(str(selected_results["County"].iloc[0]) if len(selected_results) == 1 else f"{len(selected_results)} counties — unweighted county means")
    st.caption(f"{selected_results['Removed Colleges'].sum():,} colleges and {selected_results['Removed Libraries'].sum():,} libraries removed in selected counties")
    for label, score in [("Baseline AI Readiness", selected_baseline), ("Simulated AI Readiness", selected_modified)]:
        st.metric(label, f"{score:.3f} / 100", delta=f"{readiness_change:+.3f} points" if label.startswith("Simulated") else None)
        # Only draw progress bars for finite scores and convert the percentile to a 0–1
        # fraction.
        if np.isfinite(score):
            st.progress(float(np.clip(score / 100, 0, 1)))
    for resource in ["University", "Library"]:
        st.divider()
        st.write(f"**Estimated distance to nearest {resource.lower()}**")
        before = selected_results[f"Baseline {resource} Distance"].mean()
        after = selected_results[f"Modified {resource} Distance"].mean()
        left, right = st.columns(2)
        left.metric("Before removal", f"{before:.2f} km")
        right.metric("After removal", f"{after:.2f} km")
        # Calculate relative distance change only when both distances are finite and the
        # original distance is positive.
        if np.isfinite(before) and np.isfinite(after) and before > 0:
            change = (after / before - 1) * 100
            st.caption(f"Distance change: {change:+.1f}%")
    st.divider()
    st.metric(f"Published DDI ({DDI_YEAR}) — unchanged", f"{selected_results['Published DDI'].mean():.2f}")

#### 29. GRAPHS AND DOCUMENTATION
# Use the same scenario results for the comparison charts, component breakdown,
# downloadable county data and README.

# Keep detailed analysis below the map and summary so the main geographic view appears
# first.
scenario_tab, components_tab, data_tab, readme_tab = st.tabs([
    "Scenario Analysis", "Model Breakdown", "County Data", "README"
])
with scenario_tab:
    # Compare the same counties before and after applying the removals.
    st.subheader("Baseline vs simulated readiness")
    st.bar_chart(selected_results.set_index("County")[["Baseline Readiness", "Simulated Readiness"]])
    for resource in ["University", "Library"]:
        st.subheader(f"{resource} accessibility (km)")
        st.bar_chart(selected_results.set_index("County")[[f"Baseline {resource} Distance", f"Modified {resource} Distance"]].replace([np.inf, -np.inf], np.nan))
    st.subheader("Readiness change across all counties")
    st.caption("Includes neighboring counties, even when they are not selected.")
    st.bar_chart(results.sort_values("Readiness Change").set_index("County")[["Readiness Change"]])
with components_tab:
    # Show the component scores separately from the final national percentile.
    st.subheader("Four equally weighted components")
    component_names = ["Infrastructure", "Socioeconomic", "Library", "University"]
    # Summarize each component independently using unweighted means across the selected
    # counties.
    component_scores = pd.DataFrame({
        "Baseline": [selected_results["Baseline " + name].mean() for name in component_names],
        "Simulated": [selected_results["Simulated " + name].mean() for name in component_names],
        "Weight (%)": [25] * 4
    }, index=component_names)
    st.bar_chart(component_scores[["Baseline", "Simulated"]])
    st.dataframe(component_scores.round(3))
    st.caption("The weighted composite is converted to a national percentile; component changes do not directly equal final percentile changes.")
with data_tab:
    # Export either the selected counties or the full scenario results.
    # Round the display for readability; CSV exports retain the original numeric
    # precision.
    st.dataframe(selected_results.round(3))
    st.download_button("Download selected results", selected_results.to_csv(), "readiness_results.csv")
    st.download_button("Download all county results", results.to_csv(), "all_county_results.csv")
with readme_tab:
    # Keep instructions, source links and modeling limitations in the dashboard.
    st.header("README — AI Readiness Dashboard")
    st.markdown("""### Purpose
Explore county-level AI readiness and estimated changes in educational resource accessibility.

### How to use the dashboard
Select a state, select counties, select facilities in the sidebar, and click Apply Removals. Reset All Resources restores the baseline. Switching states resets removals. Scenario adjustments use the selected state as the local reference; national baseline percentiles remain fixed. Map visibility controls do not remove facilities. Graphs and the summary update after applying removals.

### Methodology
The index combines reversed DDI infrastructure and socioeconomic percentiles, library distance and availability, and research university accessibility. Each component receives 25% weight. The composite is ranked against a fixed national baseline. Published DDI measures digital divide (higher is worse); readiness is a percentile (higher is better).

### Limitations
This is a 2024-centered assessment, not a strictly 2024 dataset. Year settings document source vintages and do not automatically filter data. Scenario distances use representative county points and straight-line distances, not population-weighted travel distances. Library density uses households as a proxy. Accessibility changes use local proxy ranks to adjust national baseline components. Results are not causal estimates or forecasts. University classification may use a proxy when research classifications are unavailable.

### Sources
- [Purdue Digital Divide Index](https://pcrd.purdue.edu/)
- [ACS](https://www.census.gov/programs-surveys/acs)
- [FCC National Broadband Map](https://broadbandmap.fcc.gov/)
- [IMLS Public Libraries Survey](https://www.imls.gov/research-evaluation/data-collection/public-libraries-survey)
- [IPEDS](https://nces.ed.gov/ipeds/)
- [Census BTOS](https://www.census.gov/hfp/btos/)
- [Census cartographic boundaries](https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html)
""")
    # Show the actual source vintages alongside the methodology and limitations.
    st.dataframe(dataset_years, hide_index=True)
    st.caption("BTOS: 2023–2026 context; not a direct input to the four-component scenario score.")
    st.write("University method:", university_method)
