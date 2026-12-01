"""Precompute the "accidents vs attacks" curves for the app.

We close airports step by step in three orders and after each step measure
the share of airports still in the largest connected network:
  - random:  random order (repeated N_RANDOM_RUNS times with different seeds)
  - hubs:    most direct destinations (degree) first
  - bridges: highest betweenness first (exact betweenness, the same numbers
             as section 2, read from data/hub_metrics.csv)
The hubs and bridges orders are FIXED: sorted once on the intact network,
not recomputed after each closure.

This takes a while, so we do it once and save:
  - data/robustness.csv: the curves (for the line chart);
  - data/robustness_states.csv: for every whole % from 0 to 20, which open
    airports are in the main network and which are cut off, for the random
    run with seed 0 and for hubs-first (for the two small maps).
Run after prepare_data.py and precompute_hubs.py:
    python precompute_robustness.py
"""
import random

import networkx as nx
import numpy as np
import pandas as pd

from network import build_graph, largest_component, load_data

MAX_PCT = 20          # close up to 20% of airports
STEP_PCT = 0.5        # one point every 0.5%
N_RANDOM_RUNS = 10    # random closures are repeated to show the spread
MAP_SEED = 0          # the random run shown on the small map
METRICS_FILE = "data/hub_metrics.csv"   # written by precompute_hubs.py
OUT_FILE = "data/robustness.csv"
STATES_FILE = "data/robustness_states.csv"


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


def network_states(graph, order, pcts, strategy):
    """For each % in pcts: every OPEN airport, in the main network or not.

    Returns a DataFrame (strategy, pct, iata, in_main). Closed airports are
    left out: the map does not show them.
    """
    total = graph.number_of_nodes()
    H = graph.copy()
    removed = 0
    rows = []
    for pct in pcts:
        target = int(round(pct / 100 * total))
        H.remove_nodes_from(order[removed:target])
        removed = target
        main = max(nx.connected_components(H), key=len)
        rows += [(strategy, pct, code, int(code in main)) for code in H]
    return pd.DataFrame(rows, columns=["strategy", "pct", "iata", "in_main"])


def main():
    routes, airports = load_data()
    L = largest_component(build_graph(routes, airports))
    pcts = np.arange(0, MAX_PCT + STEP_PCT, STEP_PCT)

    # Attack orders: computed once on the intact network.
    degree = dict(L.degree())
    hubs_order = sorted(L, key=degree.get, reverse=True)
    # Exact betweenness from precompute_hubs.py, so that "Bridges first" here
    # uses the same ranking as the Bridges chart in section 2.
    metrics = pd.read_csv(METRICS_FILE)
    betweenness = dict(zip(metrics["iata"], metrics["betweenness"]))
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

    # States for the two small maps: whole percentages (the slider's steps).
    random.seed(MAP_SEED)
    random_order = random.sample(list(L), len(L))   # same as run 0 above
    whole = list(range(0, MAX_PCT + 1))
    states = pd.concat([network_states(L, random_order, whole, "random"),
                        network_states(L, hubs_order, whole, "hubs")])
    states.to_csv(STATES_FILE, index=False)
    print(f"Saved {len(states):,} airport states to {STATES_FILE}")


if __name__ == "__main__":
    main()
