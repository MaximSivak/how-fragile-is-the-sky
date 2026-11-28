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
        G.add_node(row.iata, lat=row.lat, lon=row.lon,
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
