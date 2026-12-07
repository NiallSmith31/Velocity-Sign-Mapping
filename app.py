import io
import re
import zipfile
import html
import base64
import json
import hashlib
from pathlib import Path
from datetime import datetime
from urllib.parse import quote_plus

import pandas as pd
import requests
import streamlit as st
import folium
from folium.plugins import Fullscreen, MarkerCluster
from streamlit_folium import st_folium
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

st.set_page_config(
    page_title="Velocity | Sign Mapping Studio",
    page_icon="📍",
    layout="wide",
    initial_sidebar_state="expanded",
)


# Shared trial workspace backed by Supabase. Credentials are stored only in
# Streamlit Cloud Secrets, never in this source file or GitHub.
def get_trial_secret(name, default=None):
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default

def require_trial_access():
    expected = get_trial_secret("APP_ACCESS_PASSWORD")
    if not expected:
        st.error("Trial access is not configured. Add APP_ACCESS_PASSWORD in Streamlit Cloud → Settings → Secrets.")
        st.stop()
    if not st.session_state.get("trial_access_granted", False):
        st.markdown("## Velocity Sign Mapping Studio")
        st.caption("Private trial workspace")
        entered = st.text_input("Trial access password", type="password")
        if st.button("Sign in", type="primary"):
            if entered and entered == expected:
                st.session_state["trial_access_granted"] = True
                st.rerun()
            else:
                st.error("Incorrect password.")
        st.stop()

def supabase_request(method, path, payload=None):
    base = str(get_trial_secret("SUPABASE_URL", "")).rstrip("/")
    key = get_trial_secret("SUPABASE_SERVICE_ROLE_KEY", "")
    if not base or not key:
        raise RuntimeError("Supabase URL or service-role key is missing from Streamlit Cloud Secrets.")
    headers = {"apikey": key, "Content-Type": "application/json", "Accept": "application/json"}
    # Supabase sb_secret_* keys are opaque API keys, not JWTs. Send them
    # only in apikey; putting one in Authorization: Bearer causes JWT rejection.
    if not str(key).startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    if method.upper() == "POST":
        headers["Prefer"] = "resolution=merge-duplicates,return=minimal"
    response = requests.request(method, f"{base}/rest/v1/{path}", headers=headers, json=payload, timeout=30)
    response.raise_for_status()
    return response.json() if response.text.strip() else None

def load_shared_workspace():
    rows = supabase_request("GET", "velocity_shared_workspace?id=eq.1&select=payload")
    return (rows[0].get("payload") or {}) if rows else {}

def save_shared_workspace(payload):
    supabase_request("POST", "velocity_shared_workspace?on_conflict=id", {"id": 1, "payload": payload})

require_trial_access()
try:
    if "velocity_shared_loaded" not in st.session_state:
        shared_workspace = load_shared_workspace()
        if shared_workspace.get("locations"):
            st.session_state["velocity_result"] = pd.DataFrame(shared_workspace["locations"])
        st.session_state["velocity_collection_status"] = shared_workspace.get("collection_status", {})
        st.session_state["velocity_last_run"] = shared_workspace.get("last_run", "")
        st.session_state["velocity_shared_loaded"] = True
except Exception as exc:
    st.error(f"Could not connect to the shared trial workspace: {exc}")
    st.stop()

# -----------------------------------------------------------------------------
# Brand and visual system
# -----------------------------------------------------------------------------
NAVY = "#102331"
NAVY_2 = "#183B4C"
GREEN = "#398A55"
GREEN_DARK = "#246B43"
MINT = "#E8F3EC"
INK = "#1B2C38"
MUTED = "#71818D"
BORDER = "#DFE6E9"
BG = "#F4F7F8"
APP_DIR = Path(__file__).resolve().parent
COLLECTION_STATUS_PATH = APP_DIR / "collection_status.json"

def make_collection_key(area, road, what3words):
    raw = "|".join(str(v or "").strip().casefold() for v in (area, road, what3words))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def load_collection_status():
    status = st.session_state.get("velocity_collection_status", {})
    return status if isinstance(status, dict) else {}

def save_collection_status(status):
    clean = status if isinstance(status, dict) else {}
    st.session_state["velocity_collection_status"] = clean
    current = st.session_state.get("velocity_result")
    locations = current.astype(object).where(pd.notna(current), None).to_dict(orient="records") if isinstance(current, pd.DataFrame) else []
    save_shared_workspace({"locations": locations, "collection_status": clean, "last_run": st.session_state.get("velocity_last_run", "")})

LOGO_PATH = APP_DIR / "assets" / "velocity_logo.webp"
LOGO_DATA = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii") if LOGO_PATH.exists() else ""

