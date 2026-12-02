"""How fragile is the sky? - an explorable explanation of the air network.

Run:  streamlit run app.py
Needs the files created by prepare_data.py and precompute_robustness.py.

Structure: network.py computes, charts.py draws, this file builds the page.
"""
import math

import pandas as pd
import streamlit as st

import charts
from network import (average_flights, build_graph, close_airports, country_losses,
                     flights_from, largest_component, load_data,
                     passengers_cancelled, shortest_route)

st.set_page_config(page_title="How fragile is the sky?", layout="wide")

# Popular airports shown at the top of the airport lists.
POPULAR = ["FCO", "LHR", "CDG", "FRA", "DXB", "JFK", "ATL", "PEK", "SIN", "SYD"]

# Readable names where the city name in the data is odd or misleading.
NAME_FIXES = {
    "FRA": "Frankfurt",
    "FAE": "Faroe Islands",      # data: "Vágar"
    "IPC": "Easter Island",      # data: "Isla De Pascua"
    "NRT": "Tokyo",              # data: "Narita"
}


# ----------------------------------------------------------------- data ----
# st.cache_data / st.cache_resource: computed once, not on every click.
@st.cache_data
def get_data():
    return load_data()


@st.cache_resource
def get_graph():
    routes, airports = get_data()
    return build_graph(routes, airports)


@st.cache_data
def get_average_flights():
    return average_flights(get_graph())


@st.cache_resource(max_entries=10)
def get_closed_graph(closed):
    """Network without the closed airports (kept for the last 10 scenarios)."""
    return close_airports(get_graph(), closed)


def closure_impact(closed):
    """Network-wide effect of closing the airports in `closed` (a tuple)."""
    routes, airports = get_data()
    G = get_graph()
    H = get_closed_graph(closed)
    main_before = set(largest_component(G))
    main_after = set(largest_component(H))
    country_of = dict(zip(airports["iata"], airports["country"]))
    inside = routes["origin"].isin(closed) & routes["destination"].isin(closed)
    domestic = inside & (routes["origin"].map(country_of)
                         == routes["destination"].map(country_of))
    passengers = passengers_cancelled(routes, closed)
    return {
        "passengers": passengers,
        # Mention domestic flights only if they are a real part of the total
        # (e.g. United States), not for one tiny route (Dubai has two airports).
        "has_domestic": routes.loc[domestic, "passengers"].sum() >= 0.05 * passengers,
        # open airports that were in the main network and are not any more
        "lost_main": len(main_before - main_after - set(closed)),
    }


@st.cache_data
def get_robustness():
    return pd.read_csv("data/robustness.csv")


@st.cache_data
def get_robustness_states():
    """Open airports in / out of the main network at each whole % (0-20),
    for the random run (seed 0) and hubs-first, with their coordinates."""
    _, airports = get_data()
    states = pd.read_csv("data/robustness_states.csv")
    return states.merge(airports[["iata", "lat", "lon", "continent"]], on="iata")


@st.cache_data
def get_hub_metrics():
    """Degree, PageRank and betweenness per airport (precompute_hubs.py)."""
    return pd.read_csv("data/hub_metrics.csv")


@st.cache_data
def get_degree_distribution():
    """Share of airports per degree, real vs random network (precompute_hubs.py)."""
    return pd.read_csv("data/degree_distribution.csv")


@st.cache_data
def main_network_size():
    """Number of airports in the main network (the experiment's 100%)."""
    return len(largest_component(get_graph()))


@st.cache_data
def share_within_three(origin):
    """Share of the world's other airports reachable within 3 flights."""
    _, airports = get_data()
    flights = flights_from(get_graph(), origin)
    within = sum(1 for code, n in flights.items() if 1 <= n <= 3)
    return within / (len(airports) - 1)


@st.cache_resource
def get_place_names():
    """{code: readable city name}, e.g. "SYD" -> "Sydney".

    Built once: looking up a name is then instant, which matters because
    the airport lists call it for all ~3,800 airports on every click.
    cache_resource (not cache_data) returns the same dict without copying
    it on every call.
    """
    _, airports = get_data()
    # "Sydney (Mascot)" -> "Sydney", "Istanbul(Bakırköy)" -> "Istanbul"
    cities = airports["city"].str.split("(", regex=False).str[0].str.strip()
    names = dict(zip(airports["iata"], cities))
    names.update(NAME_FIXES)
    return names


