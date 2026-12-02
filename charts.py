"""Colours and Plotly figures for the app (one function per chart)."""
import numpy as np
import plotly.graph_objects as go
from plotly.colors import sample_colorscale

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


def base_map(region="World", height=680, view=None):
    """Empty map with the project style.

    Shows one of the REGIONS, or `view` = dict(lat=[min, max], lon=[min, max])
    if given (used to zoom on the closed countries).
    """
    fig = go.Figure()
    view = view or REGIONS[region]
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


def add_route(fig, route, faded=False):
    """Draw a route on a map: thick orange line, dots and labels at stops.

    route: DataFrame (lat, lon, label) of the airports on the route, in order.
    The first stop (the origin) gets no label: it has its own.
    faded=True: thin grey dashed line without labels (the route "before").
    Reusable: sections 1 and 3 draw routes the same way.
    """
    if faded:
        fig.add_trace(go.Scattergeo(
            lon=route["lon"], lat=route["lat"], mode="lines+markers",
            line=dict(width=2, color=TEXT_SECONDARY, dash="dash"),
            marker=dict(size=6, color=TEXT_SECONDARY),
            hoverinfo="skip", showlegend=False,
        ))
        return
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
    # 600 px: with a ~1,200 px wide container the world map fills the height
    # (680 px left ~60 px of empty space above and below the map).
    fig = base_map(region, height=600)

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
    # Active bar in the same colour as the dots of that group on the map.
    # Inactive bars are very light, so that even the lightest blue ("4+") stands out.
    colors = [FLIGHT_COLORS[g] if g == within else "#E9ECEF" for g in FLIGHT_GROUPS]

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


# ------------------------------------------------- section 2: the hubs ----
SECTION2_HEIGHT = 380
RANDOM_SERIES = "#ADB5BD"


def degree_hover(degree, airports):
    """Hover text, e.g. "16 destinations: 44 airports", "356 ...: 1 airport"."""
    destinations = "1 destination" if degree == 1 else f"{degree} destinations"
    count = "1 airport" if airports == 1 else f"{airports:,} airports"
    return f"{destinations}: {count}"


def degree_chart(distribution, top_label, n_airports, focal_degree, focal_label):
    """Log-log scatter: number of airports with exactly k direct destinations.

    distribution: DataFrame (network "real"/"random", degree, share).
    top_label:    text for the real network's rightmost point, e.g.
                  "Frankfurt: 356".
    n_airports:   number of airports (the same in both networks): the saved
                  shares times n_airports give the numbers of airports.
    focal_degree, focal_label: the point highlighted in orange, the same
                  airport as the orange bar next to this chart (e.g. 254 and
                  "Atlanta: 254 destinations").
    On log axes Plotly places annotations in log10 units, hence np.log10.
    """
    distribution = distribution.assign(
        airports=(distribution["share"] * n_airports).round().astype(int))
    fig = go.Figure()
    series = [("random", RANDOM_SERIES, "Random network (same size)"),
              ("real", ACCENT, "Real network")]
    for network, color, name in series:
        part = distribution[distribution["network"] == network]
        fig.add_trace(go.Scatter(
            x=part["degree"], y=part["airports"], mode="markers", name=name,
            marker=dict(size=7, color=color, opacity=0.85,
                        line=dict(width=0.5, color="white")),
            text=[degree_hover(d, a) for d, a in zip(part["degree"], part["airports"])],
            hovertemplate=f"{name}<br>%{{text}}<extra></extra>",
        ))

    # Direct labels instead of a legend.
    real = distribution[distribution["network"] == "real"]
    random_ = distribution[distribution["network"] == "random"]
    peak = random_.loc[random_["airports"].idxmax()]
    fig.add_annotation(x=np.log10(peak["degree"]), y=np.log10(peak["airports"]),
                       text="Random network (same size)", showarrow=False,
                       xanchor="left", yanchor="bottom", xshift=8, yshift=4,
                       font=dict(color=TEXT_SECONDARY, size=12))
    fig.add_annotation(x=np.log10(2),
                       y=np.log10(real.loc[real["degree"] == 2, "airports"].iloc[0]),
                       text="Real network", showarrow=False, xanchor="left",
                       yanchor="bottom", xshift=6, yshift=6,
                       font=dict(color=ACCENT, size=12))

    # The airport with the most destinations is always labelled; in orange
    # only when it is also the highlighted airport.
    top = real.loc[real["degree"].idxmax()]
    top_is_focal = top["degree"] == focal_degree
    top_color = FOCAL if top_is_focal else TEXT_SECONDARY
    fig.add_annotation(x=np.log10(top["degree"]), y=np.log10(top["airports"]),
                       ax=-10, ay=-120, text=top_label, arrowcolor=top_color,
                       arrowwidth=1, font=dict(color=top_color, size=12))

    # Highlighted point: orange and a bit bigger, like the orange bar in the
    # chart next to this one.
    focal = real[real["degree"] == focal_degree].iloc[0]
    fig.add_trace(go.Scatter(
        x=[focal["degree"]], y=[focal["airports"]], mode="markers",
        marker=dict(size=10, color=FOCAL, line=dict(width=1, color="white")),
        text=[degree_hover(focal["degree"], focal["airports"])],
        hovertemplate="Real network<br>%{text}<extra></extra>",
    ))
    if not top_is_focal:
        # Label in an empty area: points far right (e.g. Atlanta, 254) get
        # it up-left, points in the middle (e.g. Anchorage, 54) up-right,
        # away from the dense cloud. The white halo keeps it readable.
        ax, ay = (-60, -95) if focal_degree > 150 else (60, -75)
        fig.add_annotation(x=np.log10(focal["degree"]), y=np.log10(focal["airports"]),
                           ax=ax, ay=ay, text=focal_label, arrowcolor=FOCAL,
                           arrowwidth=1, font=dict(color=FOCAL, size=12, shadow=HALO))

    fig.update_layout(
        template="simple_white", height=SECTION2_HEIGHT, showlegend=False,
        margin=dict(l=10, r=20, t=10, b=10), dragmode=False,
        # Explicit ticks: Plotly's default log ticks ("2, 5, 2, 5") are hard to read.
        xaxis=dict(type="log", title="Direct destinations per airport (log scale)",
                   tickvals=[1, 2, 5, 10, 20, 50, 100, 200, 500],
                   gridcolor=GRID, showgrid=True),
        yaxis=dict(type="log", title="Number of airports (log scale)",
                   tickvals=[1, 3, 10, 30, 100, 300, 1000],
                   ticktext=["1", "3", "10", "30", "100", "300", "1,000"],
                   gridcolor=GRID, showgrid=True),
        font=dict(color=TEXT),
    )
    return fig