st.markdown(f"""
<style>
:root {{ color-scheme: light; }}
.stApp {{ background:{BG}; color:{INK}; }}
[data-testid="stHeader"] {{ background:rgba(244,247,248,.94); }}
.block-container {{ max-width:1600px; padding:1.25rem 2.1rem 3rem; }}
[data-testid="stSidebar"] {{ background:{NAVY}; border-right:1px solid #263D4B; }}
[data-testid="stSidebar"] * {{ color:#EAF0F2 !important; }}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {{ color:#B4C3CA !important; }}
[data-testid="stSidebar"] hr {{ border-color:#344B58; }}
[data-testid="stSidebar"] [data-testid="stRadio"] label {{ padding:7px 9px; border-radius:8px; }}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{ background:#1C3544; }}
[data-testid="stSidebar"] [data-testid="stRadio"] [aria-checked="true"] {{ background:#244A3A; }}
.sidebar-logo {{ background:#fff; border-radius:11px; padding:10px 12px; margin:7px 0 18px; }}
.sidebar-logo img {{ display:block; width:100%; max-width:178px; height:auto; margin:auto; }}
.sidebar-kicker {{ color:#8EAAA0; font-size:9px; font-weight:850; letter-spacing:.18em; margin:4px 0 6px; }}
.sidebar-title {{ color:#fff; font-size:19px; font-weight:850; line-height:1.2; }}
.sidebar-sub {{ color:#AFC0C7; font-size:11px; line-height:1.5; margin:5px 0 18px; }}
.topline {{ display:flex; align-items:center; justify-content:space-between; gap:12px; margin:0 0 14px; }}
.breadcrumb {{ color:#7A8991; font-size:10px; font-weight:800; letter-spacing:.15em; text-transform:uppercase; }}
.local-pill {{ color:#286B43; background:#E7F2EA; border:1px solid #CFE3D5; border-radius:99px; padding:6px 10px; font-size:9px; font-weight:850; letter-spacing:.08em; white-space:nowrap; }}
.hero {{ background:linear-gradient(112deg,#102331 0%,#173D4B 63%,#285B48 100%); border-radius:16px; padding:23px 27px; margin:0 0 23px; box-shadow:0 9px 25px rgba(17,42,54,.10); }}
.hero-inner {{ display:flex; align-items:center; gap:22px; }}
.hero-logo {{ flex:0 0 190px; background:#fff; border-radius:10px; padding:12px; display:flex; align-items:center; justify-content:center; min-height:77px; }}
.hero-logo img {{ width:100%; max-width:166px; height:auto; display:block; }}
.hero-copy {{ min-width:0; }}
.hero-eyebrow {{ color:#A8D4B5; font-size:9px; font-weight:850; letter-spacing:.2em; margin:0 0 8px; }}
.hero h1 {{ color:#fff !important; font-size:29px !important; font-weight:850; letter-spacing:-.035em; line-height:1.12; margin:0 0 7px; }}
.hero p {{ color:#D6E2E4 !important; font-size:12px; margin:0; line-height:1.5; }}
.page-heading {{ display:flex; align-items:flex-end; justify-content:space-between; gap:12px; margin:4px 0 18px; }}
.page-heading h2 {{ color:#1A3341; font-size:24px !important; font-weight:850; letter-spacing:-.035em; margin:0 !important; }}
.page-heading p {{ color:#71818D; font-size:12px; margin:5px 0 0; }}
.eyebrow {{ color:{GREEN_DARK}; font-size:9px; font-weight:850; letter-spacing:.16em; text-transform:uppercase; margin-bottom:5px; }}
.section-title {{ color:#1C3543; font-size:15px; font-weight:850; margin:19px 0 10px; }}
.stat-card {{ background:#fff; border:1px solid {BORDER}; border-radius:12px; padding:14px 16px; min-height:102px; box-shadow:0 2px 8px rgba(22,47,59,.025); }}
.stat-label {{ color:#71818D; font-size:10px; font-weight:750; margin-bottom:9px; }}
.stat-value {{ color:#173747; font-size:27px; line-height:1; font-weight:850; letter-spacing:-.04em; }}
.stat-note {{ color:#89969D; font-size:10px; margin-top:8px; }}
.panel {{ background:#fff; border:1px solid {BORDER}; border-radius:12px; padding:17px 18px; }}
.panel-title {{ color:#1C3543; font-size:13px; font-weight:850; margin-bottom:5px; }}
.panel-copy {{ color:#72828B; font-size:11px; line-height:1.5; }}
.stButton > button,.stDownloadButton > button {{ min-height:40px; border-radius:8px; font-weight:750; border:1px solid #D7E0E3; }}
.stButton > button[kind="primary"] {{ background:{GREEN}; border-color:{GREEN}; color:#fff; box-shadow:0 3px 10px rgba(57,138,85,.14); }}
.stButton > button[kind="primary"]:hover {{ background:{GREEN_DARK}; border-color:{GREEN_DARK}; color:#fff; }}
.stButton > button:hover,.stDownloadButton > button:hover {{ border-color:{GREEN}; color:{GREEN_DARK}; }}
[data-testid="stMetric"] {{ background:#fff; padding:14px 16px; border:1px solid {BORDER}; border-radius:11px; }}
[data-testid="stMetricLabel"] {{ color:#72818A !important; font-size:11px; font-weight:700; }}
[data-testid="stMetricValue"] {{ color:#173747 !important; font-weight:850; }}
[data-testid="stFileUploader"] section {{ background:#fff; border:1px dashed #AEBFC4; border-radius:11px; padding:10px; }}
[data-testid="stExpander"] {{ background:#fff; border:1px solid {BORDER}; border-radius:10px; overflow:hidden; }}
[data-testid="stDataFrame"] {{ border:1px solid {BORDER}; border-radius:10px; overflow:hidden; }}
div[data-baseweb="select"] > div,div[data-baseweb="input"] > div {{ border-radius:8px; border-color:#D7E0E3; background:#fff; }}
[data-testid="stAlert"] {{ border-radius:9px; }}
.footer {{ border-top:1px solid {BORDER}; padding-top:13px; margin-top:28px; color:#829098; font-size:10px; line-height:1.5; }}
@media(max-width:850px) {{ .block-container {{ padding:1rem 1rem 2rem; }} .hero-inner {{ align-items:flex-start; flex-direction:column; }} .hero-logo {{ flex-basis:auto; width:190px; }} .hero h1 {{ font-size:24px !important; }} .page-heading {{ align-items:flex-start; flex-direction:column; }} }}
</style>
""", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# Data helpers
# -----------------------------------------------------------------------------
def load_file(upload):
    if upload.name.lower().endswith(".csv"):
        return pd.read_csv(upload)
    return pd.read_excel(upload)

def norm_col(value):
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())

def find_col(columns, candidates):
    pairs = [(norm_col(c), c) for c in columns]
    for candidate in candidates:
        key = norm_col(candidate)
        for normal, original in pairs:
            if normal == key or key in normal:
                return original
    return None

def normalise_w3w(value):
    if pd.isna(value):
        return None
    raw = str(value).strip().lower().replace("///", "").strip()
    if not raw:
        return None
    token = raw.split()[0].strip(" ,;")
    parts = token.split(".")
    if len(parts) >= 3 and all(re.fullmatch(r"[a-z0-9-]+", p) for p in parts[:3]):
        return ".".join(parts[:3])
    return None

def dms_to_decimal(degrees, minutes, seconds, hemisphere):
    value = float(degrees) + float(minutes or 0) / 60 + float(seconds or 0) / 3600
    return -value if hemisphere.upper() in ("S", "W") else value

def extract_coordinates(value):
    if pd.isna(value):
        return None, None
    s = str(value)
    dec = re.search(r"(?<![\d.])(-?\d{1,2}\.\d{4,})\s*[,;]\s*(-?\d{1,3}\.\d{4,})(?![\d.])", s)
    if dec:
        lat, lon = float(dec.group(1)), float(dec.group(2))
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return lat, lon
    pattern = re.compile(r"(\d{1,3})\s*°\s*(\d{1,2}(?:\.\d+)?)\s*(?:['′]\s*(\d+(?:\.\d+)?)(?:[\"″])?)?\s*([NSEW])", re.I)
    found = pattern.findall(s)
    if len(found) >= 2:
        lat = dms_to_decimal(*found[0])
        lon = dms_to_decimal(*found[1])
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return lat, lon
    return None, None

def w3w_to_coordinates(words, api_key):
    response = requests.get(
        "https://api.what3words.com/v3/convert-to-coordinates",
        params={"words": words, "key": api_key}, timeout=25
    )
    try:
        data = response.json()
    except Exception:
        raise ValueError(f"What3Words returned HTTP {response.status_code}")
    if response.status_code != 200:
        message = data.get("error", {}).get("message", f"HTTP {response.status_code}")
        raise ValueError(message)
    coords = data.get("coordinates", {})
    return float(coords["lat"]), float(coords["lng"])

