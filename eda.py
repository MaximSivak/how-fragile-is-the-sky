# %% [markdown]
# # Exploratory analysis of the airport network
# Run cell by cell in VS Code ("Run Cell" above each `# %%`),
# or as a whole script: `python eda.py`.

# %%
import random
from collections import Counter

import networkx as nx
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from network import build_graph, largest_component, load_data

BLUE = "#257de0"    # main data colour
ORANGE = "#f47230"  # comparison / focal colour
GREY = "#9c9c9c"    # context
SOURCE = "Source: AeroSCOPE 2019 (Zenodo 10125899)"

# %% [markdown]
# ## 1. Build the graph

# %%
routes, airports = load_data()
G = build_graph(routes, airports)
components = sorted(nx.connected_components(G), key=len, reverse=True)
print(f"Airports: {G.number_of_nodes():,}   Routes: {G.number_of_edges():,}")
print(f"Connected components: {len(components)}, "
      f"sizes of the biggest: {[len(c) for c in components[:5]]}")

# Almost all airports form one big connected network. The few small
# components are isolated local networks (e.g. island hoppers).
# From now on we analyse only the largest component.
L = largest_component(G)
n, m = L.number_of_nodes(), L.number_of_edges()

# %% [markdown]
# ## 2. Degree: how many destinations each airport has

# %%
degree = dict(L.degree())
values = np.array(list(degree.values()))
print(f"Mean degree: {values.mean():.1f}   Median: {np.median(values):.0f}   "
      f"Max: {values.max()}")

top = sorted(degree, key=degree.get, reverse=True)[:15]
for code in top:
    print(f"  {code}  {L.nodes[code]['country']}  {degree[code]} destinations")

# %%
# Horizontal bar chart of the 15 biggest hubs.
fig = go.Figure(go.Bar(
    x=[degree[c] for c in top][::-1],
    y=[f"{c} ({L.nodes[c]['country']})" for c in top][::-1],
    orientation="h", marker_color=BLUE,
))
fig.update_layout(
    title="A handful of European hubs have the most direct destinations",
    xaxis_title="Number of airports reached by a direct flight",
    template="simple_white", height=500,
)
fig.add_annotation(text=SOURCE, xref="paper", yref="paper", x=0, y=-0.15,
                   showarrow=False, font_size=10, font_color=GREY)
fig.show()

# %% [markdown]
# ## 3. Hubs vs a random network (power law vs Erdős–Rényi)
# We compare with a random graph that has the same number of nodes and
# edges. If the real network were random, degrees would cluster around the mean.

# %%
ER = nx.gnm_random_graph(n, m, seed=42)
er_values = np.array([d for _, d in ER.degree()])


def ccdf(deg_values):
    """Share of airports with degree >= k, for every k (log-log friendly)."""
    k = np.sort(np.unique(deg_values))
    share = [(deg_values >= x).mean() for x in k]
    return k, share


fig = go.Figure()
k, share = ccdf(values)
fig.add_trace(go.Scatter(x=k, y=share, mode="lines", name="Real air network",
                         line=dict(color=BLUE, width=2)))
k, share = ccdf(er_values[er_values > 0])
fig.add_trace(go.Scatter(x=k, y=share, mode="lines", name="Random network (same size)",
                         line=dict(color=GREY, width=2, dash="dash")))
fig.update_layout(
    title="Real airports follow a heavy tail: a few hubs, many small airports",
    xaxis=dict(title="Degree k (number of direct destinations)", type="log"),
    yaxis=dict(title="Share of airports with degree ≥ k", type="log"),
    template="simple_white",
)
fig.show()
print(f"Max degree: real {values.max()}, random {er_values.max()}")

# %% [markdown]
# ## 4. Small world: short paths and high clustering

# %%
def average_hops(graph, n_sources=300, seed=42):
    """Average number of flights between airports.

    Exact computation over all pairs is slow, so we take a random sample
    of starting airports and compute shortest paths from each of them.
    """
    random.seed(seed)
    sources = random.sample(list(graph), n_sources)
    lengths = []
    for s in sources:
        dist = nx.single_source_shortest_path_length(graph, s)
        lengths += [d for d in dist.values() if d > 0]
    return np.mean(lengths)


