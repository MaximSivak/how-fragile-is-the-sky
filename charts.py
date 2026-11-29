"""Colours and Plotly figures for the app (one function per chart)."""
import plotly.graph_objects as go

# ---------------------------------------------------------------- style ----
TEXT = "#1F2933"
TEXT_SECONDARY = "#6B7280"
CONTEXT = "#CBD2D9"     # unimportant data, random baseline
FOCAL = "#E8590C"       # the one thing the reader should look at
ACCENT = "#1C7ED6"      # secondary accent: bridges / real network / routes
CLOSED = "#212529"      # closed or unreachable airports
GRID = "#EEF0F2"

# Sequential scale "flights needed": closer = darker = better connected.
FLIGHT_GROUPS = ["1", "2", "3", "4+"]
FLIGHT_COLORS = {"1": "#08306B", "2": "#2171B5", "3": "#6BAED6", "4+": "#C6DBEF"}
FLIGHT_LABELS = {"1": "1 flight (direct)", "2": "2 flights",
                 "3": "3 flights", "4+": "4+ flights"}

SOURCE = ("Source: AeroSCOPE 2019 (Salgas et al., 2024); airport names: "
          "OurAirports. Network analysis: own calculations.")

# Passed to st.plotly_chart:
# - displayModeBar: hide the Plotly toolbar (zoom, save, ...);
# - topojsonURL: load the map outlines (land, borders) from our own folder
#   static/topojson/ instead of the internet, so maps work offline.
#   Streamlit serves ./static at app/static/ (see .streamlit/config.toml).
PLOTLY_CONFIG = {"displayModeBar": False, "topojsonURL": "app/static/topojson/"}


def flight_group(n):
    """1, 2, 3 -> "1", "2", "3"; 4 or more -> "4+"."""
    return str(n) if n <= 3 else "4+"


def group_rank(group):
    """"1" -> 1, "2" -> 2, "3" -> 3, "4+" -> 4."""
    return FLIGHT_GROUPS.index(group) + 1


# ------------------------------------------------------------------ map ----
LAND = "#E6E9EC"
OCEAN = "#E8F1F8"
BORDERS = "#FFFFFF"     # thin white country borders
FAR = "#B8C0C8"         # airports further than N flights (darker than land,
                        # otherwise they disappear on it)
FADED_ROUTE = "#9EC5E8"
MAP_RESOLUTION = 50     # 50 = detailed coastlines (islands), 110 = coarse

# Dot size: area proportional to the number of direct destinations.
MIN_DOT, MAX_DOT = 3, 14

# A thick white text-shadow works as a "background" behind map labels
# (Plotly has no real background box for text on geographic maps).
HALO = ", ".join(["0 0 2px white"] * 8)

# Map regions: visible latitude and longitude ranges.
REGIONS = {
    "World": dict(lat=[-60, 80], lon=[-180, 180]),
    "Europe": dict(lat=[28, 71], lon=[-25, 45]),
    "Americas": dict(lat=[-56, 72], lon=[-170, -30]),
    "Asia": dict(lat=[-11, 60], lon=[60, 150]),
    "Africa & Middle East": dict(lat=[-36, 42], lon=[-20, 65]),
    "Oceania": dict(lat=[-48, 5], lon=[105, 180]),
}


def dot_sizes(degree, max_degree):
    """Marker diameter in px. Area ~ degree, so diameter ~ sqrt(degree)."""
    return MIN_DOT + (MAX_DOT - MIN_DOT) * (degree / max_degree) ** 0.5


def base_map(region="World", height=680):
    """Empty map with the project style, showing one region."""
    fig = go.Figure()
    view = REGIONS[region]
    fig.update_geos(projection_type="natural earth", resolution=MAP_RESOLUTION,
                    showframe=False, showland=True, landcolor=LAND,
                    showocean=True, oceancolor=OCEAN,
                    showcountries=True, countrycolor=BORDERS, countrywidth=0.6,
                    showcoastlines=False, showlakes=False,
                    lataxis_range=view["lat"], lonaxis_range=view["lon"])
    fig.update_layout(
        height=height, margin=dict(l=0, r=0, t=30, b=0),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0,
                    font=dict(color=TEXT)),
        font=dict(color=TEXT),
    )
    return fig