HUBS_LABEL_PX = 130    # fixed room for the airport names on the left
HUBS_LABEL_CHARS = 21  # longer labels are shortened to fit in it


def short_label(text, limit=HUBS_LABEL_CHARS):
    """Shorten a bar label that would not fit in the fixed left margin."""
    return text if len(text) <= limit else text[:limit - 1] + "…"


def hubs_bar(top, focal, value_format, axis_title, notes=None):
    """Top airports by one metric; one focal bar, the others grey.

    top:   DataFrame (iata, label, value), already sorted, biggest first.
    focal: IATA code of the bar the title talks about.
    value_format: e.g. "{:,.0f}" or "{:.1%}".
    axis_title: what the values mean, e.g. "share of total PageRank".
    notes: optional {iata: extra text}, added after the value on the bar.
    The left margin is fixed (no automargin), so the chart does not jump
    when the reader switches between metrics.
    """
    notes = notes or {}
    top = top.iloc[::-1]                      # Plotly draws bottom-up
    texts = [value_format.format(v) + (f" · {notes[c]}" if c in notes else "")
             for c, v in zip(top["iata"], top["value"])]
    fig = go.Figure(go.Bar(
        x=top["value"], y=[short_label(t) for t in top["label"]], orientation="h",
        marker_color=[FOCAL if c == focal else CONTEXT for c in top["iata"]],
        text=texts, textposition="outside", cliponaxis=False, hoverinfo="skip",
    ))
    fig.update_layout(
        template="simple_white", height=SECTION2_HEIGHT,
        margin=dict(l=HUBS_LABEL_PX, r=150, t=10, b=40), dragmode=False,
        xaxis=dict(range=[0, top["value"].max() * 1.05], showticklabels=False,
                   ticks="", showline=False, title=dict(text=axis_title,
                                                        font=dict(size=12))),
        yaxis=dict(showline=False, ticks="", automargin=False),
        font=dict(color=TEXT),
    )
    return fig


# ---------------------------------------------- section 3: close a sky ----
CLOSED_COUNTRY = "#495057"
UNAFFECTED = "#DDE1E5"
LOSS_SCALE = [[0, "#F1F3F5"], [1, FOCAL]]   # sequential: no loss -> total loss

# Static map: no zoom, no dragging, no toolbar (the map zooms by itself).
STATIC_MAP_CONFIG = {**PLOTLY_CONFIG, "scrollZoom": False, "doubleClick": False}

MAP_HEIGHT = 420      # px
MAP_ASPECT = 1.75     # width / height: the map takes ~60% of a ~1,230 px page


def natural_earth_width(lat):
    """Horizontal scale of the Natural Earth projection at a latitude (deg).

    Near the poles the projection squeezes the map horizontally; this
    polynomial is the projection's own formula for that factor.
    """
    phi = np.radians(lat)
    return 0.8707 - 0.131979 * phi**2 - 0.013791 * phi**4 \
        + 0.003971 * phi**10 - 0.001529 * phi**12