ER_L = largest_component(ER)
print(f"Average flights between two airports: real {average_hops(L):.2f}, "
      f"random {average_hops(ER_L):.2f}")
print(f"Diameter (approx., longest shortest path): {nx.approximation.diameter(L)} flights")
print(f"Clustering: real {nx.average_clustering(L):.3f}, "
      f"random {nx.average_clustering(ER):.3f}")

# %% [markdown]
# ## 5. Which airports matter most?
# - Betweenness: how often an airport lies on shortest paths (a "bridge").
# - PageRank weighted by passengers: importance by traffic.

# %%
# k=500: approximate betweenness from 500 sample airports (exact is slow).
betweenness = nx.betweenness_centrality(L, k=500, seed=42)
pagerank = nx.pagerank(L, weight="passengers")

ranking = pd.DataFrame({
    "country": [L.nodes[a]["country"] for a in L],
    "degree": [degree[a] for a in L],
    "betweenness": [betweenness[a] for a in L],
    "pagerank": [pagerank[a] for a in L],
}, index=list(L))
print("Top by betweenness:\n", ranking.nlargest(10, "betweenness").round(3))
print("Top by passenger PageRank:\n", ranking.nlargest(10, "pagerank").round(4))

# %% [markdown]
# ## 6. The world from Rome: how many flights from FCO?

# %%
hops = nx.single_source_shortest_path_length(L, "FCO")
count = Counter(hops.values())
del count[0]  # FCO itself
for h in sorted(count):
    print(f"  {h} flight(s): {count[h]:,} airports")

fig = go.Figure(go.Bar(x=[str(h) for h in sorted(count)],
                       y=[count[h] for h in sorted(count)], marker_color=BLUE))
fig.update_layout(
    title="From Rome, most of the world is two or three flights away",
    xaxis_title="Flights needed from Rome Fiumicino (FCO)",
    yaxis_title="Number of airports", template="simple_white",
)
fig.show()

# %% [markdown]
# ## 7. Preview of the main story: random failures vs targeted attack
# We remove airports step by step and measure the share of airports still
# in the largest connected network.
# - Random: airports removed in random order.
# - Attack by degree: airports with the most destinations removed first.
# - Attack by betweenness: the main "bridges" between regions removed first.

# %%
def survival_curve(graph, order, steps):
    """Share of airports in the largest component after removing order[:s]."""
    total = graph.number_of_nodes()
    shares = []
    for s in steps:
        H = graph.copy()
        H.remove_nodes_from(order[:s])
        biggest = max(nx.connected_components(H), key=len)
        shares.append(len(biggest) / total)
    return shares


steps = list(range(0, int(0.20 * n) + 1, 19))  # up to 20%, step ~0.5%
random.seed(42)
orders = {
    "Random closures": random.sample(list(L), n),
    "Attack: most destinations first": sorted(L, key=degree.get, reverse=True),
    "Attack: main bridges first": sorted(L, key=betweenness.get, reverse=True),
}
colors = [GREY, ORANGE, BLUE]
curves = {name: survival_curve(L, order, steps) for name, order in orders.items()}

removed_pct = [100 * s / n for s in steps]
fig = go.Figure()
for (name, curve), color in zip(curves.items(), colors):
    fig.add_trace(go.Scatter(x=removed_pct, y=[100 * v for v in curve],
                             name=name, line=dict(color=color, width=2)))
fig.update_layout(
    title="The network survives random closures but breaks when hubs are targeted",
    xaxis_title="Airports closed (%)",
    yaxis=dict(title="Airports still in the main network (%)", range=[0, 100]),
    template="simple_white",
)
fig.show()

for pct in (1, 5, 10, 15, 20):
    s = int(pct / 100 * n)
    row = []
    for name, order in orders.items():
        H = L.copy()
        H.remove_nodes_from(order[:s])
        row.append(f"{name}: {100 * max(map(len, nx.connected_components(H))) / n:.0f}%")
    print(f"  {pct:>2}% closed -> " + " | ".join(row))