def add_route(fig, route):
    """Draw a route on a map: thick orange line, dots and labels at stops.

    route: DataFrame (lat, lon, label) of the airports on the route, in order.
    The first stop (the origin) gets no label: it has its own.
    Reusable: section 3 draws routes the same way.
    """
    fig.add_trace(go.Scattergeo(
        lon=route["lon"], lat=route["lat"], mode="lines+markers",
        line=dict(width=3, color=FOCAL),
        marker=dict(size=9, color=FOCAL, line=dict(width=2, color="white")),
        hoverinfo="skip", showlegend=False,
    ))
    stops = route.iloc[1:]
    # Alternate the text position, so that labels of nearby stops
    # (e.g. two European hubs) do not overlap.
    positions = ["top right", "bottom right", "top left", "bottom left"]
    fig.add_trace(go.Scattergeo(
        lon=stops["lon"], lat=stops["lat"], mode="text", text=stops["label"],
        textposition=[positions[i % 4] for i in range(len(stops))],
        hoverinfo="skip", showlegend=False,
        textfont=dict(color=FOCAL, size=13, weight="bold", shadow=HALO),
    ))


def crosses_date_line(route):
    """True if a flight of the route crosses the 180° meridian.

    Between two stops the shorter way round the globe is flown; if their
    longitudes differ by more than 180°, that way crosses the date line.
    """
    lons = list(route["lon"])
    return any(abs(b - a) > 180 for a, b in zip(lons, lons[1:]))


def center_on_pacific(fig, route):
    """Turn the world map so that a route over the date line is not cut.

    The map is rotated to the middle of the route's longitudes (counted
    0-360°, so that e.g. 170° and -170° average to 180°, not 0°).
    """
    lons = route["lon"] % 360
    center = (lons.min() + lons.max()) / 2
    fig.update_geos(projection_rotation_lon=center,
                    lonaxis_range=[center - 180, center + 180])


def add_origin(fig, origin, label, size, region="World"):
    """Orange circle for the origin and its label, moved down-left (often
    sea) with a thin leader line so that it does not cover nearby dots."""
    fig.add_trace(go.Scattergeo(
        lon=[origin["lon"]], lat=[origin["lat"]], mode="markers",
        marker=dict(size=size, color=FOCAL, line=dict(width=2, color="white")),
        hovertemplate=f"{label}<extra></extra>", showlegend=False,
    ))
    # Offset = small share of the visible area, so that the label stays
    # close to the dot when the map is zoomed in on a region.
    view = REGIONS[region]
    offset_lon = 0.017 * (view["lon"][1] - view["lon"][0])   # World: ~6°
    offset_lat = 0.043 * (view["lat"][1] - view["lat"][0])   # World: ~6°
    lon_l, lat_l = origin["lon"] - offset_lon, origin["lat"] - offset_lat
    fig.add_trace(go.Scattergeo(
        lon=[origin["lon"], lon_l], lat=[origin["lat"], lat_l],
        mode="lines", line=dict(width=1, color=TEXT), hoverinfo="skip",
        showlegend=False,
    ))
    fig.add_trace(go.Scattergeo(
        lon=[lon_l], lat=[lat_l], mode="text", text=[label],
        textposition="bottom left", hoverinfo="skip", showlegend=False,
        textfont=dict(color=TEXT, size=14, weight="bold", shadow=HALO),
    ))