def derive_area(value):
    if pd.isna(value) or not str(value).strip():
        return "Unassigned"
    raw = re.sub(r"\s+", " ", str(value)).strip()
    low = raw.casefold()
    known = [
        ("dumfries & galloway", "Dumfries & Galloway"), ("east sussex", "East Sussex"),
        ("west sussex", "West Sussex"), ("northamptonshire", "Northamptonshire"),
        ("buckingham", "Buckinghamshire"), ("stafford", "Staffordshire"),
        ("cornwall", "Cornwall"), ("norfolk", "Norfolk"), ("plymouth", "Plymouth"),
        ("thurrock", "Thurrock"), ("bromley", "Bromley"), ("surrey", "Surrey"),
        ("derby", "Derby"), ("fife", "Fife"), ("walsall", "Walsall"),
        ("luton", "Luton"), ("brent", "Brent"), ("durham", "Durham"),
        ("hereford", "Herefordshire"), ("monmouthshire", "Monmouthshire"),
        ("lincolnshire", "Lincolnshire"), ("bolton", "Bolton"),
        ("bradford", "Bradford"), ("banes", "BANES"),
    ]
    for prefix, label in known:
        if low.startswith(prefix):
            return label
    return re.split(r"\s+-\s+", raw, maxsplit=1)[0].strip() or "Unassigned"

def safe_name(name):
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", str(name)).strip("_")
    return cleaned[:65] or "Area"

def build_pdf(df, title):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), rightMargin=22, leftMargin=22, topMargin=22, bottomMargin=22)
    styles = getSampleStyleSheet()
    story = [Paragraph(html.escape(title), styles["Title"]), Spacer(1, 8)]
    story.append(Paragraph(
        f"Sign locations: {len(df):,} | GPS coordinates: {df['Latitude'].notna().sum():,} | Master source: Daily Worksite Sheet",
        styles["Normal"]
    ))
    story.append(Spacer(1, 10))
    columns = ["Area", "Road", "What3Words", "Latitude", "Longitude", "Signs placed", "Collection amount", "Collection records"]
    data = [columns]
    for _, row in df.reindex(columns=columns).fillna("").iterrows():
        data.append([str(row[c])[:55] for c in columns])
    table = Table(data, repeatRows=1, colWidths=[85, 105, 125, 55, 55, 55, 65, 65])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor(NAVY)),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#cbd5df")),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f1f5f9")]),
        ("FONTSIZE", (0,0), (-1,-1), 7), ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING", (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5),
    ]))
    story.append(table)
    doc.build(story)
    return buf.getvalue()