@st.cache_resource
def get_airport_labels():
    """{code: "City (IATA) · Country"}: the text shown in the airport lists.

    Streamlit searches in this text, so the reader can type a city,
    a code or a country.
    """
    _, airports = get_data()
    names = get_place_names()
    labels = {}
    for row in airports.itertuples():
        if names[row.iata] == row.iata:          # no city name in the data
            labels[row.iata] = f"{row.iata} · {row.country_name}"
        else:
            labels[row.iata] = f"{names[row.iata]} ({row.iata}) · {row.country_name}"
    return labels


def place_name(iata, airports=None):
    """Readable name of an airport, e.g. "FCO" -> "Rome"."""
    return get_place_names()[iata]


def collapse_point(curves):
    """% of airports closed at which the hubs-first line drops the most."""
    drop = -curves["hubs"].diff()
    return curves.loc[drop.idxmax(), "pct_closed"]


def whole_steps_around(pct):
    """The two whole % (slider steps) around a drop ending at pct:
    14.0 -> (13, 14); 13.5 -> (13, 14)."""
    after = math.ceil(pct)
    return after - 1, after


def placeholder(what):
    """Grey box for sections that are not built yet."""
    st.info(f"Coming soon: {what}")


# ------------------------------------------------------------- sections ----
# Decorative plane in the top right corner of the hero (SVG in static/,
# served at app/static/). It is placed with absolute positioning relative to
# the page container, so its trail can run into the right page margin.
# - the page container gets position: relative (reference for top/right);
# - the main area gets overflow-x: hidden (no horizontal scrollbar);
# - the hero text is limited to 65% of the width (55% on windows narrower
#   than 1300 px), so it never runs under the plane;
# - below 1100 px the plane is hidden and the text uses the full width.
# Values chosen by measuring in the browser: the plane sits ~30 px above the
# title, the trail ends a few px before the screen edge, and there are
# ~45 px between the trail and the metrics.
PLANE_TOP_PX = 0
PLANE_RIGHT_PX = -78
HERO_PLANE = f"""
<style>
  [data-testid="stMainBlockContainer"] {{ position: relative; }}
  [data-testid="stMain"] {{ overflow-x: hidden; }}
  .st-key-hero_text {{ max-width: 65%; }}
  .hero-plane {{ position: absolute; top: {PLANE_TOP_PX}px; right: {PLANE_RIGHT_PX}px;
                 width: 520px; pointer-events: none; z-index: 0; }}
  .hero-plane img {{ width: 520px; height: auto; display: block; }}
  @media (max-width: 1300px) {{ .st-key-hero_text {{ max-width: 55%; }} }}
  @media (max-width: 1100px) {{
    .hero-plane {{ display: none; }}
    .st-key-hero_text {{ max-width: 100%; }}
  }}
</style>
<div class="hero-plane"><img src="app/static/hero_plane.svg" alt=""></div>
"""


def hero(routes, airports):
    st.markdown(HERO_PLANE, unsafe_allow_html=True)
    # key="hero_text": Streamlit adds the CSS class .st-key-hero_text,
    # used above to limit the width of the text.
    with st.container(key="hero_text"):
        st.title("How fragile is the sky?")
        st.markdown("*What happens to the world's air network when skies close, "
                    "starting from Rome.*")
        st.write(
            "In April 2010, a volcanic ash cloud from Iceland grounded flights "
            "across most of Europe for days. Skies close more often than we "
            "think: because of volcanoes, pandemics and wars. This page lets you "
            "close them yourself and see what breaks."
        )

    # routes.csv has one row per direction (A->B and B->A), so the number of
    # routes (airport pairs) is half the number of rows.
    n_routes = len(routes) // 2
    passengers_bn = routes["passengers"].sum() / 1e9
    c1, c2, c3 = st.columns(3)
    c1.metric("Airports", f"{len(airports):,}")
    c2.metric("Routes", f"{n_routes:,}")
    c3.metric("Passengers flown (2019)", f"{passengers_bn:.1f} billion",
              help="Each flight counts separately: a trip with one connection "
                   "counts twice.")
    st.caption(charts.SOURCE)

    # Navigation: links to the anchors of the section headers.
    st.markdown(
        "[1 · The world is small](#world-small) → "
        "[2 · Hubs make the world small](#hubs) → "
        "[3 · Close a country](#close-a-country) → "
        "[4 · Break the hubs](#break-the-hubs)"
    )


# Options of the "within N flights" control -> flight group.
WITHIN_OPTIONS = {"1 flight": "1", "2 flights": "2", "3 flights": "3", "4+": "4+"}