# ------------------------------------------------- section 1: from Rome ----
def origin_map(airports, origin, label, within, hubs, region="World", route=None):
    """Map: airports reachable from origin within N flights.

    airports: DataFrame with lat, lon, degree, hover and a column "group"
              ("1", "2", "3", "4+" or "unreachable"); origin excluded.
    origin:   row (Series) of the origin airport (with lat, lon, degree).
    label:    text written on the map, e.g. "Rome (FCO)".
    within:   chosen N: "1", "2", "3" or "4+".
    hubs:     DataFrame (lat, lon, name) of hubs to label on the map.
    region:   key of REGIONS (which part of the world to show).
    route:    optional DataFrame for add_route (the "Find your route" path).
    """
    n = group_rank(within)
    max_degree = max(airports["degree"].max(), origin["degree"])
    # Big dots first, so that small airports are not hidden under hubs.
    airports = airports.sort_values("degree", ascending=False)
    reachable = airports[airports["group"] != "unreachable"]
    is_near = reachable["group"].map(group_rank) <= n
    fig = base_map(region)

    def add_dots(part, name, color, rank):
        fig.add_trace(go.Scattergeo(
            lon=part["lon"], lat=part["lat"], mode="markers",
            name=f"{name} ({len(part):,})", legendrank=rank,
            marker=dict(size=dot_sizes(part["degree"], max_degree),
                        color=color, opacity=0.75,
                        line=dict(width=0.3, color="white")),
            text=part["hover"], hovertemplate="%{text}<extra></extra>",
        ))

    # 1. Airports further than N flights: grey, at the bottom.
    far = reachable[~is_near]
    if len(far):
        add_dots(far, "Further away", FAR, 10)

    # 2. Direct routes: clear when N = 1, faded context when N >= 2.
    direct = reachable[reachable["group"] == "1"]
    lons, lats = [], []
    for row in direct.itertuples():
        lons += [origin["lon"], row.lon, None]   # None = break the line
        lats += [origin["lat"], row.lat, None]
    fig.add_trace(go.Scattergeo(
        lon=lons, lat=lats, mode="lines", hoverinfo="skip", showlegend=False,
        line=dict(width=0.7, color=ACCENT if n == 1 else FADED_ROUTE),
        opacity=0.3 if n == 1 else 0.15,
    ))

    # 3. Airports within N flights: blue scale, far groups first so that the
    #    close (dark) ones are drawn on top.
    for group in reversed(FLIGHT_GROUPS[:n]):
        add_dots(reachable[reachable["group"] == group],
                 FLIGHT_LABELS[group], FLIGHT_COLORS[group], group_rank(group))

    # 4. Unreachable: empty circle, so it is not shown by colour alone.
    part = airports[airports["group"] == "unreachable"]
    if len(part):
        fig.add_trace(go.Scattergeo(
            lon=part["lon"], lat=part["lat"], mode="markers",
            name=f"Unreachable ({len(part):,})", legendrank=11,
            marker=dict(size=5, symbol="circle-open", color=CLOSED),
            text=part["hover"], hovertemplate="%{text}<extra></extra>",
        ))

    # 5. Labels of the big hubs: small text above the dot.
    fig.add_trace(go.Scattergeo(
        lon=hubs["lon"], lat=hubs["lat"], mode="text", text=hubs["name"],
        textposition="top center", hoverinfo="skip", showlegend=False,
        textfont=dict(color=TEXT, size=12, shadow=HALO),
    ))

    # 6. The chosen route, then the origin on top of everything.
    if route is not None:
        add_route(fig, route)
        if region == "World" and crosses_date_line(route):
            center_on_pacific(fig, route)
    add_origin(fig, origin, label,
               size=max(13, dot_sizes(origin["degree"], max_degree) + 2),
               region=region)
    return fig


def flights_bar(counts, total, within):
    """Cumulative bars: airports reachable within 1, 2, 3, 4+ flights.

    counts: dict {"1": n, "2": n, "3": n, "4+": n} (airports per group)
    total:  number of airports in the world (except the origin)
    within: chosen N; its bar is highlighted, the others are grey.
    """
    labels, values = [], []
    running = 0
    for g in FLIGHT_GROUPS:
        running += counts[g]          # cumulative: within 2 = 1 + 2 flights
        labels.append("Within 1 flight" if g == "1" else f"Within {g} flights")
        values.append(running)
    colors = [ACCENT if g == within else CONTEXT for g in FLIGHT_GROUPS]

    # Plotly draws horizontal bars bottom-up: reverse to put "1" on top.
    fig = go.Figure(go.Bar(
        x=values[::-1], y=labels[::-1], orientation="h",
        marker_color=colors[::-1],
        text=[f"{v:,} ({100 * v / total:.0f}%)" for v in values][::-1],
        textposition="outside", cliponaxis=False, hoverinfo="skip",
    ))
    fig.update_layout(
        template="simple_white", height=200,
        margin=dict(l=10, r=90, t=10, b=10),
        xaxis=dict(visible=False, range=[0, total]),   # full width = whole world
        yaxis=dict(showline=False, ticks=""),
        font=dict(color=TEXT),
    )
    return fig


# ---------------------------------------------- section 3: close a sky ----
# Status of each airport after the closures, seen from the origin.
# Order = drawing order (bottom to top) and legend order.
CLOSURE_STYLE = {
    "Unchanged": dict(color=FAR, size=4, symbol="circle"),
    "Longer trip": dict(color=FOCAL, size=7, symbol="circle"),
    "Cut off": dict(color=CLOSED, size=7, symbol="circle-open"),
    "Closed": dict(color=CLOSED, size=6, symbol="x-thin-open"),
}


