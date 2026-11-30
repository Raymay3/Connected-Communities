
import streamlit as st
import pandas as pd
import folium
import json
import html

from pathlib import Path
from streamlit_folium import st_folium
from folium.plugins import MarkerCluster
from branca.colormap import LinearColormap

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="AI Readiness Dashboard",
    page_icon="🌐",
    layout="wide"
)

st.title("AI Readiness Dashboard")

st.caption(
    "United States — Educational Resource Accessibility "
    "and Adult Literacy"
)

# ==========================================
# FILE PATHS
# ==========================================

DATA_PATH = Path(__file__).resolve().parent / "data"

# ==========================================
# STATE INFORMATION
# ==========================================

STATES = {
    "AL": ("Alabama", "01"),
    "AK": ("Alaska", "02"),
    "AZ": ("Arizona", "04"),
    "AR": ("Arkansas", "05"),
    "CA": ("California", "06"),
    "CO": ("Colorado", "08"),
    "CT": ("Connecticut", "09"),
    "DE": ("Delaware", "10"),
    "DC": ("District of Columbia", "11"),
    "FL": ("Florida", "12"),
    "GA": ("Georgia", "13"),
    "HI": ("Hawaii", "15"),
    "ID": ("Idaho", "16"),
    "IL": ("Illinois", "17"),
    "IN": ("Indiana", "18"),
    "IA": ("Iowa", "19"),
    "KS": ("Kansas", "20"),
    "KY": ("Kentucky", "21"),
    "LA": ("Louisiana", "22"),
    "ME": ("Maine", "23"),
    "MD": ("Maryland", "24"),
    "MA": ("Massachusetts", "25"),
    "MI": ("Michigan", "26"),
    "MN": ("Minnesota", "27"),
    "MS": ("Mississippi", "28"),
    "MO": ("Missouri", "29"),
    "MT": ("Montana", "30"),
    "NE": ("Nebraska", "31"),
    "NV": ("Nevada", "32"),
    "NH": ("New Hampshire", "33"),
    "NJ": ("New Jersey", "34"),
    "NM": ("New Mexico", "35"),
    "NY": ("New York", "36"),
    "NC": ("North Carolina", "37"),
    "ND": ("North Dakota", "38"),
    "OH": ("Ohio", "39"),
    "OK": ("Oklahoma", "40"),
    "OR": ("Oregon", "41"),
    "PA": ("Pennsylvania", "42"),
    "RI": ("Rhode Island", "44"),
    "SC": ("South Carolina", "45"),
    "SD": ("South Dakota", "46"),
    "TN": ("Tennessee", "47"),
    "TX": ("Texas", "48"),
    "UT": ("Utah", "49"),
    "VT": ("Vermont", "50"),
    "VA": ("Virginia", "51"),
    "WA": ("Washington", "53"),
    "WV": ("West Virginia", "54"),
    "WI": ("Wisconsin", "55"),
    "WY": ("Wyoming", "56")
}

# ==========================================
# LOAD DATASETS
# ==========================================

@st.cache_data
def load_data():

    libraries = pd.read_csv(
        DATA_PATH / "us_libraries.csv",
        dtype={"LIBID": str}
    )

    colleges = pd.read_csv(
        DATA_PATH / "us_colleges.csv",
        dtype={
            "COUNTYCD": str,
            "UNITID": str
        }
    )

    literacy = pd.read_csv(
        DATA_PATH / "us_adult_literacy.csv",
        dtype={"FIPS": str}
    )

    with open(
        DATA_PATH / "us_county_boundaries.geojson",
        encoding="utf-8"
    ) as f:

        boundaries = json.load(f)

    colleges["COUNTYCD"] = (
        colleges["COUNTYCD"].str.zfill(5)
    )

    literacy["FIPS"] = (
        literacy["FIPS"].str.zfill(5)
    )

    # Unique identifiers for individual resources
    # LIBID alone may identify multiple outlets

    libraries["RESOURCE_ID"] = (
        "LIB_" + libraries.index.astype(str)
    )

    colleges["RESOURCE_ID"] = (
        "COL_" + colleges.index.astype(str)
    )

    return libraries, colleges, literacy, boundaries


try:

    libraries, colleges, literacy, boundaries = load_data()

except Exception as e:

    st.error(f"Unable to load dashboard datasets: {e}")
    st.stop()

# ==========================================
# SESSION STATE
# ==========================================

if "removed_libraries" not in st.session_state:

    st.session_state.removed_libraries = set()