def busiest_per_continent(airports):
    """The airport with most passengers on each continent (for map labels)."""
    top = airports.sort_values("passengers", ascending=False)
    top = top.groupby("continent").head(1).copy()
    top["name"] = top["city"].str.split(" (", regex=False).str[0]
    return top


def route_table(route, airports):
    """Airports of a route (list of codes) as a DataFrame for charts.add_route."""
    table = airports.set_index("iata").loc[route, ["lat", "lon"]].reset_index()
    table["label"] = [f"{code} · {place_name(code, airports)}" for code in route]
    return table


def describe_route(route, airports):
    """["FCO", "DXB", "SYD"] -> "2 flights, via Dubai (DXB)"."""
    n = len(route) - 1
    if n == 1:
        return "1 flight: direct"
    stops = [f"{place_name(code, airports)} ({code})" for code in route[1:-1]]
    return f"{n} flights, via " + ", ".join(stops)


def airport_options(airports, exclude=None):
    """Popular airports first, then all others in alphabetical order
    (airports without a city name at the very end)."""
    labels = get_airport_labels()
    names = get_place_names()
    popular = [code for code in POPULAR if code != exclude]
    others = sorted(set(airports["iata"]) - set(POPULAR) - {exclude},
                    key=lambda code: (names[code] == code, labels[code]))
    return popular + others


def airport_label(code):
    """Text of an airport in the lists: "Rome (FCO) · Italy"."""
    return get_airport_labels()[code]


def section_rome(routes, airports):
    st.header("1 · The world is small", anchor="world-small")

    # The airport selectors are drawn BELOW the map, but the title and map
    # above need their values. Streamlit keeps widget values in
    # st.session_state under their key, so we read them here.
    origin = st.session_state.get("origin", "FCO")              # Rome by default
    destination = st.session_state.get("destination")          # None = no route
    name = place_name(origin, airports)

    # --- data: flights needed from origin to every airport ---
    G = get_graph()
    airports = airports.copy()
    airports["degree"] = airports["iata"].map(dict(G.degree()))
    airports["passengers"] = airports["iata"].map(
        routes.groupby("origin")["passengers"].sum())

    flights = flights_from(G, origin)
    others_df = airports[airports["iata"] != origin].copy()
    n_flights = others_df["iata"].map(flights)            # NaN = unreachable
    others_df["group"] = n_flights.apply(
        lambda n: "unreachable" if pd.isna(n) else charts.flight_group(int(n)))
    # Tooltip: airport, city and country, flights from origin, destinations.
    others_df["hover"] = (
        "<b>" + others_df["iata"] + " · " + others_df["name"] + "</b><br>"
        + others_df["city"] + ", " + others_df["country_name"]
        + "<br>Flights from " + name + ": "
        + n_flights.apply(lambda n: "unreachable" if pd.isna(n) else str(int(n)))
        + "<br>" + others_df["degree"].astype(str) + " direct destinations"
    )
    counts = {g: int((others_df["group"] == g).sum()) for g in charts.FLIGHT_GROUPS}
    n_unreachable = int((others_df["group"] == "unreachable").sum())

    # --- insight title and text, built from the numbers ---
    within3 = counts["1"] + counts["2"] + counts["3"]
    in_ten = round(10 * within3 / len(others_df))
    st.subheader(f"From {name}, {in_ten} in 10 airports in the world are at "
                 "most three flights away.")
    st.write(
        f"{name} has direct flights to {counts['1']:,} airports. With one "
        f"connection you can reach {counts['2']:,} more. The world is a "
        "\"small world\": on average, any two airports are just "
        f"{get_average_flights():.2f} flights apart."
    )

    with st.container(border=True):
        # --- controls: number of flights and region, side by side ---
        flights_col, region_col = st.columns(2)
        with flights_col:
            choice = st.segmented_control(f"Airports within … from {name}",
                                          list(WITHIN_OPTIONS), default="1 flight")
        with region_col:
            region = st.segmented_control("Region", list(charts.REGIONS),
                                          default="World")
        # segmented_control returns None if the reader un-clicks the button.
        within = WITHIN_OPTIONS[choice or "1 flight"]
        region = region or "World"

        n = charts.group_rank(within)
        reached = sum(counts[g] for g in charts.FLIGHT_GROUPS[:n])
        share = 100 * reached / len(others_df)
        if within == "4+":
            st.markdown(f"**Reachable at all: {reached:,} airports "
                        f"({share:.0f}% of the world)**")
        else:
            st.markdown(f"**Within {n} flight{'s' if n > 1 else ''}: {reached:,} "
                        f"airports ({share:.0f}% of the world)**")

        # --- route to the chosen destination (if any) ---
        route = None
        if destination and destination != origin:
            route = shortest_route(G, origin, destination)

        # --- map ---
        origin_row = airports[airports["iata"] == origin].iloc[0]
        hubs = busiest_per_continent(others_df)
        route_df = None
        if route:
            route_df = route_table(route, airports)
            # Airports on the route get the orange route label instead.
            hubs = hubs[~hubs["iata"].isin(route)]
        st.plotly_chart(
            charts.origin_map(others_df, origin_row, f"{name} ({origin})",
                              within, hubs, region, route_df),
            width="stretch", config=charts.PLOTLY_CONFIG)

        if destination and destination != origin:
            target = f"{place_name(destination, airports)} ({destination})"
            if route:
                st.markdown(f"**{name} → {target}: {describe_route(route, airports)}**")
                st.caption("Fewest flights in the network, not the fastest or "
                           "a bookable itinerary.")
            else:
                st.markdown(f"**{name} → {target}: no connection in the network.**")

        note = (f"{n_unreachable:,} airports cannot be reached at all (empty circles). "
                if n_unreachable else "")
        st.caption("Dot size: number of direct destinations. Lines: direct flights. "
                   "Labels: busiest airport of each continent. Route: fewest "
                   "flights, busiest option. " + note)

    # --- below the map: airport selectors (1/3) and bars (2/3) ---
    select_col, bar_col = st.columns([1, 2])
    with select_col:
        # key="origin" / "destination": the choice is stored in
        # st.session_state and used above (and in section 3).
        st.selectbox(
            "Not from Rome? See the world from another airport:",
            airport_options(airports), key="origin",
            format_func=airport_label,
        )
        st.selectbox(
            f"Find your route: where do you want to go from {name}?",
            airport_options(airports, exclude=origin), key="destination",
            index=None, placeholder="Type a city, code or country",
            format_func=airport_label,
        )
    with bar_col:
        st.plotly_chart(charts.flights_bar(counts, len(others_df), within),
                        width="stretch", config=charts.PLOTLY_CONFIG)


