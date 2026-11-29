"""How fragile is the sky? - an explorable explanation of the air network.

Run:  streamlit run app.py
Needs the files created by prepare_data.py and precompute_robustness.py.

Structure: network.py computes, charts.py draws, this file builds the page.
"""
import pandas as pd
import streamlit as st

import charts
from network import (average_flights, build_graph, close_airports, flights_from,
                     largest_component, load_data, pairs_cut_off,
                     passengers_cancelled, sample_sources, shortest_route)

st.set_page_config(page_title="How fragile is the sky?", layout="wide")

# Popular airports shown at the top of the airport lists.
POPULAR = ["FCO", "LHR", "CDG", "FRA", "DXB", "JFK", "ATL", "PEK", "SIN", "SYD"]

# Readable names where the city name in the data is odd or misleading.
NAME_FIXES = {
    "FRA": "Frankfurt",
    "FAE": "Faroe Islands",      # data: "Vágar"
    "IPC": "Easter Island",      # data: "Isla De Pascua"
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
def get_sources():
    """Fixed sample of 300 starting airports for the average number of
    flights; the same sample is used before and after closures."""
    return sample_sources(get_graph())


@st.cache_data
def get_average_flights():
    return average_flights(get_graph(), get_sources())


@st.cache_data
def closure_impact(closed):
    """Network-wide effect of closing the airports in `closed` (a tuple).

    Cached: each scenario takes ~3 s the first time, then it is instant.
    """
    routes, airports = get_data()
    G = get_graph()
    H = close_airports(G, closed)
    total = len(airports)
    main_before = set(largest_component(G))
    main_after = set(largest_component(H))
    return {
        "main_share": 100 * len(main_after) / total,
        # open airports that were in the main network and are not any more
        "lost_main": len(main_before - main_after - set(closed)),
        "pairs_cut": pairs_cut_off(G, H, closed),
        "passengers": passengers_cancelled(routes, closed),
        "avg_flights": average_flights(H, get_sources()),
    }


@st.cache_data
def get_robustness():
    return pd.read_csv("data/robustness.csv")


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


def placeholder(what):
    """Grey box for sections that are not built yet."""
    st.info(f"Coming soon: {what}")


# ------------------------------------------------------------- sections ----
def hero(routes, airports):
    st.title("How fragile is the sky?")
    st.markdown("*What happens to the world's air network when countries "
                "close their skies, seen from Rome.*")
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
    c3.metric("Passenger segments (2019)", f"{passengers_bn:.1f} bn")
    st.caption(charts.SOURCE)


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
    st.header("1 · The world from Rome")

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
                   "flights, busiest option. " + note + charts.SOURCE)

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


def section_hubs():
    st.header("2 · A few giants hold the network together")
    st.subheader("Most airports have a handful of routes; "
                 "a few hubs have hundreds.")
    placeholder("degree distribution (real vs random) and top-10 hubs "
                "by destinations, passengers or bridges.")


# Preset scenarios for section 3 (ISO country codes).
PRESETS = {
    "Gulf hubs": ["AE", "QA"],
    # Approximation of the countries whose airspace closed in April 2010.
    "2010 ash cloud": ["GB", "IE", "NO", "SE", "FI", "DK", "DE", "NL", "BE", "PL"],
    "United States": ["US"],
}


def apply_preset(countries):
    """Button callback: switch to country mode and select these countries.

    Streamlit runs callbacks BEFORE redrawing the page, so the radio and
    the multiselect below already show the new values.
    """
    st.session_state["close_mode"] = "Countries"
    st.session_state["closed_countries"] = countries
    st.session_state["closed_airports"] = []


def millions(x):
    """172_100_000 -> "172 million"; 450_000 -> "0.5 million"."""
    return f"{x / 1e6:,.0f} million" if x >= 1e6 else f"{x / 1e6:.1f} million"


def airports_word(n):
    """1 -> "1 airport", 5 -> "5 airports"."""
    return f"{n:,} airport" + ("" if n == 1 else "s")


def join_names(names, limit=4):
    """["A", "B", "C"] -> "A, B and C"; long lists are shortened."""
    if len(names) > limit:
        return ", ".join(names[:limit - 1]) + f" and {len(names) - limit + 1} more"
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


@st.cache_resource(max_entries=10)
def get_closed_graph(closed):
    """Network without the closed airports (kept for the last 10 scenarios)."""
    return close_airports(get_graph(), closed)