if "removed_colleges" not in st.session_state:

    st.session_state.removed_colleges = set()

if "resource_version" not in st.session_state:

    st.session_state.resource_version = 0

# ==========================================
# COUNTY REFERENCE TABLE
# ==========================================

county_records = []

for feature in boundaries["features"]:

    properties = feature["properties"]

    county_records.append({
        "FIPS": str(properties["GEOID"]).zfill(5),
        "COUNTY": properties["NAME"],
        "STATEFP": str(properties["STATEFP"]).zfill(2)
    })

county_reference = pd.DataFrame(county_records)

# ==========================================
# NORMALIZE COUNTY NAMES
# ==========================================

def normalize_county(series):

    return (
        series.fillna("")
        .astype(str)
        .str.upper()
        .str.strip()
        .str.replace(
            r"\s+(COUNTY|PARISH|BOROUGH|CENSUS AREA)$",
            "",
            regex=True
        )
    )

# ==========================================
# SIDEBAR: GEOGRAPHIC FILTERS
# ==========================================

st.sidebar.header("Geographic Filters")

state_options = ["All United States"] + sorted(
    [value[0] for value in STATES.values()]
)

# Default dashboard to Florida

selected_state = st.sidebar.selectbox(
    "Select State",
    state_options,
    index=state_options.index("Florida")
)

filtered_libraries = libraries.copy()
filtered_colleges = colleges.copy()
filtered_literacy = literacy.copy()
filtered_counties = county_reference.copy()

selected_counties = []

# ==========================================
# STATE FILTER
# ==========================================

if selected_state != "All United States":

    state_abbr = next(
        key for key, value in STATES.items()
        if value[0] == selected_state
    )

    state_fips = STATES[state_abbr][1]

    filtered_libraries = libraries[
        libraries["STABR"] == state_abbr
    ].copy()

    filtered_colleges = colleges[
        colleges["STABBR"] == state_abbr
    ].copy()

    filtered_literacy = literacy[
        literacy["FIPS"].str[:2] == state_fips
    ].copy()

    filtered_counties = county_reference[
        county_reference["STATEFP"] == state_fips
    ].copy()

    county_options = sorted(
        filtered_counties["COUNTY"].unique()
    )

    # Select multiple counties simultaneously

    selected_counties = st.sidebar.multiselect(
        "Select Counties",
        options=county_options,
        default=[],
        key=f"counties_{state_abbr}",
        help="Leave empty to display the entire state."
    )

    # ======================================
    # MULTIPLE COUNTY FILTER
    # ======================================

    if selected_counties:

        filtered_counties = filtered_counties[
            filtered_counties["COUNTY"].isin(
                selected_counties
            )
        ].copy()

        selected_fips = filtered_counties[
            "FIPS"
        ].tolist()

        normalized_selected = normalize_county(
            pd.Series(selected_counties)
        ).tolist()

        filtered_libraries = filtered_libraries[
            normalize_county(
                filtered_libraries["CNTY"]
            ).isin(normalized_selected)
        ].copy()

        filtered_colleges = filtered_colleges[
            filtered_colleges["COUNTYCD"].isin(
                selected_fips
            )
        ].copy()

        filtered_literacy = filtered_literacy[
            filtered_literacy["FIPS"].isin(
                selected_fips
            )
        ].copy()

# ==========================================
# BASELINE RESOURCE DATASETS
# ==========================================

baseline_libraries = filtered_libraries.copy()
baseline_colleges = filtered_colleges.copy()

# ==========================================
# SIDEBAR: MAP LAYERS
# ==========================================

st.sidebar.divider()
st.sidebar.header("Map Layers")

show_libraries = st.sidebar.checkbox(
    "Show Public Libraries",
    value=True
)

show_colleges = st.sidebar.checkbox(
    "Show Colleges and Universities",
    value=True
)

show_literacy = st.sidebar.checkbox(
    "Show Adult Literacy Heatmap",
    value=True
)

show_boundaries = st.sidebar.checkbox(
    "Show County Boundaries",
    value=False
)

heatmap_opacity = st.sidebar.slider(
    "Literacy Heatmap Opacity",
    min_value=0.0,
    max_value=1.0,
    value=0.7,
    step=0.1
)

# ==========================================
# SIDEBAR: RESOURCE MANAGEMENT
# ==========================================

st.sidebar.divider()
st.sidebar.header("Resource Management")

st.sidebar.caption(
    "Uncheck individual resources to simulate removal."
)