def fit_view(groups, pad=8, min_lat_span=30, aspect=MAP_ASPECT):
    """Map area that shows every group of points (DataFrames with lat, lon).

    Example groups: airports of the closed countries and of the
    hardest-hit countries. For each group the 2nd-98th percentiles ignore
    far-away outliers (e.g. Alaska's islands); the boxes are then joined
    and get a margin. Finally the longitude range is widened so that the
    area has the same width : height proportion as the map (no white bands).
    """
    groups = [g for g in groups if len(g)]
    lat_lo = min(g["lat"].quantile(0.02) for g in groups) - pad
    lat_hi = max(g["lat"].quantile(0.98) for g in groups) + pad
    lon_lo = min(g["lon"].quantile(0.02) for g in groups) - pad
    lon_hi = max(g["lon"].quantile(0.98) for g in groups) + pad

    # Minimum height, so a small country is not shown at extreme zoom.
    if lat_hi - lat_lo < min_lat_span:
        mid = (lat_lo + lat_hi) / 2
        lat_lo, lat_hi = mid - min_lat_span / 2, mid + min_lat_span / 2
    lat_lo, lat_hi = max(lat_lo, -60), min(lat_hi, 85)

    # Widen (never shrink) the longitudes to reach the map's proportion.
    # The projected area is widest at the latitude closest to the equator,
    # so that latitude sets the width; heights grow ~3% faster than degrees.
    lat_widest = 0 if lat_lo < 0 < lat_hi else min(abs(lat_lo), abs(lat_hi))
    scale = natural_earth_width(lat_widest) / 1.03
    needed = aspect * (lat_hi - lat_lo) / scale
    lon_mid = (lon_lo + lon_hi) / 2
    half = min(max(lon_hi - lon_lo, needed), 360) / 2
    lon_lo, lon_hi = lon_mid - half, lon_mid + half
    # Keep the area inside -180..180 by shifting it, not cutting it.
    if lon_lo < -180:
        lon_lo, lon_hi = -180, -180 + 2 * half
    if lon_hi > 180:
        lon_lo, lon_hi = 180 - 2 * half, 180
    return dict(lat=[lat_lo, lat_hi], lon=[lon_lo, lon_hi])


def loss_map(losses, closed, view=None):
    """Choropleth: share of passengers each country loses; closed countries dark.

    losses: DataFrame (country_iso3, country_name, share_lost 0-1) of open countries.
    closed: DataFrame (country_iso3, country_name) of closed countries.
    view:   area to show (see fit_view); None = whole world.
    """
    fig = base_map(height=MAP_HEIGHT, view=view)
    fig.add_trace(go.Choropleth(
        locations=losses["country_iso3"], z=losses["share_lost"] * 100,
        zmin=0, zmax=100,   # always 0-100%: colours mean the same in every scenario
        colorscale=LOSS_SCALE, marker_line=dict(color="white", width=0.5),
        customdata=losses["country_name"],
        hovertemplate="%{customdata}: %{z:.0f}% of passengers lost<extra></extra>",
        # Small legend inside the map, bottom left, on a white box.
        colorbar=dict(orientation="h", x=0.02, xanchor="left", y=0.03,
                      yanchor="bottom", len=0.28, thickness=7,
                      title=dict(text="Passengers lost", side="top",
                                 font=dict(size=10)),
                      tickvals=[0, 50, 100], ticktext=["0%", "50%", "100%"],
                      tickfont=dict(size=9), outlinewidth=0,
                      bgcolor="rgba(255,255,255,0.85)", xpad=6, ypad=4),
    ))
    if len(closed):
        fig.add_trace(go.Choropleth(
            locations=closed["country_iso3"], z=[1] * len(closed),
            colorscale=[[0, CLOSED_COUNTRY], [1, CLOSED_COUNTRY]], showscale=False,
            marker_line=dict(color="white", width=0.5),
            customdata=closed["country_name"],
            hovertemplate="%{customdata}: closed<extra></extra>",
        ))
    fig.update_layout(dragmode=False, margin=dict(l=0, r=0, t=0, b=0))
    return fig


ROW_PX = 46      # height of one row in stat_rows
BAR_PX = 36      # thickness of its bar