def make_kml(data, title):
    kml = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>' + html.escape(title) + '</name>']
    for _, row in data.dropna(subset=["Latitude", "Longitude"]).iterrows():
        kml.append(
            "<Placemark><name>" + html.escape(str(row["Road"])) + "</name><description>" +
            html.escape(f"Area: {row['Area']} | What3Words: {row['What3Words']} | Signs: {row['Signs placed']}") +
            "</description><Point><coordinates>" + f"{row['Longitude']},{row['Latitude']},0" +
            "</coordinates></Point></Placemark>"
        )
    kml.append("</Document></kml>")
    return "\n".join(kml).encode("utf-8")


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance between two latitude/longitude pairs."""
    from math import radians, sin, cos, asin, sqrt
    lat1, lon1, lat2, lon2 = map(radians, [float(lat1), float(lon1), float(lat2), float(lon2)])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))


def optimise_stop_order(data, start_lat=None, start_lon=None):
    """
    Greedy nearest-neighbour ordering using straight-line distance.
    This is a practical stop sequence, not a live road-network optimisation.
    """
    stops = data.dropna(subset=["Latitude", "Longitude"]).copy()
    if stops.empty:
        return stops

    remaining = list(stops.index)
    ordered = []
    if start_lat is not None and start_lon is not None:
        current = (float(start_lat), float(start_lon))
    else:
        # If no start coordinate is supplied, begin at the northern/western
        # edge of the selected area for a stable, repeatable first stop.
        first_idx = min(remaining, key=lambda i: (float(stops.at[i, "Latitude"]), float(stops.at[i, "Longitude"])))
        ordered.append(first_idx)
        remaining.remove(first_idx)
        current = (float(stops.at[first_idx, "Latitude"]), float(stops.at[first_idx, "Longitude"]))

    while remaining:
        next_idx = min(
            remaining,
            key=lambda i: haversine_km(
                current[0], current[1],
                stops.at[i, "Latitude"], stops.at[i, "Longitude"]
            )
        )
        ordered.append(next_idx)
        remaining.remove(next_idx)
        current = (float(stops.at[next_idx, "Latitude"]), float(stops.at[next_idx, "Longitude"]))

    return stops.loc[ordered].reset_index(drop=True)


def google_directions_url(destination_lat, destination_lon, origin="My Location", waypoints=None):
    """Build a Google Maps directions URL, optionally with ordered waypoints."""
    params = [
        "api=1",
        "origin=" + quote_plus(str(origin or "My Location")),
        "destination=" + quote_plus(f"{float(destination_lat):.6f},{float(destination_lon):.6f}"),
        "travelmode=driving",
    ]
    if waypoints is not None and not waypoints.empty:
        waypoint_text = "|".join(f"{float(r['Latitude']):.6f},{float(r['Longitude']):.6f}" for _, r in waypoints.iterrows())
        params.append("waypoints=" + quote_plus(waypoint_text))
    return "https://www.google.com/maps/dir/?" + "&".join(params)


def make_map(df, title, collected_keys=None):
    mapped = df.dropna(subset=["Latitude", "Longitude"]).copy()
    if collected_keys is None:
        collected_keys = set()
    if mapped.empty:
        return None

    # Esri public street tiles: no user API key is required.
    m = folium.Map(
        location=[mapped["Latitude"].mean(), mapped["Longitude"].mean()],
        zoom_start=6 if len(mapped) > 100 else 11,
        tiles=None,
        control_scale=True,
        prefer_canvas=True
    )
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles &copy; Esri — Sources: Esri, HERE, Garmin, Intermap, increment P Corp., GEBCO, USGS, FAO, NPS, NRCAN, GeoBase, IGN, Kadaster NL, Ordnance Survey, Esri Japan, METI, Esri China (Hong Kong), (c) OpenStreetMap contributors, and the GIS User Community",
        name="Esri World Street Map",
        overlay=False,
        control=True,
        show=True,
        max_zoom=19
    ).add_to(m)

    Fullscreen(position="topright").add_to(m)
    cluster = MarkerCluster(name="Outstanding sign locations", show_coverage_on_hover=False).add_to(m)
    marker_registry = []

    for _, row in mapped.iterrows():
        area = str(row.get("Area", ""))
        road = str(row.get("Road", ""))
        words = str(row.get("What3Words", ""))
        key = make_collection_key(area, road, words)

        # Already-collected locations are not included in newly generated maps.
        if key in collected_keys:
            continue

        marker = folium.Marker(
            [row["Latitude"], row["Longitude"]],
            tooltip=f"{area} — {road}",
            icon=folium.Icon(color="green", icon="map-marker")
        )
        marker_name = marker.get_name()
        cluster_name = cluster.get_name()
        details = {
            "key": key,
            "Area": area,
            "Road": road,
            "What3Words": words,
            "Signs placed": str(row.get("Signs placed", "")),
            "Latitude": float(row["Latitude"]),
            "Longitude": float(row["Longitude"]),
            "Collected": True
        }
        details_json = json.dumps(details, ensure_ascii=False).replace("</", "<\\/")
        key_json = json.dumps(key)
        popup_html = (
            f"<div style='min-width:210px'>"
            f"<b>{html.escape(road)}</b><br>"
            f"Area: {html.escape(area)}<br>"
            f"What3Words: {html.escape(words)}<br>"
            f"Signs placed: {html.escape(str(row.get('Signs placed', '')))}<br>"
            f"<a href='{google_directions_url(row['Latitude'], row['Longitude'])}' target='_blank' "
            f"rel='noopener' style='display:inline-block;margin-top:9px;padding:7px 10px;"
            f"background:#183B4C;color:white;text-decoration:none;border-radius:5px;font-weight:700'>"
            f"↗ Get directions</a><br>"
            f"<button style='margin-top:8px;padding:7px 10px;background:#398A55;color:white;"
            f"border:0;border-radius:5px;cursor:pointer;font-weight:700' "
            f"onclick='window.velocityMarkCollected({key_json},{marker_name},{cluster_name},{details_json})'>"
            f"✓ Mark as collected</button></div>"
        )
        marker.add_child(folium.Popup(popup_html, max_width=320))
        marker.add_to(cluster)
        marker_registry.append((key, marker_name, cluster_name))

    # Collection actions happen inside the downloaded HTML. The user can export
    # a JSON updates file and import it into the main Streamlit application.
    marker_registry_js = "[" + ",".join(
        "{key:" + json.dumps(key) + ",marker:" + marker_name + ",cluster:" + cluster_name + "}"
        for key, marker_name, cluster_name in marker_registry
    ) + "]"
    js = f"""
    <script>
    window.velocityCollectionUpdates = {{}};
    try {{
        window.velocityCollectionUpdates = JSON.parse(localStorage.getItem('velocity_collection_updates') || '{{}}');
    }} catch(e) {{}}
    window.velocityMarkCollected = function(key, marker, cluster, details) {{
        window.velocityCollectionUpdates[key] = details;
        try {{
            var saved = JSON.parse(localStorage.getItem('velocity_collection_updates') || '{{}}');
            saved[key] = details;
            localStorage.setItem('velocity_collection_updates', JSON.stringify(saved));
        }} catch(e) {{}}
        if (cluster && marker) {{ cluster.removeLayer(marker); }}
        var count = Object.keys(window.velocityCollectionUpdates).length;
        var counter = document.getElementById('velocity-collected-count');
        if (counter) counter.textContent = count + ' marked collected this session';
    }};
    window.velocityRestoreCollectedPins = function() {{
        (window.velocityMarkerRegistry || []).forEach(function(item) {{
            if (window.velocityCollectionUpdates[item.key]) {{
                item.cluster.removeLayer(item.marker);
            }}
        }});
        var counter = document.getElementById('velocity-collected-count');
        if (counter) counter.textContent = Object.keys(window.velocityCollectionUpdates).length + ' previously marked collected';
    }};
    window.velocityDownloadCollectionUpdates = function() {{
        var updates = window.velocityCollectionUpdates || {{}};
        try {{
            var saved = JSON.parse(localStorage.getItem('velocity_collection_updates') || '{{}}');
            Object.keys(saved).forEach(function(k) {{ updates[k] = saved[k]; }});
        }} catch(e) {{}}
        var payload = {{
            format: 'velocity-collection-updates',
            version: 1,
            exported_at: new Date().toISOString(),
            collected: Object.keys(updates).map(function(k) {{ return updates[k]; }})
        }};
        var blob = new Blob([JSON.stringify(payload, null, 2)], {{type:'application/json'}});
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = 'Velocity_Collection_Updates.json';
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(function(){{ URL.revokeObjectURL(url); }}, 1000);
    }};
    window.addEventListener('load', function() {{
        window.velocityMarkerRegistry = {marker_registry_js};
        setTimeout(window.velocityRestoreCollectedPins, 700);
    }});
    </script>
    <div style="position:fixed;bottom:22px;left:12px;z-index:9999;background:white;
        padding:10px 12px;border:1px solid #cbd5df;border-radius:8px;
        box-shadow:0 2px 8px rgba(0,0,0,.18);font:13px Arial,sans-serif">
      <div id="velocity-collected-count" style="margin-bottom:7px;color:#173747;font-weight:700">
        0 marked collected this session
      </div>
      <button onclick="window.velocityDownloadCollectionUpdates()"
        style="padding:8px 11px;background:#173747;color:white;border:0;border-radius:5px;
        cursor:pointer;font-weight:700">Download collection updates</button>
    </div>
    """
    m.get_root().html.add_child(folium.Element(js))
    folium.LayerControl(collapsed=True).add_to(m)
    return m

def stat_card(label, value, note=""):
    st.markdown(
        f'<div class="stat-card"><div class="stat-label">{html.escape(label)}</div>'
        f'<div class="stat-value">{html.escape(str(value))}</div>'
        f'<div class="stat-note">{html.escape(note)}</div></div>',
        unsafe_allow_html=True
    )

def page_header(kicker, title, description):
    st.markdown(
        f'<div class="page-heading"><div><div class="eyebrow">{html.escape(kicker)}</div>'
        f'<h2>{html.escape(title)}</h2><p>{html.escape(description)}</p></div></div>',
        unsafe_allow_html=True
    )

def get_result():
    if "velocity_result" not in st.session_state:
        return None
    result = st.session_state["velocity_result"].copy()
    status = load_collection_status()
    if not result.empty:
        result["_collection_key"] = result.apply(
            lambda r: make_collection_key(r.get("Area", ""), r.get("Road", ""), r.get("What3Words", "")),
            axis=1
        )
        result["Collected"] = result["_collection_key"].isin(status.keys())
        result.drop(columns=["_collection_key"], inplace=True)
    return result

# -----------------------------------------------------------------------------
# Navigation shell
# -----------------------------------------------------------------------------
PAGES = [
    "Dashboard", "Process data", "All locations map", "Area maps", "Data register", "Downloads", "Session history"
]
if "velocity_nav_radio" not in st.session_state:
    st.session_state.velocity_nav_radio = "Dashboard"
if "velocity_history" not in st.session_state:
    st.session_state.velocity_history = []

def navigate_to(page):
    st.session_state.velocity_nav_radio = page

with st.sidebar:
    if LOGO_DATA:
        st.markdown(f'<div class="sidebar-logo"><img src="data:image/webp;base64,{LOGO_DATA}" alt="Velocity Roads Group" /></div>', unsafe_allow_html=True)
    else:
        st.markdown("## VELOCITY")
    st.markdown('<div class="sidebar-kicker">OPERATIONS WORKSPACE</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-title">Sign Mapping Studio</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-sub">A focused workspace for processing, viewing and exporting loose chipping sign locations.</div>', unsafe_allow_html=True)
    st.divider()
    st.markdown('<div class="sidebar-kicker">NAVIGATION</div>', unsafe_allow_html=True)
    selected = st.radio("Main navigation", PAGES, key="velocity_nav_radio", label_visibility="collapsed")
    st.divider()
    st.markdown('<div class="sidebar-kicker">WORKSPACE STATUS</div>', unsafe_allow_html=True)
    if get_result() is not None:
        st.success("Processed data available")
        st.caption(f"{len(get_result()):,} unique sign locations")
    else:
        st.info("Waiting for a worksite sheet")
    st.caption("Personal-use build · Local to this PC")

st.markdown(f"""
<div class="topline">
  <div class="breadcrumb">VELOCITY ROADS GROUP &nbsp; / &nbsp; OPERATIONS TOOLS</div>
  <div class="local-pill">● SHARED TRIAL WORKSPACE</div>