# Reset all resources across all geographic regions

if st.sidebar.button(
    "Reset All Resources",
    use_container_width=True
):

    st.session_state.removed_libraries = set()
    st.session_state.removed_colleges = set()
    st.session_state.resource_version += 1

    st.rerun()

# ==========================================
# RESOURCE MANAGEMENT FUNCTION
# ==========================================

def manage_resources(
    dataframe,
    resource_type,
    name_column,
    county_column,
    state_key
):

    removed = st.session_state[state_key]

    active_count = (
        ~dataframe["RESOURCE_ID"].isin(removed)
    ).sum()

    with st.sidebar.expander(
        f"{resource_type} ({active_count}/{len(dataframe)})",
        expanded=False
    ):

        col1, col2 = st.columns(2)

        resource_ids = set(
            dataframe["RESOURCE_ID"]
        )

        # Restore resources in selected region

        if col1.button(
            "Select All",
            key=f"select_all_{state_key}"
        ):

            removed.difference_update(resource_ids)

            st.session_state.resource_version += 1
            st.rerun()

        # Remove resources in selected region

        if col2.button(
            "Remove All",
            key=f"remove_all_{state_key}"
        ):

            removed.update(resource_ids)

            st.session_state.resource_version += 1
            st.rerun()

        resource_search = st.text_input(
            f"Find {resource_type.lower()}",
            key=f"manage_search_{state_key}"
        )

        displayed = dataframe.copy()

        if resource_search:

            displayed = displayed[
                displayed[name_column]
                .astype(str)
                .str.contains(
                    resource_search,
                    case=False,
                    na=False,
                    regex=False
                )
            ]

        # Avoid thousands of individual widgets

        if len(displayed) > 500:

            st.info(
                "Select additional geographic filters "
                "or search for an institution to display "
                "individual controls."
            )

            return

        displayed = displayed.sort_values(
            [county_column, name_column]
        )

        with st.container(height=350):

            for _, row in displayed.iterrows():

                resource_id = row["RESOURCE_ID"]

                label = (
                    f"{row[name_column]} — "
                    f"{row[county_column]}, "
                    f"{row['CITY']}"
                )

                checked = st.checkbox(
                    label,
                    value=resource_id not in removed,
                    key=(
                        f"{resource_id}_"
                        f"{st.session_state.resource_version}"
                    )
                )

                if checked:

                    removed.discard(resource_id)

                else:

                    removed.add(resource_id)

# ==========================================
# INDIVIDUAL LIBRARY CONTROLS
# ==========================================

if selected_state != "All United States":

    manage_resources(
        baseline_libraries,
        "Public Libraries",
        "LIBNAME",
        "CNTY",
        "removed_libraries"
    )

    manage_resources(
        baseline_colleges,
        "Colleges and Universities",
        "INSTNM",
        "COUNTYNM",
        "removed_colleges"
    )

else:

    st.sidebar.info(
        "Select a state to manage individual institutions."
    )

# ==========================================
# ACTIVE RESOURCE DATASETS
# ==========================================

active_libraries = baseline_libraries[
    ~baseline_libraries["RESOURCE_ID"].isin(
        st.session_state.removed_libraries
    )
].copy()

active_colleges = baseline_colleges[
    ~baseline_colleges["RESOURCE_ID"].isin(
        st.session_state.removed_colleges
    )
].copy()

# Calculate removed resources

removed_library_count = (
    len(baseline_libraries) - len(active_libraries)
)

removed_college_count = (
    len(baseline_colleges) - len(active_colleges)
)

# ==========================================
# SIDEBAR: INSTITUTION SEARCH
# ==========================================

st.sidebar.divider()
st.sidebar.header("Map Search")

search = st.sidebar.text_input(
    "Search institution name"
)

map_libraries = active_libraries.copy()
map_colleges = active_colleges.copy()

if search:

    map_libraries = map_libraries[
        map_libraries["LIBNAME"]
        .astype(str)
        .str.contains(
            search,
            case=False,
            na=False,
            regex=False
        )
    ].copy()

    map_colleges = map_colleges[
        map_colleges["INSTNM"]
        .astype(str)
        .str.contains(
            search,
            case=False,
            na=False,
            regex=False
        )
    ].copy()

# ==========================================
# FILTER COUNTY GEOMETRIES
# ==========================================

selected_fips = set(
    filtered_counties["FIPS"]
)