def stat_rows(rows):
    """Compact rows: big number on the left, label, 0-100% bar on the right.

    rows: list of (number_text, label, share 0-1, colour), e.g.
          ("16%", "of the world's air passengers are on cancelled flights",
           0.157, "#495057").
    Drawn with shapes and text in "paper" coordinates (0-1 of the figure),
    so every row has exactly the same height.
    """
    n = len(rows)
    fig = go.Figure()
    bar_from, bar_to = 0.5, 1.0                    # bar: right half of the width
    half = BAR_PX / (2 * ROW_PX * n)                # half bar thickness, in paper units
    for i, (number, label, share, color) in enumerate(rows):
        y = 1 - (i + 0.5) / n                       # centre of row i
        fig.add_annotation(x=0, y=y, xref="paper", yref="paper", text=f"<b>{number}</b>",
                           xanchor="left", yanchor="middle", showarrow=False,
                           font=dict(size=24, color=color if color == FOCAL else TEXT))
        fig.add_annotation(x=0.1, y=y, xref="paper", yref="paper", text=label,
                           xanchor="left", yanchor="middle", showarrow=False,
                           font=dict(size=13, color=TEXT_SECONDARY))
        # Grey background = 100%, coloured part = the share.
        fig.add_shape(type="rect", xref="paper", yref="paper", line_width=0,
                      x0=bar_from, x1=bar_to, y0=y - half, y1=y + half,
                      fillcolor=UNAFFECTED)
        fig.add_shape(type="rect", xref="paper", yref="paper", line_width=0,
                      # at least 0.3% wide, so that "1 airport" is still visible
                      x0=bar_from,
                      x1=bar_from + (bar_to - bar_from) * (max(share, 0.003) if share else 0),
                      y0=y - half, y1=y + half, fillcolor=color)
    fig.update_layout(
        height=ROW_PX * n, margin=dict(l=0, r=0, t=0, b=0),
        xaxis=dict(visible=False), yaxis=dict(visible=False),
        plot_bgcolor="white", paper_bgcolor="white", dragmode=False,
    )
    return fig


def loss_colors(shares):
    """Colour of each share (0-1) on the map's scale, so bars match the map."""
    return sample_colorscale(LOSS_SCALE, list(shares))


def losses_bar(losses, n=8):
    """Top-n countries by share of passengers lost, coloured like the map."""
    top = losses.nlargest(n, "share_lost").iloc[::-1]   # biggest at the top
    fig = go.Figure(go.Bar(
        x=top["share_lost"] * 100, y=top["country_name"], orientation="h",
        marker=dict(color=loss_colors(top["share_lost"]),
                    line=dict(color=TEXT_SECONDARY, width=0.5)),
        text=[f"{s * 100:.0f}% · {millions_short(p)}"
              for s, p in zip(top["share_lost"], top["passengers_lost"])],
        textposition="outside", cliponaxis=False, hoverinfo="skip",
    ))
    fig.update_layout(
        template="simple_white", height=380,
        margin=dict(l=10, r=70, t=10, b=10),
        xaxis=dict(range=[0, 100], dtick=25, ticksuffix="%", gridcolor=GRID,
                   showgrid=True,
                   title=dict(text="Share of departing passengers whose flight "
                                   "went to a closed country", font=dict(size=12))),
        yaxis=dict(showline=False, ticks=""),
        font=dict(color=TEXT), dragmode=False,
    )
    return fig


def millions_short(x):
    """4_100_000 -> "4.1 m"; 35_000 -> "35 k"."""
    return f"{x / 1e6:.1f} m" if x >= 1e5 else f"{x / 1e3:.0f} k"


# -------------------------------------------- section 4: the experiment ----
CUT_OFF = "#ADB5BD"   # open airports that are no longer in the main network


def network_state_map(airports):
    """Small static world map: which open airports are still connected.

    airports: DataFrame (lat, lon, in_main 0/1) of the OPEN airports at one
              step of the experiment (closed airports are not shown).
    """
    fig = base_map(height=300)
    for in_main, color in [(0, CUT_OFF), (1, ACCENT)]:     # connected on top
        part = airports[airports["in_main"] == in_main]
        fig.add_trace(go.Scattergeo(
            lon=part["lon"], lat=part["lat"], mode="markers",
            marker=dict(size=3, color=color, opacity=0.8),
            hoverinfo="skip", showlegend=False,
        ))
    fig.update_layout(dragmode=False, margin=dict(l=0, r=0, t=0, b=0))
    return fig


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
    # The text uses the slider's whole steps around the drop (e.g. 13% and
    # 14%), so it shows the same numbers as the tiles next to the chart.
    step_after = int(np.ceil(collapse_pct))
    step_before = step_after - 1
    value = curves.set_index("pct_closed")["hubs"]
    fig.add_annotation(
        x=collapse_pct - 0.25, y=(before + after) / 2,
        ax=collapse_pct - 1.2, ay=20, axref="x", ayref="y",
        text=(f"Hubs first: {value[step_before]:.0f}% → {value[step_after]:.0f}%"
              f"<br>between {step_before}% and {step_after}% closed"),
        arrowcolor=FOCAL, arrowwidth=1.5, font=dict(color=FOCAL),
        xanchor="right", align="right",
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
