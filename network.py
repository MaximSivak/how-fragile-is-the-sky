"""Load the cleaned data and build the airport network.

Used by both the EDA script and the Streamlit app.
"""
import networkx as nx
import pandas as pd

DATA_DIR = "data"


def load_data():
    """Return (routes, airports) DataFrames created by prepare_data.py."""
    # keep_default_na=False again, so "NA" (North America) stays a string.
    routes = pd.read_csv(f"{DATA_DIR}/routes.csv")
    airports = pd.read_csv(f"{DATA_DIR}/airports.csv",
                           keep_default_na=False, na_values=[""])
    return routes, airports


def build_graph(routes, airports):
    """Build an undirected graph: nodes = airports, edges = routes.

    Undirected, because almost every route is flown in both directions and
    we only care whether two airports are connected. A->B and B->A are
    merged into one edge; their seats and passengers are added up.
    """
    G = nx.Graph()

    for row in airports.itertuples():
        G.add_node(row.iata, lat=row.lat, lon=row.lon, city=row.city,
                   country=row.country, continent=row.continent)

    for row in routes.itertuples():
        a, b = row.origin, row.destination
        if G.has_edge(a, b):
            G[a][b]["seats"] += row.seats
            G[a][b]["passengers"] += row.passengers
        else:
            G.add_edge(a, b, seats=row.seats, passengers=row.passengers,
                       distance_km=row.distance_km)
    return G


def largest_component(G):
    """Return the biggest connected part of the network as a new graph."""
    biggest = max(nx.connected_components(G), key=len)
    return G.subgraph(biggest).copy()


def flights_from(G, origin):
    """Number of flights needed from origin to every reachable airport.

    Returns a dict {airport: n_flights}; origin itself has 0.
    Airports that cannot be reached are not in the dict.
    """
    return nx.single_source_shortest_path_length(G, origin)


def route_cost(a, b, edge):
    """Cost of one flight for shortest_route.

    Every flight costs 1, plus a tiny extra (at most 0.001) that is smaller
    for busy routes. Ten flights add at most 0.01, so the number of flights
    always decides first; among routes with the same number of flights the
    busiest one wins (the route people actually fly).
    """
    return 1 + 1 / (edge["seats"] + 1)


def shortest_route(G, origin, destination):
    """Route with the fewest flights, e.g. ["FCO", "DXB", "SYD"].

    Returns None if the destination cannot be reached.
    Used in section 1 (Find your route) and section 3 (closed skies).
    """
    try:
        return nx.shortest_path(G, origin, destination, weight=route_cost)
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None


def sample_sources(G, n_sources=300, seed=42):
    """Fixed random sample of starting airports from the main network."""
    L = largest_component(G)
    return list(pd.Series(sorted(L)).sample(n_sources, random_state=seed))


def average_flights(G, sources=None):
    """Average number of flights between two airports of the main network.

    Exact computation over all pairs is slow, so we start only from a sample
    of airports. Pass the same `sources` before and after closing airports:
    then the difference comes from the closures, not from a new random sample
    (sources that are closed or cut off are skipped).
    """
    L = largest_component(G)
    if sources is None:
        sources = sample_sources(G)
    lengths = []
    for s in sources:
        if s in L:
            lengths += [d for d in flights_from(L, s).values() if d > 0]
    return sum(lengths) / len(lengths)


# ------------------------------------------------------ closing airports ----
def close_airports(G, closed):
    """Copy of the network without the closed airports (and their routes)."""
    H = G.copy()
    H.remove_nodes_from(closed)
    return H


def passengers_cancelled(routes, closed):
    """Passengers (2019) on all flights to or from a closed airport."""
    hit = routes["origin"].isin(closed) | routes["destination"].isin(closed)
    return routes.loc[hit, "passengers"].sum()


def country_losses(routes, airports, closed_countries):
    """For every OPEN country: share of its passengers that are lost.

    Share lost = passengers departing from the country to a closed country
                 / all passengers departing from the country.
    (Every route is in the data in both directions, so departures are enough.)
    Returns a DataFrame: country, country_name, country_iso3, share_lost (0-1),
    passengers_lost, passengers_total (departing passengers per year).
    """
    country_of = dict(zip(airports["iata"], airports["country"]))
    flights = routes.assign(
        from_country=routes["origin"].map(country_of),
        to_country=routes["destination"].map(country_of),
    )
    flights["lost"] = flights["to_country"].isin(closed_countries)
    flights = flights[~flights["from_country"].isin(closed_countries)]

    totals = flights.groupby("from_country")["passengers"].sum()
    lost = flights[flights["lost"]].groupby("from_country")["passengers"].sum()
    table = pd.DataFrame({"passengers_total": totals,
                          "passengers_lost": lost.reindex(totals.index).fillna(0)})
    table["share_lost"] = table["passengers_lost"] / table["passengers_total"]

    names = airports.drop_duplicates("country").set_index("country")[
        ["country_name", "country_iso3"]]
    return names.join(table, how="inner").reset_index()