# Modes of the top-10 chart in section 2: column in hub_metrics.csv,
# one-line explanation, value format, axis title.
HUB_MODES = {
    "Destinations": ("degree", "Number of airports with a direct flight.",
                     "{:,.0f}", "direct destinations"),
    "Importance": ("pagerank", "PageRank: an airport is important if important "
                   "airports send many passengers to it.",
                   "{:.2%}", "share of total PageRank"),
    "Bridges": ("betweenness", "Betweenness: how many shortest trips between "
                "other airports pass through it.",
                "{:.1%}", "share of shortest trips passing through"),
}


def hub_focal(mode, metrics):
    """The airport highlighted in orange in section 2, in BOTH charts:
    no. 1 by destinations or by PageRank, and Anchorage for bridges."""
    if mode == "Bridges":
        return "ANC"
    column = HUB_MODES[mode][0]
    return metrics.loc[metrics[column].idxmax(), "iata"]


def section_hubs():
    st.header("2 · Hubs make the world small", anchor="hubs")
    st.subheader("Most airports have a handful of routes; a few hundred hubs "
                 "connect them all.")

    metrics = get_hub_metrics()
    distribution = get_degree_distribution()
    top_hub = metrics.loc[metrics["degree"].idxmax()]
    random_max = distribution.loc[distribution["network"] == "random", "degree"].max()
    st.write(
        f"The median airport has direct flights to just "
        f"{metrics['degree'].median():.0f} destinations, and only "
        f"{(metrics['degree'] >= 100).sum()} airports have 100 or more; "
        f"{place_name(top_hub['iata'])} has {top_hub['degree']}. In a random "
        "network of the same size, the biggest airport would have about "
        f"{random_max}."
    )

    # The mode control is drawn in the right column, AFTER the left chart,
    # but the left chart highlights the same airport: read the mode from
    # st.session_state (Destinations on the first visit).
    mode = st.session_state.get("hub_mode") or "Destinations"
    focal = hub_focal(mode, metrics)
    focal_degree = int(metrics.loc[metrics["iata"] == focal, "degree"].iloc[0])
    sharing = int((metrics["degree"] == focal_degree).sum())   # airports at that point
    focal_label = (f"{place_name(focal)}: {focal_degree} destinations" if sharing == 1
                   else f"incl. {place_name(focal)} ({focal_degree})")

    left, right = st.columns(2)
    with left:
        st.markdown("**Real airports have a heavy tail; a random network has none.**")
        st.plotly_chart(
            charts.degree_chart(distribution,
                                f"{place_name(top_hub['iata'])}: {top_hub['degree']}",
                                len(metrics), focal_degree, focal_label),
            width="stretch", config=charts.STATIC_MAP_CONFIG)

    with right:
        st.segmented_control("Rank airports by", list(HUB_MODES),
                             default="Destinations", key="hub_mode")
        column, explanation, value_format, axis_title = HUB_MODES[mode]
        st.caption(explanation)

        top = metrics.nlargest(10, column).copy()
        top["value"] = top[column]
        # Shorten long city names, but always keep the code: "Dallas-Fort W… (DFW)".
        top["label"] = [f"{charts.short_label(place_name(c), 14)} ({c})"
                        for c in top["iata"]]
        first, second = top["iata"].iloc[0], top["iata"].iloc[1]
        notes = {}
        if mode == "Destinations":
            title = f"{place_name(first)} connects to more airports than any other."
        elif mode == "Importance":
            title = (f"By PageRank, {place_name(first)} and {place_name(second)} "
                     "are the most central airports.")
        else:
            title = ("Anchorage is small but irreplaceable: it is the gateway "
                     "to Alaska.")
            notes = {focal: f"only {focal_degree} destinations"}
        st.markdown(f"**{title}**")
        st.plotly_chart(charts.hubs_bar(top, focal, value_format, axis_title, notes),
                        width="stretch", config=charts.STATIC_MAP_CONFIG)

    st.caption("Each dot shows how many airports have exactly X direct "
               "destinations. The bottom row are airports that are unique in "
               "their number of destinations, e.g. Frankfurt with 356. Random "
               "baseline: Erdős–Rényi graph with the same number of airports and "
               "routes (fixed seed).")


