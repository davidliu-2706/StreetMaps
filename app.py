import streamlit as st
from streamlit_geolocation import streamlit_geolocation
import requests
import pandas as pd
import pydeck as pdk

st.title("Hello world!")
st.header("Google Maps API Demo")

# Load API key from secrets.toml
API_KEY = st.secrets["GOOGLE_MAPS_API_KEY"]

address = st.text_input("Enter an address")

geo = streamlit_geolocation()

if geo and geo.get("latitude") is not None:
    st.write("Your latitude:", geo["latitude"])
    st.write("Your longitude:", geo["longitude"])

# Search range
RADIUS = 10000


def fetch_sidewalks(lat, lng, radius=RADIUS):
    """Query Overpass for footways near a point. Returns a list of paths."""
    # broadened: any footway, plus paths, plus pedestrian ways
    query = f"""
    [out:json][timeout:25];
    (
      way(around:{radius},{lat},{lng})["highway"="footway"];
      way(around:{radius},{lat},{lng})["highway"="path"];
      way(around:{radius},{lat},{lng})["highway"="pedestrian"];
    );
    out geom;
    """
    try:
        resp = requests.post(
            "https://overpass-api.de/api/interpreter",
            data={"data": query},
            headers={"User-Agent": "sidewalk-demo/1.0"},
            timeout=30,
        )
        resp.raise_for_status()
        elements = resp.json().get("elements", [])
    except requests.RequestException as e:
        st.warning(f"Could not fetch sidewalk data: {e}")
        return []

    # --- diagnostic: show what actually came back ---
    st.write(f"Overpass returned {len(elements)} way(s) within {radius}m")

    paths = []
    for way in elements:
        if "geometry" in way:
            paths.append(
                {"path": [[node["lon"], node["lat"]] for node in way["geometry"]]}
            )
    return paths

def fetch_roads(lat, lng, radius=RADIUS):
    """Query Overpass for driveable roads near a point. Returns a list of paths."""
    query = f"""
    [out:json][timeout:25];
    (
      way(around:{radius},{lat},{lng})["highway"~"^(motorway|trunk|primary|secondary|tertiary|residential|unclassified|living_street|service)$"];
    );
    out geom;
    """
    try:
        resp = requests.post(
            "https://overpass-api.de/api/interpreter",
            data={"data": query},
            headers={"User-Agent": "sidewalk-demo/1.0"},
            timeout=30,
        )
        resp.raise_for_status()
        elements = resp.json().get("elements", [])
    except requests.RequestException as e:
        st.warning(f"Could not fetch road data: {e}")
        return []

    paths = []
    for way in elements:
        if "geometry" in way:
            paths.append(
                {"path": [[node["lon"], node["lat"]] for node in way["geometry"]]}
            )
    return paths


if address:
    # Google Geocoding API endpoint
    url = "https://maps.googleapis.com/maps/api/geocode/json"
    params = {"address": address, "key": API_KEY}

    response = requests.get(url, params=params)
    data = response.json()

    if data["status"] == "OK":
        result = data["results"][0]
        location = result["geometry"]["location"]
        lat = location["lat"]
        lng = location["lng"]

        st.success("Location found!")
        st.write("Latitude:", lat)
        st.write("Longitude:", lng)

        # fetch sidewalks around the geocoded point
        sidewalk_paths = fetch_sidewalks(lat, lng)

        layers = []

        # red sidewalk lines
        if sidewalk_paths:
            layers.append(
                pdk.Layer(
                    "PathLayer",
                    sidewalk_paths,
                    get_path="path",
                    get_width=3,
                    width_min_pixels=2,
                    get_color=[255, 0, 0],
                )
            )
            st.caption(f"Found {len(sidewalk_paths)} sidewalk segments nearby.")
        else:
            st.info("No mapped sidewalks found near this address in OpenStreetMap.")

        # a marker for the address itself
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                pd.DataFrame({"lat": [lat], "lon": [lng]}),
                get_position="[lon, lat]",
                get_fill_color=[0, 100, 255],
                get_radius=8,
                radius_min_pixels=4,
            )
        )

        st.pydeck_chart(
            pdk.Deck(
                layers=layers,
                initial_view_state=pdk.ViewState(
                    latitude=lat, longitude=lng, zoom=16, pitch=0
                ),
                map_provider="carto",
                map_style="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
            )
        )

    else:
        st.error(f"Error: {data['status']}")