def closure_controls(airports):
    """Presets, Countries/Airports switch and the list of what to close.

    Returns (closed airport codes as a sorted tuple, readable names).
    """
    preset_cols = st.columns(len(PRESETS) + 1)
    for col, (label, codes) in zip(preset_cols, PRESETS.items()):
        col.button(label, on_click=apply_preset, args=(codes,), width="stretch")
    preset_cols[-1].button("Reset", on_click=apply_preset, args=([],),
                           width="stretch")

    mode_col, pick_col = st.columns([1, 3])
    with mode_col:
        mode = st.radio("Close", ["Countries", "Airports"], key="close_mode",
                        horizontal=True)
    with pick_col:
        if mode == "Countries":
            country_names = dict(zip(airports["country"], airports["country_name"]))
            options = sorted(country_names, key=country_names.get)
            picked = st.multiselect("Countries to close", options,
                                    key="closed_countries",
                                    format_func=country_names.get,
                                    placeholder="Type a country")
            closed = airports.loc[airports["country"].isin(picked), "iata"]
            names = [country_names[c] for c in picked]
        else:
            picked = st.multiselect("Airports to close", airport_options(airports),
                                    key="closed_airports",
                                    format_func=airport_label,
                                    placeholder="Type a city, code or country")
            closed = picked
            names = [f"{place_name(c)} ({c})" for c in picked]
    return tuple(sorted(set(closed))), names


def closure_status(code, closed, before, after):
    """What happened to the trip from the origin to this airport."""
    if code in closed:
        return "Closed"
    if code in before and code not in after:
        return "Cut off"
    if code in after and after[code] > before[code]:
        return "Longer trip"
    return "Unchanged"


def section_close(airports):
    st.header("3 · Close a sky")
    st.subheader("Close a country's airspace and see who gets cut off.")

    origin = st.session_state.get("origin", "FCO")       # chosen in section 1
    destination = st.session_state.get("destination")
    name = place_name(origin)
    st.write(
        "Choose one or more countries (or single airports) to close. All "
        f"flights to and from them disappear. The map shows how the trip "
        f"from {name} changes."
    )

    with st.container(border=True):
        closed, closed_names = closure_controls(airports)

        # --- network-wide numbers, compared with "nothing closed" ---
        base = closure_impact(())
        with st.spinner("Recomputing the network…"):
            impact = closure_impact(closed)
        changed = len(closed) > 0
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Airports still in the main network",
                  f"{impact['main_share']:.1f}%",
                  f"{impact['main_share'] - base['main_share']:+.1f} pp"
                  if changed else None)
        m2.metric("Airport pairs cut off", f"{impact['pairs_cut']:,}")
        m3.metric("Passengers on cancelled flights (2019)",
                  millions(impact["passengers"]) if changed else "0")
        # More flights is worse: "inverse" shows an increase in red.
        m4.metric("Avg. flights between airports", f"{impact['avg_flights']:.2f}",
                  f"{impact['avg_flights'] - base['avg_flights']:+.2f}"
                  if changed else None, delta_color="inverse")

        if not changed:
            st.info("Try a preset above, or pick a country.")

        # --- what changes for trips from the origin ---
        G = get_graph()
        H = get_closed_graph(closed)
        origin_closed = origin in closed
        before = flights_from(G, origin)
        after = {} if origin_closed else flights_from(H, origin)

        df = airports[airports["iata"] != origin].copy()
        if origin_closed:
            # Every trip from a closed airport is "cut off": not informative.
            df["status"] = ["Closed" if c in closed else "Unchanged" for c in df["iata"]]
        else:
            df["status"] = [closure_status(c, closed, before, after) for c in df["iata"]]
        df["hover"] = (
            "<b>" + df["iata"] + " · " + df["name"] + "</b><br>"
            + df["city"] + ", " + df["country_name"] + "<br>Flights from " + name + ": "
            + [f"{before.get(c, '–')} → "
               + ("closed" if c in closed else str(after.get(c, "cut off")))
               for c in df["iata"]]
        )

        # The route chosen in section 1, after the closures.
        route_after = None
        if destination and destination != origin and not origin_closed \
                and destination not in closed:
            route_after = shortest_route(H, origin, destination)

        origin_row = airports[airports["iata"] == origin].iloc[0]
        st.plotly_chart(
            charts.closure_map(df, origin_row, f"{name} ({origin})", name,
                               route_table(route_after, airports)
                               if route_after else None),
            width="stretch", config=charts.PLOTLY_CONFIG)

        # --- automatic text built from the numbers ---
        if origin_closed:
            st.warning(f"{name} itself is closed. Choose another airport in "
                       "section 1 to see trips from there.")
        if changed:
            longer = int((df["status"] == "Longer trip").sum())
            cut = int((df["status"] == "Cut off").sum())
            lost = impact["lost_main"]
            text = (f"Closing **{join_names(closed_names)}** cancels flights carrying "
                    f"**{millions(impact['passengers'])}** passengers a year. "
                    f"**{airports_word(lost)}** "
                    f"{'loses' if lost == 1 else 'lose'} every connection "
                    "to the main network")
            if not origin_closed:
                text += (f", and from **{name}** the trip gets longer to "
                         f"**{airports_word(longer)}**")
                if cut:
                    text += f" while **{cut:,}** cannot be reached at all"
            st.markdown(text + ".")

        if destination and destination != origin and changed and not origin_closed:
            target = f"{place_name(destination)} ({destination})"
            was = describe_route(shortest_route(G, origin, destination), airports)
            if destination in closed:
                now = "the destination is closed"
            elif route_after:
                now = describe_route(route_after, airports)
            else:
                now = "no connection any more"
            if now == was:
                st.markdown(f"Your route {name} → {target}: unchanged, **{was}**.")
            else:
                st.markdown(f"Your route {name} → {target}: before **{was}**; "
                            f"now **{now}**.")

        st.caption("Pairs cut off: pairs of open airports that were connected "
                   "before and are not after. " + charts.SOURCE)