# Preset scenarios for section 3 (ISO country codes), in display order.
PRESETS = {
    # Approximation of the countries whose airspace closed in April 2010.
    "2010 ash cloud": ["GB", "IE", "NO", "SE", "FI", "DK", "DE", "NL", "BE", "PL"],
    "United States": ["US"],
    "China": ["CN"],
    "Gulf hubs": ["AE", "QA"],
}

# One line under the pills. Checked against the data: the US and China are
# the two largest markets (departing passengers); after closing the Gulf,
# most rerouted trips between big airports transfer in London and Istanbul.
PRESET_NOTES = {
    "2010 ash cloud": "April 2010: volcanic ash closed most of northern "
                      "Europe's airspace.",
    "United States": "The world's largest air market.",
    "China": "Asia's largest air market.",
    "Gulf hubs": "The world's biggest transfer hubs, and yet the network "
                 "reroutes via London and Istanbul.",
}


def preset_changed():
    """Callback of the scenario pills: fill the country list with the preset.

    Streamlit runs callbacks BEFORE redrawing the page, so the multiselect
    below already shows the new countries.
    """
    preset = st.session_state["preset"]
    st.session_state["closed_countries"] = list(PRESETS[preset]) if preset else []


def countries_changed():
    """Callback of the country list: keep the pill only if it still matches."""
    chosen = sorted(st.session_state["closed_countries"])
    matching = [name for name, codes in PRESETS.items() if sorted(codes) == chosen]
    st.session_state["preset"] = matching[0] if matching else None


def headline(passenger_share, cut_share):
    """Short verdict from the numbers, e.g.
    "The network barely notices, but 1 in 4 passengers loses their flight."

    passenger_share: share (0-1) of world passengers on cancelled flights.
    cut_share: share (0-1) of open airports that lose all connections.
    """
    network = ("The network barely notices" if cut_share < 0.01
               else "The network takes a hit")
    if passenger_share < 0.01:
        return f"{network}, and fewer than 1 in 100 passengers lose their flight."
    one_in = round(1 / passenger_share)
    return f"{network}, but 1 in {one_in} passengers loses their flight."


