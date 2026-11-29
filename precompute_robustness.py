"""Precompute the "accidents vs attacks" curves for the app.

We close airports step by step in three orders and after each step measure
the share of airports still in the largest connected network:
  - random:  random order (repeated N_RANDOM_RUNS times with different seeds)
  - hubs:    most direct destinations (degree) first
  - bridges: highest betweenness first

This takes about a minute, so we do it once and save data/robustness.csv.
Run after prepare_data.py:  python precompute_robustness.py
"""
import random

import networkx as nx
import numpy as np
import pandas as pd

from network import build_graph, largest_component, load_data

MAX_PCT = 20          # close up to 20% of airports
STEP_PCT = 0.5        # one point every 0.5%
N_RANDOM_RUNS = 10    # random closures are repeated to show the spread
OUT_FILE = "data/robustness.csv"


def survival_curve(graph, order, pcts):
    """For each % in pcts: share of airports still in the largest component.

    We remove airports cumulatively from one copy of the graph:
    first the airports for 0.5%, then the next ones for 1%, and so on.
    The share is relative to the ORIGINAL number of airports.
    """
    total = graph.number_of_nodes()
    H = graph.copy()
    removed = 0
    shares = []
    for pct in pcts:
        target = int(round(pct / 100 * total))
        H.remove_nodes_from(order[removed:target])
        removed = target
        biggest = max(nx.connected_components(H), key=len) if len(H) else []
        shares.append(100 * len(biggest) / total)
    return shares


def main():
    routes, airports = load_data()
    L = largest_component(build_graph(routes, airports))
    pcts = np.arange(0, MAX_PCT + STEP_PCT, STEP_PCT)

    # Attack orders: computed once on the intact network.
    degree = dict(L.degree())
    hubs_order = sorted(L, key=degree.get, reverse=True)
    # k=500: approximate betweenness from 500 sample airports (exact is slow).
    betweenness = nx.betweenness_centrality(L, k=500, seed=42)
    bridges_order = sorted(L, key=betweenness.get, reverse=True)

    # Random order: several runs with different seeds.
    random_runs = []
    for seed in range(N_RANDOM_RUNS):
        random.seed(seed)
        order = random.sample(list(L), len(L))
        random_runs.append(survival_curve(L, order, pcts))
    random_runs = np.array(random_runs)

    result = pd.DataFrame({
        "pct_closed": pcts,
        "random_mean": random_runs.mean(axis=0),
        "random_min": random_runs.min(axis=0),
        "random_max": random_runs.max(axis=0),
        "hubs": survival_curve(L, hubs_order, pcts),
        "bridges": survival_curve(L, bridges_order, pcts),
    })
    result.to_csv(OUT_FILE, index=False)

    print(result[result["pct_closed"] % 5 == 0].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
