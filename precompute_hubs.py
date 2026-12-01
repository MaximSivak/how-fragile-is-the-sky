"""Precompute the hub metrics for section 2 of the app.

Saves two small files:
  - data/hub_metrics.csv: for every airport its degree (direct destinations),
    PageRank weighted by passengers, and betweenness centrality;
  - data/degree_distribution.csv: share of airports with each degree, for
    the real network and for a random (Erdos-Renyi) network of the same size.

PageRank and betweenness take a few minutes, so we compute them once.
Run after prepare_data.py:  python precompute_hubs.py
"""
import time

import networkx as nx
import pandas as pd

from network import build_graph, largest_component, load_data

RANDOM_SEED = 42
METRICS_FILE = "data/hub_metrics.csv"
DISTRIBUTION_FILE = "data/degree_distribution.csv"


def degree_distribution(G, name):
    """Share of airports with exactly k direct destinations, for every k > 0."""
    degrees = pd.Series(dict(G.degree()))
    degrees = degrees[degrees > 0]          # isolated nodes have no airport
    share = degrees.value_counts(normalize=True).sort_index()
    return pd.DataFrame({"network": name, "degree": share.index, "share": share.values})


def main():
    routes, airports = load_data()
    G = build_graph(routes, airports)

    # Degree: number of airports with a direct flight.
    degree = dict(G.degree())

    # PageRank weighted by passengers: an airport is important if important
    # airports send many passengers to it.
    pagerank = nx.pagerank(G, weight="passengers")

    # Betweenness: share of shortest trips between other airports that pass
    # through an airport. Exact computation (all airports), on the main
    # network: trips inside the small isolated networks do not matter here.
    start = time.time()
    betweenness = nx.betweenness_centrality(largest_component(G))
    print(f"Betweenness: {time.time() - start:.0f} s")

    metrics = pd.DataFrame({"iata": list(G)})
    metrics["degree"] = metrics["iata"].map(degree)
    metrics["pagerank"] = metrics["iata"].map(pagerank)
    metrics["betweenness"] = metrics["iata"].map(betweenness).fillna(0)
    metrics.to_csv(METRICS_FILE, index=False)

    # Random network with the same number of airports and routes.
    R = nx.gnm_random_graph(G.number_of_nodes(), G.number_of_edges(),
                            seed=RANDOM_SEED)
    distribution = pd.concat([degree_distribution(G, "real"),
                              degree_distribution(R, "random")])
    distribution.to_csv(DISTRIBUTION_FILE, index=False)

    print("Median degree:", metrics["degree"].median(),
          "| max real:", metrics["degree"].max(),
          "| max random:", max(d for _, d in R.degree()))
    for column in ["degree", "pagerank", "betweenness"]:
        print(f"Top 5 by {column}:", list(metrics.nlargest(5, column)["iata"]))


if __name__ == "__main__":
    main()