filtered_boundaries = {
    "type": "FeatureCollection",
    "features": [
        {
            **feature,
            "properties": feature["properties"].copy()
        }
        for feature in boundaries["features"]
        if str(
            feature["properties"]["GEOID"]
        ).zfill(5) in selected_fips
    ]
}

# ==========================================
# SUMMARY METRICS
# ==========================================

st.subheader(selected_state)

if selected_counties:

    st.caption(
        "Selected counties: "
        + ", ".join(selected_counties)
    )

metric1, metric2, metric3, metric4 = st.columns(4)

metric1.metric(
    "Active Public Libraries",
    f"{len(active_libraries):,}",
    delta=(
        -removed_library_count
        if removed_library_count else None
    )
)

metric2.metric(
    "Active Postsecondary Institutions",
    f"{len(active_colleges):,}",
    delta=(
        -removed_college_count
        if removed_college_count else None
    )
)

metric3.metric(
    "Counties with Literacy Data",
    f"{filtered_literacy['LOW_LITERACY_PCT'].notna().sum():,}"
)

average_low_literacy = filtered_literacy[
    "LOW_LITERACY_PCT"
].mean()

metric4.metric(
    "Mean County Low Literacy",
    (
        f"{average_low_literacy:.1f}%"
        if pd.notna(average_low_literacy)
        else "N/A"
    )
)

st.caption(
    "Mean county low literacy is an unweighted average "
    "of available county estimates."
)

# ==========================================
# BASELINE VS MODIFIED COMPARISON
# ==========================================

with st.expander(
    "Baseline vs Modified Resource Availability",
    expanded=False
):

    comparison = pd.DataFrame({
        "Resource": [
            "Public Libraries",
            "Postsecondary Institutions"
        ],
        "Baseline": [
            len(baseline_libraries),
            len(baseline_colleges)
        ],
        "Active": [
            len(active_libraries),
            len(active_colleges)
        ],
        "Removed": [
            removed_library_count,
            removed_college_count
        ]
    })

    st.dataframe(
        comparison,
        hide_index=True,
        use_container_width=True
    )

    st.bar_chart(
        comparison.set_index("Resource")[
            ["Baseline", "Active"]
        ]
    )

    st.caption(
        "Resource removal changes availability counts. "
        "It does not yet predict changes in literacy "
        "or AI readiness."
    )

# ==========================================
# CREATE MAP
# ==========================================

m = folium.Map(
    location=[39.8283, -98.5795],
    zoom_start=4,
    tiles="OpenStreetMap",
    prefer_canvas=True,
    control_scale=True
)

# ==========================================
# ZOOM TO SELECTED REGION
# ==========================================

if selected_state != "All United States":

    if filtered_boundaries["features"]:

        bounds = folium.GeoJson(
            filtered_boundaries
        ).get_bounds()

        m.fit_bounds(bounds)

# ==========================================
# ADULT LITERACY LOOKUPS
# ==========================================

literacy_lookup = filtered_literacy.set_index(
    "FIPS"
)["LOW_LITERACY_PCT"].to_dict()

average_lookup = filtered_literacy.set_index(
    "FIPS"
)["Lit_A"].to_dict()

level2_lookup = filtered_literacy.set_index(
    "FIPS"
)["LEVEL_2_PCT"].to_dict()

level3_lookup = filtered_literacy.set_index(
    "FIPS"
)["LEVEL_3_PLUS_PCT"].to_dict()

def clean_value(value):

    return float(value) if pd.notna(value) else None

# ==========================================
# ATTACH LITERACY DATA TO GEOMETRIES
# ==========================================

for feature in filtered_boundaries["features"]:

    properties = feature["properties"]

    fips = str(properties["GEOID"]).zfill(5)

    properties["LOW_LITERACY_PCT"] = clean_value(
        literacy_lookup.get(fips)
    )

    properties["AVERAGE_LITERACY"] = clean_value(
        average_lookup.get(fips)
    )

    properties["LEVEL_2_PCT"] = clean_value(
        level2_lookup.get(fips)
    )

    properties["LEVEL_3_PLUS_PCT"] = clean_value(
        level3_lookup.get(fips)
    )

# ==========================================
# ADULT LITERACY COLOR SCALE
# ==========================================

color_scale = LinearColormap(
    colors=["green", "yellow", "red"],
    vmin=0,
    vmax=30,
    caption="Adults at or Below Literacy Level 1 (%)"
)

def literacy_style(feature):

    value = feature["properties"]["LOW_LITERACY_PCT"]

    return {
        "fillColor": (
            color_scale(value)
            if value is not None
            else "gray"
        ),
        "color": "#555555",
        "weight": 0.5,
        "fillOpacity": heatmap_opacity
    }