def closure_map(airports, origin, label, origin_name, route=None):
    """Map: what closing airports changes for trips from the origin.

    airports: DataFrame with lat, lon, hover and a column "status"
              (a key of CLOSURE_STYLE); origin excluded.
    origin:   row (Series) of the origin airport.
    label:    text written on the map, e.g. "Rome (FCO)".
    origin_name: e.g. "Rome", used in the legend.
    route:    optional DataFrame for add_route (the new route after closures).
    """
    fig = base_map("World")
    legend_names = {
        "Unchanged": "Unchanged",
        "Longer trip": f"Longer trip from {origin_name}",
        "Cut off": f"Cut off from {origin_name}",
        "Closed": "Closed",
    }
    for rank, (status, style) in enumerate(CLOSURE_STYLE.items()):
        part = airports[airports["status"] == status]
        if len(part) == 0:
            continue
        fig.add_trace(go.Scattergeo(
            lon=part["lon"], lat=part["lat"], mode="markers",
            name=f"{legend_names[status]} ({len(part):,})", legendrank=rank,
            marker=dict(size=style["size"], color=style["color"],
                        symbol=style["symbol"], opacity=0.85,
                        line=dict(width=1.2, color=style["color"])
                        if "open" in style["symbol"] else
                        dict(width=0.3, color="white")),
            text=part["hover"], hovertemplate="%{text}<extra></extra>",
        ))
    if route is not None:
        add_route(fig, route)
        if crosses_date_line(route):
            center_on_pacific(fig, route)
    add_origin(fig, origin, label, size=13)
    return fig


# -------------------------------------------- section 4: the experiment ----
def experiment_chart(curves, pct, collapse_pct):
    """Line chart: % of airports closed -> % still in the main network."""
    x = curves["pct_closed"]
    fig = go.Figure()

    # Random: light band (min-max over 10 runs) + mean line.
    fig.add_trace(go.Scatter(x=x, y=curves["random_max"], mode="lines",
                             line=dict(width=0), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=curves["random_min"], mode="lines",
                             line=dict(width=0), fill="tonexty",
                             fillcolor="rgba(203,210,217,0.35)", hoverinfo="skip"))

    lines = [
        ("random_mean", "Random", CONTEXT, 2, "solid"),
        ("bridges", "Bridges first", ACCENT, 2, "dash"),
        ("hubs", "Hubs first", FOCAL, 3, "solid"),   # focal: drawn last, on top
    ]
    for column, name, color, width, dash in lines:
        fig.add_trace(go.Scatter(
            x=x, y=curves[column], mode="lines", name=name,
            line=dict(color=color, width=width, dash=dash),
            hovertemplate=f"{name}: %{{y:.0f}}% connected<extra></extra>",
        ))
        # Direct label at the right end of the line instead of a legend.
        label_color = TEXT_SECONDARY if color == CONTEXT else color
        fig.add_annotation(x=x.iloc[-1], y=curves[column].iloc[-1], text=name,
                           xanchor="left", xshift=6, showarrow=False,
                           font=dict(color=label_color))

    # Collapse annotation: text in the empty lower-left area, arrow to the
    # middle of the vertical drop of the hubs line.
    before = curves.loc[curves["pct_closed"] < collapse_pct, "hubs"].iloc[-1]
    after = curves.loc[curves["pct_closed"] == collapse_pct, "hubs"].iloc[0]
    fig.add_annotation(
        x=collapse_pct - 0.25, y=(before + after) / 2,
        ax=collapse_pct - 1.2, ay=20, axref="x", ayref="y",
        text=f"Hubs first: collapse at ~{collapse_pct:.0f}% closed",
        arrowcolor=FOCAL, arrowwidth=1.5, font=dict(color=FOCAL),
        xanchor="right",
    )

    # Vertical line at the slider value.
    fig.add_vline(x=pct, line=dict(color=TEXT_SECONDARY, width=1, dash="dot"))

    fig.update_layout(
        template="simple_white", showlegend=False, height=420,
        margin=dict(l=10, r=110, t=10, b=10), hovermode="x unified",
        xaxis=dict(title="Share of airports closed (%)", range=[0, 20]),
        yaxis=dict(title="Airports still in the main network (%)",
                   range=[0, 100], gridcolor=GRID, showgrid=True),
        font=dict(color=TEXT),
    )
    return fig