def section_experiment(curves):
    st.header("4 · Accidents vs attacks")

    collapse_pct = collapse_point(curves)
    at_collapse = curves[curves["pct_closed"] == collapse_pct].iloc[0]
    before = curves[curves["pct_closed"] < collapse_pct].iloc[-1]

    st.subheader("Random closures barely hurt. Closing the biggest hubs breaks "
                 f"the network once about {collapse_pct:.0f}% of airports are closed.")
    st.write(
        "We closed airports step by step in three ways: at random, biggest "
        "hubs first, and best \"bridges\" first. Random failures degrade the "
        "network slowly: after closing "
        f"{collapse_pct:.0f}% of airports at random, {at_collapse['random_mean']:.0f}% "
        "are still connected. Closing bridges hurts first, closing hubs causes "
        f"the collapse: at about {collapse_pct:.0f}% closed, the main network "
        f"shrinks from {before['hubs']:.0f}% to {at_collapse['hubs']:.0f}% of "
        "airports in a single step."
    )

    pct = st.slider("Close this share of airports (%)", 0, 20,
                    int(collapse_pct), step=1)
    row = curves[curves["pct_closed"] == pct].iloc[0]

    chart_col, tiles_col = st.columns([3, 1])
    with chart_col:
        st.plotly_chart(charts.experiment_chart(curves, pct, collapse_pct),
                        width="stretch", config=charts.PLOTLY_CONFIG)
        st.caption(charts.SOURCE + " Random: mean of 10 runs, band = min–max.")
    with tiles_col:
        st.metric("Random · grey line and band", f"{row['random_mean']:.0f}%")
        st.metric("Hubs first · thick orange line", f"{row['hubs']:.0f}%")
        st.metric("Bridges first · dashed blue line", f"{row['bridges']:.0f}%")
        st.caption(f"Airports still in the main network after closing {pct}%.")

    st.info("This is a known property of \"scale-free\" networks: robust to "
            "random failures, fragile to targeted attacks.")


def section_takeaways(curves):
    st.header("5 · What we learned")
    st.subheader("The sky is robust to accidents and fragile to targeted closures.")
    st.markdown(
        "1. **Small world:** from Rome, almost any airport is 1–3 flights away.\n"
        "2. **Hubs and bridges:** a few airports (Frankfurt, Dubai, Atlanta, "
        "and small but strategic ones like Anchorage) hold the network together.\n"
        "3. **Fragility:** random closures cost little; closing the right "
        f"{collapse_point(curves):.0f}% of airports breaks the network apart. "
        "What matters is *which* sky "
        "closes, not how many."
    )
    st.write("Hub concentration is efficient, but it puts global connectivity "
             "in the hands of a few places.")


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
            "- Nodes are airports, not cities (London has 5); Istanbul appears with "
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
            "The average number of flights is estimated from 300 random starting airports. "
            "Routes (\"Find your route\") have the fewest flights; among equally short "
            "routes, the one with the most seats is shown. Ulaanbaatar appears under two "
            "codes in the data (UBN for domestic, ULN for international flights); they "
            "are merged into ULN.\n\n"
            "**Sources.** AeroSCOPE dataset (Zenodo 10125899); Salgas et al. 2024, "
            "[doi.org/10.59490/joas.2024.7365](https://doi.org/10.59490/joas.2024.7365). "
            "Airport and city names: [OurAirports](https://ourairports.com/data/) "
            "(public domain). Built with Python, pandas, NetworkX, Plotly and Streamlit."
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
section_close(airports)
st.divider()
section_experiment(curves)
st.divider()
section_takeaways(curves)
st.divider()
section_limitations()