# ==========================================
# ADULT LITERACY HEATMAP
# ==========================================

if show_literacy and filtered_boundaries["features"]:

    folium.GeoJson(
        filtered_boundaries,
        name="Adult Literacy Heatmap",

        style_function=literacy_style,

        highlight_function=lambda feature: {
            "weight": 2,
            "color": "black"
        },

        tooltip=folium.GeoJsonTooltip(
            fields=[
                "NAME",
                "GEOID",
                "LOW_LITERACY_PCT",
                "LEVEL_2_PCT",
                "LEVEL_3_PLUS_PCT",
                "AVERAGE_LITERACY"
            ],

            aliases=[
                "County:",
                "County FIPS:",
                "Level 1 or Below (%):",
                "Level 2 (%):",
                "Level 3 or Above (%):",
                "Average Literacy Score:"
            ],

            sticky=True
        )

    ).add_to(m)

    color_scale.add_to(m)

# ==========================================
# COUNTY BOUNDARIES
# ==========================================

if show_boundaries and filtered_boundaries["features"]:

    folium.GeoJson(
        filtered_boundaries,
        name="County Boundaries",

        style_function=lambda feature: {
            "fillOpacity": 0,
            "color": "black",
            "weight": 1
        }

    ).add_to(m)

# ==========================================
# PUBLIC LIBRARY MARKERS
# ==========================================

if show_libraries:

    library_cluster = MarkerCluster(
        name="Public Libraries",
        options={
            "chunkedLoading": True,
            "removeOutsideVisibleBounds": True,
            "maxClusterRadius": 60
        }
    ).add_to(m)

    for row in map_libraries.itertuples(index=False):

        popup = folium.Popup(
            f"""
            <b>{html.escape(str(row.LIBNAME))}</b><br>
            Type: Public Library<br>
            State: {html.escape(str(row.STABR))}<br>
            County: {html.escape(str(row.CNTY))}<br>
            City: {html.escape(str(row.CITY))}<br>
            Address: {html.escape(str(row.ADDRESS))}
            """,
            max_width=300
        )

        folium.Marker(
            location=[
                row.LATITUDE,
                row.LONGITUD
            ],

            popup=popup,
            tooltip=html.escape(str(row.LIBNAME)),

            icon=folium.Icon(
                color="blue",
                icon="book"
            )

        ).add_to(library_cluster)

# ==========================================
# COLLEGE AND UNIVERSITY MARKERS
# ==========================================

if show_colleges:

    college_cluster = MarkerCluster(
        name="Colleges and Universities",
        options={
            "chunkedLoading": True,
            "removeOutsideVisibleBounds": True,
            "maxClusterRadius": 60
        }
    ).add_to(m)

    for row in map_colleges.itertuples(index=False):

        popup = folium.Popup(
            f"""
            <b>{html.escape(str(row.INSTNM))}</b><br>
            Type: Postsecondary Institution<br>
            State: {html.escape(str(row.STABBR))}<br>
            County: {html.escape(str(row.COUNTYNM))}<br>
            City: {html.escape(str(row.CITY))}<br>
            Address: {html.escape(str(row.ADDR))}
            """,
            max_width=300
        )

        folium.Marker(
            location=[
                row.LATITUDE,
                row.LONGITUD
            ],

            popup=popup,
            tooltip=html.escape(str(row.INSTNM)),

            icon=folium.Icon(
                color="purple",
                icon="graduation-cap",
                prefix="fa"
            )

        ).add_to(college_cluster)

# ==========================================
# MAP LAYER CONTROLS
# ==========================================

folium.LayerControl(
    collapsed=False
).add_to(m)

# ==========================================
# DISPLAY MAP
# ==========================================

st_folium(
    m,
    height=650,
    use_container_width=True,
    returned_objects=[]
)

# ==========================================
# MAP LEGEND
# ==========================================

legend1, legend2, legend3 = st.columns(3)

legend1.markdown("🔵 **Public Libraries**")

legend2.markdown("🟣 **Colleges and Universities**")

legend3.markdown("🟢 → 🟡 → 🔴 **Low Literacy Rate**")

# ==========================================
# DATA TABLES
# ==========================================

st.divider()
st.subheader("Regional Data Explorer")

library_tab, college_tab, literacy_tab, removed_tab = st.tabs([
    "Public Libraries",
    "Colleges and Universities",
    "Adult Literacy",
    "Removed Resources"
])