</div>
<div class="hero"><div class="hero-inner">
  <div class="hero-logo"><img src="data:image/webp;base64,{LOGO_DATA}" alt="Velocity Roads Group logo" /></div>
  <div class="hero-copy"><div class="hero-eyebrow">OPERATIONS · FIELD DATA · MAPPING</div>
    <h1>Sign Mapping Studio</h1>
    <p>Process loose chipping sign locations, explore operational areas and create map-ready exports.</p>
  </div>
</div></div>
""", unsafe_allow_html=True)

result = get_result()

# -----------------------------------------------------------------------------
# Dashboard
# -----------------------------------------------------------------------------
def render_area_route_planner(area_df, area_name, collected_keys):
    st.markdown('<div class="section-title">Optimised collection route</div>', unsafe_allow_html=True)
    st.caption("Builds a suggested stop order for the outstanding, GPS-mapped signs in this area. The order uses straight-line distances between pins; Google Maps then calculates the actual driving route.")
    outstanding = area_df[
        area_df["Latitude"].notna()
        & area_df["Longitude"].notna()
        & (~area_df["Collected"])
    ].copy()
    if outstanding.empty:
        st.info("There are no outstanding GPS-mapped sign locations in this area.")
        return

    start_text = st.text_input(
        "Starting point (postcode, town or address)",
        value="My Location",
        key=f"route_start_{safe_name(area_name)}",
        help="Leave as My Location to let Google Maps use the device's current location."
    )
    start_lat, start_lon = None, None
    # Optional exact start coordinates make the stop ordering more accurate.
    start_coords = st.text_input(
        "Optional start GPS coordinates (latitude, longitude)",
        value="",
        key=f"route_coords_{safe_name(area_name)}",
        placeholder="e.g. 50.2630, -5.0510",
        help="If supplied, the optimiser starts from this coordinate. Otherwise it starts at a consistent edge of the area."
    )
    if start_coords.strip():
        try:
            parts = [float(x.strip()) for x in start_coords.split(",")]
            if len(parts) != 2 or not (-90 <= parts[0] <= 90 and -180 <= parts[1] <= 180):
                raise ValueError
            start_lat, start_lon = parts
        except Exception:
            st.warning("Enter start coordinates as latitude, longitude, or leave this blank.")

    route = optimise_stop_order(outstanding, start_lat, start_lon)
    st.write(f"**{len(route):,} outstanding stops** included in this route.")
    st.caption("For reliability on phones, the route is split into manageable Google Maps legs. Open each leg in order; each starts from the location you enter above, so for later legs change the start to the previous leg's final stop.")

    # Google Maps URLs have practical waypoint limits, especially on mobile.
    # Each leg contains up to 10 stops: 9 waypoints plus a destination.
    chunk_size = 10
    legs = [route.iloc[i:i + chunk_size].copy() for i in range(0, len(route), chunk_size)]
    for leg_number, leg in enumerate(legs, start=1):
        first = leg.iloc[0]
        last = leg.iloc[-1]
        origin = start_text.strip() or "My Location"
        if leg_number > 1:
            previous = legs[leg_number - 2].iloc[-1]
            origin = f"{float(previous['Latitude']):.6f},{float(previous['Longitude']):.6f}"
        waypoints = leg.iloc[:-1] if len(leg) > 1 else None
        url = google_directions_url(last["Latitude"], last["Longitude"], origin=origin, waypoints=waypoints)
        stop_start = (leg_number - 1) * chunk_size + 1
        stop_end = stop_start + len(leg) - 1
        st.markdown(
            f"**Leg {leg_number}: stops {stop_start}–{stop_end}** · "
            f"{html.escape(str(first['Road']))} to {html.escape(str(last['Road']))}"
        )
        st.link_button(f"Open leg {leg_number} in Google Maps", url, use_container_width=False)

    with st.expander("View the suggested stop order"):
        display = route.copy()
        display.insert(0, "Stop", range(1, len(display) + 1))
        cols = [c for c in ["Stop", "Road", "What3Words", "Latitude", "Longitude", "Signs placed"] if c in display.columns]
        st.dataframe(display[cols], use_container_width=True, hide_index=True)
        st.download_button(
            "Download route stop list (CSV)",
            display[cols].to_csv(index=False).encode("utf-8-sig"),
            f"Velocity_{safe_name(area_name)}_Collection_Route.csv",
            "text/csv",
            use_container_width=True
        )



if selected == "Dashboard":
    page_header("OVERVIEW", "Your mapping dashboard", "A quick view of the latest processed sign locations and the tools in this workspace.")
    if result is None:
        st.markdown('<div class="panel"><div class="panel-title">Welcome to Sign Mapping Studio</div><div class="panel-copy">Start by uploading your Daily Worksite Sheet. The sheet remains the master record: only rows with a positive loose chipping sign count are included. The Collection of Loose Chip is supplementary and never decides which locations appear.</div></div>', unsafe_allow_html=True)
        st.write("")
        c1, c2 = st.columns([1, 1])
        with c1:
            st.button("＋  Start a new mapping run", type="primary", use_container_width=True, on_click=navigate_to, args=("Process data",))
        with c2:
            st.button("View workflow guide", use_container_width=True, on_click=lambda: st.session_state.update(show_guide=not st.session_state.get("show_guide", False)))
        if st.session_state.get("show_guide"):
            st.info("1. Upload the Daily Worksite Sheet. 2. Match the What3Words, signs placed, road and area columns. 3. Add a What3Words API key only if coordinates are missing. 4. Generate locations. 5. Explore maps and downloads.")
        st.markdown('<div class="section-title">Workspace tools</div>', unsafe_allow_html=True)
        cards = st.columns(3)
        items = [("01", "Process data", "Upload and convert your latest worksite records."), ("02", "Combined map", "See all geocoded sign locations together."), ("03", "Area maps", "Open separate maps for areas such as Norfolk and Cornwall.")]
        for col, (num, title, copy) in zip(cards, items):
            with col:
                st.markdown(f'<div class="panel"><div class="eyebrow">{num} / TOOL</div><div class="panel-title">{title}</div><div class="panel-copy">{copy}</div></div>', unsafe_allow_html=True)
    else:
        mapped = result.dropna(subset=["Latitude", "Longitude"])
        areas = result["Area"].nunique()
        cols = st.columns(4)
        with cols[0]: stat_card("SIGN LOCATIONS", f"{len(result):,}", "Unique road / What3Words points")
        with cols[1]: stat_card("GPS READY", f"{len(mapped):,}", f"{len(mapped)/max(len(result),1):.0%} with coordinates")
        with cols[2]: stat_card("NEED COORDINATES", f"{len(result)-len(mapped):,}", "Can be converted using What3Words")
        with cols[3]: stat_card("OPERATIONAL AREAS", f"{areas:,}", "Areas found in the worksite sheet")
        st.write("")
        left, right = st.columns([1.35, 1])
        with left:
            st.markdown('<div class="panel-title">Latest mapping run</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="panel-copy">Generated {st.session_state.get("velocity_last_run", "during this session")}. The Daily Worksite Sheet controls map inclusion; collection data is supplementary.</div>', unsafe_allow_html=True)
            st.write("")
            st.button("Open combined sign map", type="primary", use_container_width=True, on_click=navigate_to, args=("All locations map",))
            st.button("Browse operational areas", use_container_width=True, on_click=navigate_to, args=("Area maps",))
        with right:
            st.markdown('<div class="panel-title">Coordinate coverage</div>', unsafe_allow_html=True)
            st.progress(len(mapped) / max(len(result), 1))
            st.caption(f"{len(mapped):,} of {len(result):,} locations currently have GPS coordinates.")
            st.caption(f"{(result['Collection records'] > 0).sum():,} locations have supplementary collection matches.")
        st.markdown('<div class="section-title">Quick actions</div>', unsafe_allow_html=True)
        q1, q2, q3 = st.columns(3)
        with q1:
            st.button("Process another spreadsheet", use_container_width=True, on_click=navigate_to, args=("Process data",))
        with q2:
            st.button("Open data register", use_container_width=True, on_click=navigate_to, args=("Data register",))
        with q3:
            st.button("Go to downloads", use_container_width=True, on_click=navigate_to, args=("Downloads",))

# -----------------------------------------------------------------------------
# Process data
# -----------------------------------------------------------------------------
elif selected == "Process data":
    page_header("DATA INTAKE", "Process worksite records", "Upload your master worksite sheet and optional collection data, then generate the sign locations.")
    st.markdown('<div class="panel-title">Import field collection updates</div>', unsafe_allow_html=True)
    st.caption("After marking pins as collected in a downloaded map, upload its Collection Updates JSON file here. Collected locations will be remembered on this PC and hidden from future maps.")
    updates_file = st.file_uploader("Collection Updates file", type=["json"], key="collection_updates_file")
    if updates_file is not None and st.button("Import collection updates", type="primary", key="import_collection_updates"):
        try:
            payload = json.load(updates_file)
            if payload.get("format") != "velocity-collection-updates" or not isinstance(payload.get("collected"), list):
                raise ValueError("This is not a valid Velocity Collection Updates file.")
            status = load_collection_status()
            imported = 0
            for item in payload["collected"]:
                if isinstance(item, dict) and item.get("key"):
                    status[str(item["key"])] = item
                    imported += 1
            save_collection_status(status)
            st.success(f"Imported {imported:,} collected locations. They will now be hidden from newly generated maps for both trial users.")
        except Exception as exc:
            st.error(f"Could not import collection updates: {exc}")
    st.divider()
    st.markdown('<div class="panel-title">Source files</div>', unsafe_allow_html=True)
    left, right = st.columns(2)
    with left:
        daily_file = st.file_uploader("Daily Worksite Sheet · required master record", type=["xlsx", "xls", "csv"], key="daily_file")
    with right:
        collection_file = st.file_uploader("Collection of Loose Chip · optional supplementary file", type=["xlsx", "xls", "csv"], key="collection_file")

    if daily_file:
        try:
            daily = load_file(daily_file)
            daily.columns = [str(c).strip() for c in daily.columns]
            st.success(f"Daily Worksite Sheet loaded: {len(daily):,} rows. This file controls which locations appear.")
            with st.expander("Preview Daily Worksite Sheet"):
                st.dataframe(daily.head(10), use_container_width=True)
            st.markdown('<div class="section-title">Match spreadsheet columns</div>', unsafe_allow_html=True)
            cols = list(daily.columns)
            w3w_default = find_col(cols, ["what3 word's with latitude and longitude coordinates", "what3words", "w3w"])
            signs_default = find_col(cols, ["The number of Loose Chipping signs placed on-site today", "signs placed"])
            road_default = find_col(cols, ["Road Name:", "Road Name"])
            date_default = find_col(cols, ["Date Work Carried Out", "Work Date"])
            operator_default = find_col(cols, ["Operator"])
            area_default = find_col(cols, ["Client Name & Depot", "Area", "Contract", "Region"])
            a, b, c = st.columns(3)
            with a:
                w3w_col = st.selectbox("What3Words / coordinate column", cols, index=cols.index(w3w_default) if w3w_default in cols else 0)
            with b:
                signs_col = st.selectbox("Loose chipping signs placed column", cols, index=cols.index(signs_default) if signs_default in cols else 0)
            with c:
                road_col = st.selectbox("Road name column", cols, index=cols.index(road_default) if road_default in cols else 0)
            dcol, ocol = st.columns(2)
            with dcol:
                date_col = st.selectbox("Work date column (optional)", ["— None —"] + cols, index=cols.index(date_default)+1 if date_default in cols else 0)
            with ocol:
                operator_col = st.selectbox("Operator column (optional)", ["— None —"] + cols, index=cols.index(operator_default)+1 if operator_default in cols else 0)
            area_col = st.selectbox(
                "Area / depot column", ["— Derive from Client Name & Depot —"] + cols,
                index=cols.index(area_default)+1 if area_default in cols else 0,
                help="Used to create one separate map for each operational area."
            )

            collection = None
            collection_w3w_col = None
            collection_amount_col = None
            collection_done_col = None
            if collection_file:
                collection = load_file(collection_file)
                collection.columns = [str(c).strip() for c in collection.columns]
                st.success(f"Collection file loaded: {len(collection):,} rows. It will NOT control map inclusion.")
                ccols = list(collection.columns)
                collection_w3w_col = find_col(ccols, ["What3 word location from list", "What3Words", "W3W"])
                collection_amount_col = find_col(ccols, ["amount collected", "collected"])
                collection_done_col = find_col(ccols, ["Done"])
                with st.expander("Collection matching settings"):
                    if collection_w3w_col:
                        st.write(f"What3Words field detected: **{collection_w3w_col}**")
                    else:
                        collection_w3w_col = st.selectbox("Collection What3Words column", ccols)
                    if collection_amount_col:
                        st.write(f"Collection amount field detected: **{collection_amount_col}**")
                    if collection_done_col:
                        st.write(f"Done field detected: **{collection_done_col}**")

            st.markdown('<div class="section-title">Coordinate conversion</div>', unsafe_allow_html=True)
            st.caption("Only Daily Worksite Sheet records with a sign count greater than zero and a valid What3Words address will be included.")
            api_key = st.text_input("What3Words API key (optional when GPS coordinates are already in the sheet)", type="password", help="Used only for this processing run. Do not save it in the spreadsheet.")
            if st.button("Generate sign locations", type="primary", use_container_width=True):
                work = pd.DataFrame()
                work["Road"] = daily[road_col].fillna("").astype(str).str.strip()
                work["Area"] = (
                    daily[area_col].apply(derive_area)
                    if area_col != "— Derive from Client Name & Depot —"
                    else daily[area_default].apply(derive_area) if area_default in daily.columns
                    else "Unassigned"
                )
                work["Raw location"] = daily[w3w_col]
                work["What3Words"] = daily[w3w_col].apply(normalise_w3w)
                work["Signs placed"] = pd.to_numeric(daily[signs_col], errors="coerce").fillna(0)
                work["Latitude"], work["Longitude"] = zip(*daily[w3w_col].apply(extract_coordinates))
                work["Work date"] = daily[date_col] if date_col != "— None —" else ""
                work["Operator"] = daily[operator_col] if operator_col != "— None —" else ""
                work = work[(work["Signs placed"] > 0) & (work["What3Words"].notna()) & (work["Road"] != "")].copy()
                grouped = work.groupby(["Area", "Road", "What3Words"], as_index=False, dropna=False).agg({
                    "Signs placed": "sum", "Latitude": "first", "Longitude": "first",
                    "Work date": lambda x: "; ".join(dict.fromkeys(str(v) for v in x if pd.notna(v) and str(v).strip())),
                    "Operator": lambda x: "; ".join(dict.fromkeys(str(v) for v in x if pd.notna(v) and str(v).strip())),
                    "Raw location": "first"
                })
                grouped["Collection amount"] = 0
                grouped["Collection records"] = 0
                grouped["Collection done values"] = ""
                if collection is not None and collection_w3w_col:
                    cwork = pd.DataFrame()
                    cwork["What3Words"] = collection[collection_w3w_col].apply(normalise_w3w)
                    cwork["Collection amount"] = pd.to_numeric(collection[collection_amount_col], errors="coerce").fillna(0) if collection_amount_col else 0
                    cwork["Collection done values"] = collection[collection_done_col].fillna("").astype(str) if collection_done_col else ""
                    cwork = cwork[cwork["What3Words"].notna()]
                    cagg = cwork.groupby("What3Words").agg(**{
                        "Collection amount": ("Collection amount", "sum"),
                        "Collection records": ("Collection amount", "size"),
                        "Collection done values": ("Collection done values", lambda x: "; ".join(sorted(set(v for v in x if v.strip()))))
                    }).reset_index()
                    grouped = grouped.drop(columns=["Collection amount", "Collection records", "Collection done values"]).merge(cagg, on="What3Words", how="left")
                    grouped["Collection amount"] = grouped["Collection amount"].fillna(0)
                    grouped["Collection records"] = grouped["Collection records"].fillna(0).astype(int)
                    grouped["Collection done values"] = grouped["Collection done values"].fillna("")
                grouped["Status"] = "Coordinates found in Daily Worksite Sheet"
                missing = grouped["Latitude"].isna() | grouped["Longitude"].isna()
                if api_key and missing.any():
                    unique_missing = grouped.loc[missing, "What3Words"].drop_duplicates().tolist()
                    progress = st.progress(0)
                    status = st.empty()
                    cache = {}
                    for i, words in enumerate(unique_missing):
                        try:
                            cache[words] = w3w_to_coordinates(words, api_key)
                        except Exception as exc:
                            cache[words] = (None, None)
                            grouped.loc[grouped["What3Words"] == words, "Status"] = f"What3Words error: {str(exc)[:100]}"
                        progress.progress((i + 1) / max(len(unique_missing), 1))
                        status.write(f"Converted {i+1:,} of {len(unique_missing):,} unique What3Words addresses")
                    for idx in grouped.index[missing]:
                        lat, lon = cache.get(grouped.at[idx, "What3Words"], (None, None))
                        grouped.at[idx, "Latitude"] = lat
                        grouped.at[idx, "Longitude"] = lon
                        if lat is not None:
                            grouped.at[idx, "Status"] = "Converted using What3Words API"
                elif missing.any():
                    grouped.loc[missing, "Status"] = "Needs GPS coordinates or What3Words API conversion"
                positive_rows = int((pd.to_numeric(daily[signs_col], errors="coerce").fillna(0) > 0).sum())
                no_w3w_rows = int(((pd.to_numeric(daily[signs_col], errors="coerce").fillna(0) > 0) & daily[w3w_col].apply(normalise_w3w).isna()).sum())
                st.session_state["velocity_result"] = grouped
                st.session_state["velocity_stats"] = {
                    "positive_sign_rows": positive_rows,
                    "mapped_records": int(grouped["Latitude"].notna().sum()),
                    "missing_w3w_rows": no_w3w_rows,
                }
                run_time = datetime.now().strftime("%d %b %Y, %H:%M")
                st.session_state["velocity_last_run"] = run_time
                locations_for_cloud = grouped.astype(object).where(pd.notna(grouped), None).to_dict(orient="records")
                save_shared_workspace({"locations": locations_for_cloud, "collection_status": load_collection_status(), "last_run": run_time})
                st.session_state["velocity_history"].insert(0, {
                    "Run": run_time, "Locations": len(grouped), "Areas": grouped["Area"].nunique(),
                    "GPS ready": int(grouped["Latitude"].notna().sum()), "Source": daily_file.name
                })
                st.success(f"Generated {len(grouped):,} unique sign locations across {grouped['Area'].nunique():,} areas.")
                st.info(f"Road name source: {road_col}. Area source: {area_col if area_col != '— Derive from Client Name & Depot —' else area_default or 'Unassigned'}.")
                st.success("Your mapping run is saved to the shared online workspace. Use the Dashboard tab in the left navigation to view the overview.")
        except Exception as exc:
            st.error(f"Could not read the uploaded files: {exc}")
    else:
        st.info("Upload the Daily Worksite Sheet to begin. The Collection of Loose Chip file is optional.")


# -----------------------------------------------------------------------------
# Combined map
# -----------------------------------------------------------------------------
elif selected == "All locations map":
    page_header("MAP VIEW", "All Velocity sign locations", "One combined map showing every sign location with available GPS coordinates.")
    if result is None:
        st.info("No processed locations yet. Go to Process data and generate your sign locations first.")
        st.button("Go to Process data", type="primary", on_click=navigate_to, args=("Process data",))
    else:
        mapped = result[(result["Latitude"].notna()) & (result["Longitude"].notna()) & (~result["Collected"])]
        a,b,c,d = st.columns(4)
        with a: stat_card("TOTAL SIGN LOCATIONS", f"{len(result):,}")
        with b: stat_card("OUTSTANDING", f"{len(result[result['Collected'] == False]):,}")
        with c: stat_card("COLLECTED", f"{int(result['Collected'].sum()):,}")
        with d: stat_card("AWAITING GPS", f"{result['Latitude'].isna().sum():,}")
        if not mapped.empty:
            st.caption("Map background: Esri World Street Map · No user API key is required. Mark pins collected in the downloaded map, then import its updates file on the Process data page.")
            fmap = make_map(result, "Velocity — All Sign Locations", set(load_collection_status().keys()))
            st_folium(fmap, height=650, use_container_width=True, key="combined_velocity_map")
            st.download_button("Download combined interactive map (HTML)", fmap.get_root().render().encode("utf-8"), "Velocity_All_Sign_Locations.html", "text/html")
        else:
            st.warning("No GPS coordinates are available yet. Locations without GPS coordinates need GPS values added to the spreadsheet. What3Words conversion is optional and requires a What3Words API key.")

# -----------------------------------------------------------------------------
# Area maps
# -----------------------------------------------------------------------------
elif selected == "Area maps":
    page_header("OPERATIONAL AREAS", "Browse area maps", "Choose an operational area to view its sign locations. The combined map remains available separately.")
    if result is None:
        st.info("No processed locations yet. Go to Process data to generate the area maps.")
    else:
        areas = sorted(result["Area"].fillna("Unassigned").astype(str).unique())
        selected_area = st.selectbox("Select operational area", areas)
        area_df = result[result["Area"].astype(str) == selected_area].copy()
        mapped_area = area_df[(area_df["Latitude"].notna()) & (area_df["Longitude"].notna()) & (~area_df["Collected"])]
        a,b,c,d = st.columns(4)
        with a: stat_card("SIGN LOCATIONS", f"{len(area_df):,}")
        with b: stat_card("OUTSTANDING", f"{int((~area_df['Collected']).sum()):,}")
        with c: stat_card("COLLECTED", f"{int(area_df['Collected'].sum()):,}")
        with d: stat_card("SIGNS PLACED", f"{area_df['Signs placed'].sum():,.0f}")
        if not mapped_area.empty:
            st.caption("Map background: Esri World Street Map · No user API key is required. Mark pins collected in the downloaded map, then import its updates file on the Process data page.")
            amap = make_map(area_df, f"Velocity — {selected_area}", set(load_collection_status().keys()))
            st_folium(amap, height=570, use_container_width=True, key=f"area_map_{safe_name(selected_area)}")
            st.download_button(f"Download {selected_area} interactive map (HTML)", amap.get_root().render().encode("utf-8"), f"Velocity_{safe_name(selected_area)}_Sign_Map.html", "text/html")
        else:
            st.warning(f"No GPS coordinates are available for {selected_area} yet.")
        render_area_route_planner(area_df, selected_area, set(load_collection_status().keys()))
        with st.expander(f"Preview {selected_area} sign register"):
            st.dataframe(area_df, use_container_width=True)

# -----------------------------------------------------------------------------
# Data register
# -----------------------------------------------------------------------------
elif selected == "Data register":
    page_header("LOCATION REGISTER", "Sign location data", "Search and inspect the processed road / What3Words records before exporting.")
    if result is None:
        st.info("No processed locations yet. Go to Process data to create the register.")
    else:
        search = st.text_input("Search road, area or What3Words address")
        area_filter = st.selectbox("Filter by area", ["All areas"] + sorted(result["Area"].fillna("Unassigned").astype(str).unique()))
        view = result.copy()
        if area_filter != "All areas":
            view = view[view["Area"].astype(str) == area_filter]
        if search.strip():
            term = search.strip().casefold()
            mask = view[["Road", "Area", "What3Words"]].astype(str).apply(lambda col: col.str.casefold().str.contains(term, na=False)).any(axis=1)
            view = view[mask]
        st.caption(f"Showing {len(view):,} of {len(result):,} locations.")
        st.dataframe(view, use_container_width=True, height=560)

# -----------------------------------------------------------------------------
# Downloads
# -----------------------------------------------------------------------------
elif selected == "Downloads":
    page_header("EXPORT CENTRE", "Downloads and reports", "Export coordinate registers, Google My Maps files, PDF reports and area map bundles.")
    if result is None:
        st.info("No processed locations yet. Generate sign locations before downloading reports.")
    else:
        areas = sorted(result["Area"].fillna("Unassigned").astype(str).unique())
        xbuf = io.BytesIO()
        with pd.ExcelWriter(xbuf, engine="openpyxl") as writer:
            result.to_excel(writer, index=False, sheet_name="Sign Locations")
        st.markdown('<div class="section-title">Main exports</div>', unsafe_allow_html=True)
        d1,d2 = st.columns(2)
        with d1:
            st.download_button("Download Excel coordinate list", xbuf.getvalue(), "Velocity_Sign_Coordinates.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
            st.download_button("Download combined Google My Maps KML", make_kml(result, "Velocity — All Sign Locations"), "Velocity_All_Sign_Locations.kml", "application/vnd.google-earth.kml+xml", use_container_width=True)
        with d2:
            st.download_button("Download CSV coordinate list", result.to_csv(index=False).encode("utf-8-sig"), "Velocity_Sign_Coordinates.csv", "text/csv", use_container_width=True)
            st.download_button("Download combined PDF register", build_pdf(result, "Velocity Sign Mapping — All Areas"), "Velocity_Combined_Sign_Register.pdf", "application/pdf", use_container_width=True)
        st.markdown('<div class="section-title">Area map and report bundle</div>', unsafe_allow_html=True)
        st.caption(f"Create a ZIP containing a separate interactive map, KML and PDF register for each of the {len(areas)} areas.")
        if st.button("Prepare all area maps and PDF registers", type="primary", use_container_width=True):
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as archive:
                for area in areas:
                    subset = result[result["Area"].astype(str) == area].copy()
                    name = safe_name(area)
                    fmap = make_map(subset, f"Velocity — {area}", set(load_collection_status().keys()))
                    if fmap:
                        archive.writestr(f"{name}/Velocity_{name}_Sign_Map.html", fmap.get_root().render())
                    archive.writestr(f"{name}/Velocity_{name}_Sign_Locations.kml", make_kml(subset, f"Velocity — {area}"))
                    archive.writestr(f"{name}/Velocity_{name}_Sign_Register.pdf", build_pdf(subset, f"Velocity Sign Mapping — {area}"))
            st.session_state["velocity_area_zip"] = zip_buffer.getvalue()
        if "velocity_area_zip" in st.session_state:
            st.download_button("Download all area maps and registers (ZIP)", st.session_state["velocity_area_zip"], "Velocity_All_Area_Maps_and_Registers.zip", "application/zip", use_container_width=True)

# -----------------------------------------------------------------------------
# Session history
# -----------------------------------------------------------------------------
elif selected == "Session history":
    page_header("RECENT ACTIVITY", "Processing history", "Runs completed during this open application session. This history clears when the app is restarted.")
    history = st.session_state.get("velocity_history", [])
    if history:
        st.dataframe(pd.DataFrame(history), use_container_width=True, hide_index=True)
        st.caption("This is local in-memory session history only; no records are sent to a server or saved permanently by this version.")
    else:
        st.info("No processing runs recorded in this session yet.")

st.markdown('<div class="footer">SHARED TRIAL BUILD · Your files are processed by this application on this computer. The Daily Worksite Sheet controls map inclusion; the Collection of Loose Chip remains supplementary. Map tiles are supplied by OpenStreetMap. Processing history is kept only for the current app session.</div>', unsafe_allow_html=True)