def losses_insight(losses, closed_countries, airports, n=8):
    """One sentence about the hardest-hit countries, only if the data
    supports it; otherwise None.

    - more than half of the top n are small (< 5 million departing
      passengers a year)                     -> small, dependent places;
    - else more than half of the top n are on the same continent as a
      closed country                         -> nearby countries.
    """
    top = losses.nlargest(n, "share_lost")
    if (top["passengers_total"] < 5e6).sum() > n / 2:
        return "Small, dependent places are hit hardest."
    continent_of = airports.drop_duplicates("country").set_index("country")["continent"]
    closed_continents = set(continent_of[closed_countries])
    if top["country"].map(continent_of).isin(closed_continents).sum() > n / 2:
        return "Nearby countries that use them as a gateway lose most."
    return None


def section_close(routes, airports):
    st.header("3 · Close a country", anchor="close-a-country")
    st.subheader("Close a country: other hubs take over, but millions lose "
                 "their flights.")

    origin = st.session_state.get("origin", "FCO")       # chosen in section 1
    name = place_name(origin)

    # First visit: start with the 2010 ash cloud.
    if "preset" not in st.session_state:
        st.session_state["preset"] = "2010 ash cloud"
        st.session_state["closed_countries"] = list(PRESETS["2010 ash cloud"])

    with st.container(border=True):
        close_panel(routes, airports, origin, name)

    # Bridge to section 4.
    st.markdown("*Hubs are spread across many countries, so when one region "
                "closes, others take over. But what if the biggest hubs closed "
                "everywhere at once?*")


def close_panel(routes, airports, origin, name):
    """Everything inside the box of section 3: controls, numbers, map, bars."""
    # --- controls: scenario pills, a note, one country list ---
    st.pills("Scenario", list(PRESETS), key="preset", on_change=preset_changed)
    if st.session_state["preset"]:
        st.caption(PRESET_NOTES[st.session_state["preset"]])
    country_names = dict(zip(airports["country"], airports["country_name"]))
    st.multiselect("Countries to close", sorted(country_names, key=country_names.get),
                   key="closed_countries", on_change=countries_changed,
                   format_func=country_names.get, placeholder="Type a country")
    closed_countries = st.session_state["closed_countries"]
    closed = tuple(sorted(airports.loc[airports["country"].isin(closed_countries),
                                       "iata"]))
    if not closed:
        st.info("Pick a scenario or a country.")
        return

    impact = closure_impact(closed)
    G = get_graph()

    # --- verdict + three compact number rows ---
    passenger_share = impact["passengers"] / routes["passengers"].sum()
    open_airports = len(airports) - len(closed)
    cut_share = impact["lost_main"] / open_airports
    st.markdown(f"**{headline(passenger_share, cut_share)}**")

    domestic = " (incl. domestic)" if impact["has_domestic"] else ""
    rows = [
        (f"{100 * passenger_share:.0f}%",
         f"of the world's air passengers are on cancelled flights{domestic}",
         passenger_share, charts.CLOSED_COUNTRY),
        (f"{impact['lost_main']:,}",
         "airports outside the closed countries lose all connections",
         cut_share, charts.FOCAL),
    ]
    if origin in closed:
        rows.append(("–", f"{name} itself is closed", 1, charts.CLOSED_COUNTRY))
    else:
        # Open airports still reachable from the origin, but with more flights
        # than before (airports cut off completely are in the row above).
        before = flights_from(G, origin)
        after = flights_from(get_closed_graph(closed), origin)
        reachable = [code for code in after if code != origin]
        longer = [code for code in reachable if after[code] > before[code]]
        if longer:
            label = f"open airports now need an extra flight from {name}"
        else:
            label = f"no open airport needs an extra flight from {name}"
        rows.append((f"{len(longer):,}", label,
                     len(longer) / len(reachable), charts.CLOSED_COUNTRY))
    st.plotly_chart(charts.stat_rows(rows), width="stretch",
                    config=charts.STATIC_MAP_CONFIG)

    # --- map (60%) and hardest-hit countries (40%) side by side ---
    losses = country_losses(routes, airports, closed_countries)
    closed_df = (airports[airports["country"].isin(closed_countries)]
                 .drop_duplicates("country")[["country_iso3", "country_name"]])
    hardest = losses.nlargest(3, "share_lost")["country"]
    view = charts.fit_view([
        airports[airports["country"].isin(closed_countries)],
        airports[airports["country"].isin(hardest)],
    ])
    first = losses.nlargest(1, "share_lost").iloc[0]

    map_col, bar_col = st.columns([3, 2])
    with map_col:
        st.plotly_chart(charts.loss_map(losses, closed_df, view),
                        width="stretch", config=charts.STATIC_MAP_CONFIG)
        st.caption("Harm spreads to neighbours and dependent territories. "
                   "Dark grey: closed. Colour: share of each country's departing "
                   "passengers whose flight went to a closed country.")
    with bar_col:
        st.markdown(f"**{first['country_name']} loses "
                    f"{100 * first['share_lost']:.0f}% of its departing "
                    "passengers' flights**")
        st.plotly_chart(charts.losses_bar(losses), width="stretch",
                        config=charts.STATIC_MAP_CONFIG)
        insight = losses_insight(losses, closed_countries, airports)
        if insight:
            st.write(insight)