# ==========================================
# LIBRARY DATA TABLE
# ==========================================

with library_tab:

    st.dataframe(
        active_libraries[
            [
                "LIBNAME",
                "STABR",
                "CNTY",
                "CITY",
                "ADDRESS",
                "LATITUDE",
                "LONGITUD"
            ]
        ],
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        label="Download Active Library Data",
        data=active_libraries.to_csv(index=False),
        file_name="active_libraries.csv",
        mime="text/csv"
    )

# ==========================================
# COLLEGE DATA TABLE
# ==========================================

with college_tab:

    st.dataframe(
        active_colleges[
            [
                "INSTNM",
                "STABBR",
                "COUNTYNM",
                "CITY",
                "ADDR",
                "LATITUDE",
                "LONGITUD"
            ]
        ],
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        label="Download Active College Data",
        data=active_colleges.to_csv(index=False),
        file_name="active_colleges.csv",
        mime="text/csv"
    )

# ==========================================
# LITERACY DATA TABLE
# ==========================================

with literacy_tab:

    literacy_display = filtered_literacy.merge(
        county_reference[
            ["FIPS", "COUNTY"]
        ],
        on="FIPS",
        how="left"
    )

    literacy_display = literacy_display[
        [
            "FIPS",
            "COUNTY",
            "LOW_LITERACY_PCT",
            "LEVEL_2_PCT",
            "LEVEL_3_PLUS_PCT",
            "Lit_A"
        ]
    ].rename(columns={
        "FIPS": "County FIPS",
        "COUNTY": "County",
        "LOW_LITERACY_PCT": "Level 1 or Below (%)",
        "LEVEL_2_PCT": "Level 2 (%)",
        "LEVEL_3_PLUS_PCT": "Level 3 or Above (%)",
        "Lit_A": "Average Literacy Score"
    })

    st.dataframe(
        literacy_display,
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        label="Download Literacy Data",
        data=filtered_literacy.to_csv(index=False),
        file_name="filtered_adult_literacy.csv",
        mime="text/csv"
    )

# ==========================================
# REMOVED RESOURCES TABLE
# ==========================================

with removed_tab:

    removed_libraries_df = baseline_libraries[
        baseline_libraries["RESOURCE_ID"].isin(
            st.session_state.removed_libraries
        )
    ]

    removed_colleges_df = baseline_colleges[
        baseline_colleges["RESOURCE_ID"].isin(
            st.session_state.removed_colleges
        )
    ]

    st.subheader("Removed Public Libraries")

    if removed_libraries_df.empty:

        st.info("No libraries removed in this region.")

    else:

        st.dataframe(
            removed_libraries_df[
                ["LIBNAME", "STABR", "CNTY", "CITY"]
            ],
            hide_index=True,
            use_container_width=True
        )

    st.subheader("Removed Colleges and Universities")

    if removed_colleges_df.empty:

        st.info("No colleges removed in this region.")

    else:

        st.dataframe(
            removed_colleges_df[
                ["INSTNM", "STABBR", "COUNTYNM", "CITY"]
            ],
            hide_index=True,
            use_container_width=True
        )

# ==========================================
# DATA SOURCES AND METHODOLOGY
# ==========================================

st.divider()

with st.expander("Data Sources and Methodology"):

    st.markdown("""
    ### Public Libraries

    Institute of Museum and Library Services (IMLS).
    Public Libraries Survey, FY2024.

    ### Colleges and Universities

    National Center for Education Statistics (NCES).
    Integrated Postsecondary Education Data System
    (IPEDS), Institutional Directory, 2024.

    ### Adult Literacy

    Programme for the International Assessment of
    Adult Competencies (PIAAC).

    County-level indirect estimates based on
    2012, 2014, and 2017 data.

    ### County Boundaries

    United States Census Bureau.
    2020 Cartographic Boundary Files.

    ### Resource Simulation

    Baseline resources represent original institutions
    within the selected geographic region.

    Active resources represent institutions remaining
    after user-defined removals.

    Removed resources are stored in the current session
    and do not modify the original datasets.

    Resource removal does not currently change the
    observed literacy estimates.

    ### AI Readiness

    Educational resource availability and adult literacy
    are potential indicators of AI readiness, rather
    than direct measurements of AI proficiency.
    """)

st.caption(
    "AI Readiness Dashboard | University of Michigan "
    "Master of Applied Data Science — Capstone Project"
)
