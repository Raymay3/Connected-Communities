AI Readiness Dashboard
University of Michigan - Master of Applied Data Science
Capstone: Beyond the Digital Divide, December 2026
Developer: Sergio Lopez

Live dashboard: https://team-8-capstone-ddi-map-dashboard.streamlit.app/

1. Overview and use

The dashboard extends the 2024 Digital Divide Index (DDI) with access to libraries and research universities. Select a state and counties, choose a map layer, and select facilities to remove. Apply Removals updates the map, graphs and tables. Reset All Resources restores the baseline. Changing states clears removals. Hiding markers does not remove facilities.

2. Model and simulation

Infrastructure, socioeconomic conditions, library access and research university access each receive 25% weight. Indicators are normalized to national percentiles, with directions adjusted so higher readiness is better. Library distance and availability are combined before calculating the composite.

The simulation recalculates straight-line distances from representative county points and library availability per 10,000 households. Facilities outside the state remain eligible for distance calculations. Changes in state accessibility ranks adjust the national baseline components. Infrastructure, socioeconomic scores and published DDI remain fixed. Modified readiness is ranked against the original national reference.

The simulation approximates the team's population-weighted methodology. University classification may use postsecondary institutions as a fallback. Scores are relative ranks, not probabilities of adoption. Scenarios are not causal forecasts and do not account for travel time or service quality. Multiple-county summaries use unweighted averages. Adult literacy and numeracy are excluded.

3. Data and setup

Sources: Purdue DDI (2024), ACS (2020-2024), FCC (2025), IMLS (FY2024), IPEDS (2024-2025), Carnegie (2025) and Census boundaries. The county dataset contains 3,143 records and 73 columns.

Folder structure:

    Dashboard/
        app.py
        README.txt
        requirements.txt
        data/
            model_county_features_scaled.csv
            college_details.csv
            pls_fy24_outlet_pud24i.csv
            us_county_boundaries.geojson

Copy us_county_boundaries.geojson from the original dashboard data folder if it is missing. All four data files are required.

Run in Anaconda Prompt from the dashboard folder:

    conda activate ai_readiness
    python -m pip install -r requirements.txt
    python -m streamlit run app.py

Create the environment with Python 3.11 if needed. For Streamlit Cloud, upload the required files and select Dashboard/app.py as the main file. Commit and push updates, then reboot if needed.

4. Python code walkthrough

The numbers below match app.py. Sections 18, 19, 21 and 22 are absent.

Opening section: Imports packages and configures the Streamlit page.

1. Dataset reference years: Records source years without automatically filtering data.
2. Load datasets: Reads four files using relative paths and preserves geographic identifiers.
3. Data cleaning functions: Standardizes FIPS codes and county names.
4. County data: Prepares county records, state selection and lookups.
5. Library data: Matches library locations to counties.
6. College data: Standardizes college county identifiers.
7. Resource locations: Validates coordinates and assigns facility IDs.
8. Research universities: Uses Carnegie codes when available, otherwise a postsecondary proxy.
9. County boundaries: Matches GeoJSON polygons to county codes.
10. Dataset summary: Displays source years, counts and classification method.
11. Readiness features: Checks and converts required model inputs.
12. Percentile functions: Calculates ranks and compares values against a fixed reference.
13. Baseline readiness: Combines four equally weighted national components.
14. County reference points: Creates representative points inside county polygons.
15. Resource distances: Uses haversine BallTree searches to calculate nearest-facility distances.
16. Resource availability: Calculates library density and baseline accessibility.
17. County and resource selection: Handles search, selections and applied removals.
20. Map controls: Changes map layers, opacity and marker visibility.
23. Modified readiness: Recalculates accessibility after removals and adjusts baseline scores using state percentile changes.
24. Color scales: Defines readiness, DDI and change colors.
25. Interactive map: Builds Folium polygons, tooltips and resource markers.
26. Scenario results: Filters results and calculates summary averages.
27. Interactive map display: Renders the map using st_folium.
28. Scenario summary: Compares scores, resource counts and distances.
29. Graphs and documentation: Provides scenario graphs, component comparisons, CSV exports and the embedded README.

5. Project team

Sergio Lopez: Dashboard and visualization
Anita Nti: Leadership and spatial analysis
Gabriella Gass: Index and statistical modeling
Garret Obenchain: Data acquisition and preprocessing

Team repository: https://github.com/Raymay3/Connected-Communities
Dashboard repository: https://github.com/sevro813/-capstone