def section_experiment(curves):
    st.header("4 · Break the hubs", anchor="break-the-hubs")

    collapse_pct = collapse_point(curves)
    at_collapse = curves[curves["pct_closed"] == collapse_pct].iloc[0]
    # The slider moves in whole %: describe the drop with the two whole
    # steps around it (e.g. 13% -> 14%), so the text matches the tiles.
    step_before, step_after = whole_steps_around(collapse_pct)
    hubs_before = curves.loc[curves["pct_closed"] == step_before, "hubs"].iloc[0]
    hubs_after = curves.loc[curves["pct_closed"] == step_after, "hubs"].iloc[0]

    # Number of airports closed at the collapse (the experiment runs on the
    # main network, so its size is 100%).
    n_collapse = round(collapse_pct / 100 * main_network_size())
    st.subheader("Random closures barely hurt. Closing the biggest hubs everywhere "
                 f"breaks the network once about {collapse_pct:.0f}% of airports "
                 f"({n_collapse:,}) are closed.")
    st.write(
        "We closed airports step by step in three ways: at random, biggest "
        "hubs first (the \"Destinations\" ranking from section 2), and best "
        "bridges first (the \"Bridges\" ranking). The main network is the "
        "largest group of airports that can still reach each other. "
        "Random failures degrade the "
        "network slowly: after closing "
        f"{collapse_pct:.0f}% of airports at random, {at_collapse['random_mean']:.0f}% "
        "are still connected. Closing bridges hurts first, closing hubs causes "
        f"the collapse. Between {step_before}% and {step_after}% of airports "
        f"closed, the main network collapses from {hubs_before:.0f}% to "
        f"{hubs_after:.0f}% of airports."
    )

    pct = st.slider("Close this share of airports (%)", 0, 20,
                    int(collapse_pct), step=1)
    row = curves[curves["pct_closed"] == pct].iloc[0]

    chart_col, tiles_col = st.columns([3, 1])
    with chart_col:
        st.plotly_chart(charts.experiment_chart(curves, pct, collapse_pct),
                        width="stretch", config=charts.PLOTLY_CONFIG)
        st.caption("Random: mean of 10 runs, band = min–max.")
    with tiles_col:
        st.metric("Random · grey line and band", f"{row['random_mean']:.0f}%")
        st.metric("Hubs first · thick orange line", f"{row['hubs']:.0f}%")
        st.metric("Bridges first · dashed blue line", f"{row['bridges']:.0f}%")
        st.caption(f"Airports still in the main network after closing {pct}%.")

    # --- two small maps, in step with the slider (precomputed states) ---
    states = get_robustness_states()
    n_closed = round(pct / 100 * main_network_size())
    random_col, hubs_col = st.columns(2)
    for col, strategy, title in [(random_col, "random", "Random closures"),
                                 (hubs_col, "hubs", "Hubs first")]:
        state = states[(states["strategy"] == strategy) & (states["pct"] == pct)]
        connected = int(state["in_main"].sum())
        with col:
            st.markdown(f"**{title}:** {connected:,} airports still connected")
            # key: at 0% both maps are identical, and Streamlit needs a
            # unique id for each chart.
            st.plotly_chart(charts.network_state_map(state), width="stretch",
                            config=charts.STATIC_MAP_CONFIG,
                            key=f"state_map_{strategy}")

    # Where does the hubs-first main network survive at this step? Mention the
    # Americas only when it is true for the slider's current value.
    hubs_main = states[(states["strategy"] == "hubs") & (states["pct"] == pct)
                       & (states["in_main"] == 1)]
    americas = hubs_main["continent"].isin(["NA", "SA"]).mean()
    where = (" After closing the biggest hubs, the main network survives mostly "
             "in the Americas." if pct > 0 and americas >= 0.75 else "")
    st.caption(f"{n_closed:,} airports closed (not shown). Blue: in the main network. "
               "Grey: open but cut off from it. Random map: one fixed run (seed 0)."
               + where)

    st.info("This is a known property of \"scale-free\" networks: robust to "
            "random failures, fragile to targeted attacks.")


def section_takeaways(curves):
    st.header("5 · What we learned")
    st.subheader("The sky is robust to accidents, but fragile when its hubs "
                 "are targeted.")
    in_ten = round(10 * share_within_three("FCO"))        # computed, not typed
    st.markdown(
        f"1. **Small world:** from Rome, {in_ten} in 10 airports are within "
        "three flights.\n"
        "2. **Redundancy:** hubs make the world small, and there are many of "
        "them. When a country or region closes, others take over, but "
        "passengers pay the price, especially in small, dependent places.\n"
        "3. **Fragility:** random closures cost little; closing the biggest "
        "hubs everywhere at once breaks the network apart. What matters is "
        "*which* airports close, not *where*."
    )
    # Share of airports with 100+ destinations (174 of 3,797 = 4.6%), rounded
    # UP for "fewer than": 4.6% -> "fewer than 5%".
    _, airports = get_data()
    hub_share = (get_hub_metrics()["degree"] >= 100).sum() / len(airports)
    st.write("Hub concentration is efficient, but it puts global connectivity "
             f"in the hands of fewer than {math.ceil(100 * hub_share)}% of airports.")


def section_limitations():
    st.header("6 · Limitations, method & sources")
    with st.expander("Read the details"):
        st.markdown(
            "**Limitations**\n"
            "- 2019 data (before COVID and the 2022 closures): scenarios are hypothetical.\n"
            "- Overflights are not modelled: \"closing\" a country means no take-offs "
            "or landings there; detours around it are not counted.\n"
            "- Passengers are per flight segment, not origin-to-destination trips; "
            "transfers cannot be separated.\n"
            "- Part of the routes are model estimates; accuracy is better at "
            "country/continent level.\n"
            "- Routes with fewer than 1,000 seats per year are removed (−40% of routes, "
            "−0.15% of seats, −610 small airports, mostly in North America): "
            "mostly one-off charter, ferry and private flights.\n"
            "- Nodes are airports, not cities (London has several); Istanbul appears with "
            "two codes (IST and ISL) in 2019.\n"
            "- 41 airports in 15 small local networks (island hoppers, secondary city "
            "airports such as Kinshasa N'dolo) have no air link to the main network "
            "in the data.\n"
            "- The \"2010 ash cloud\" preset is an approximation, not the exact closure map.\n\n"
            "**Who is missing?** Small and private aviation and cargo are not included; "
            "regions with sparse open data may be under-represented.\n\n"
            "**Method.** Airports are nodes and routes are undirected edges. Metrics "
            "(degree, PageRank, betweenness) are computed with NetworkX. The random "
            "baseline is an Erdős–Rényi graph with the same number of nodes and edges. "
            "Robustness = size of the largest connected component after removing airports. "
            "\"Hubs first\" and \"Bridges first\" close airports in a fixed order "
            "(degree and exact betweenness on the intact network, sorted once, "
            "not recomputed after each closure). The average number of flights is estimated from 300 random starting airports. "
            "Routes (\"Find your route\") have the fewest flights; among equally short "
            "routes, the one with the most seats is shown. Ulaanbaatar appears under two "
            "codes in the data (UBN for domestic, ULN for international flights); they "
            "are merged into ULN."
        )

    st.markdown("#### Sources")
    st.markdown(
        "- **Flights and passengers:** AeroSCOPE global aviation traffic dataset, "
        "2019 ([Zenodo 10125899](https://zenodo.org/records/10125899)). "
        "Paper: Salgas et al. (2024), Journal of Open Aviation Science, "
        "[doi.org/10.59490/joas.2024.7365](https://doi.org/10.59490/joas.2024.7365).\n"
        "- **Airport, city and country names:** "
        "[OurAirports](https://ourairports.com/data/) (public domain).\n"
        "- **Country codes (ISO 3166):** pycountry.\n"
        "- **Map outlines:** Plotly world TopoJSON (UN geodata), served locally.\n"
        "- **Tools:** Python, pandas, NetworkX, Plotly and Streamlit. "
        "Network analysis: own calculations."
    )


# ----------------------------------------------------------------- page ----
routes, airports = get_data()
curves = get_robustness()

hero(routes, airports)
st.divider()
section_rome(routes, airports)
st.divider()
section_hubs()
st.divider()
section_close(routes, airports)
st.divider()
section_experiment(curves)
st.divider()
section_takeaways(curves)
st.divider()
section_limitations()
