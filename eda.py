"""Exploratory analysis. The app does not depend on this file.

Basic metrics of the airport network, compared with a random network of
the same size. Same data and same random network (seed 42) as the app,
exact methods only.
Run after prepare_data.py:  python eda.py   (about a minute)
"""
import networkx as nx

from network import average_flights, build_graph, largest_component, load_data

routes, airports = load_data()
G = build_graph(routes, airports)
# Random (Erdős–Rényi) network: same number of airports and routes, the
# routes placed at random. Same seed as precompute_hubs.py.
R = nx.gnm_random_graph(G.number_of_nodes(), G.number_of_edges(), seed=42)
L = largest_component(G)        # the main network
L_random = largest_component(R)

# 1. Size
print(f"Airports: {G.number_of_nodes():,}   Routes: {G.number_of_edges():,}")

# 2. Components: groups of airports connected to each other
sizes = sorted((len(c) for c in nx.connected_components(G)), reverse=True)
print(f"Components: {len(sizes)}   main network: {sizes[0]:,} airports   "
      f"outside it: {sum(sizes[1:])} airports")

# 3. Degree distribution: direct destinations per airport
degree = dict(G.degree())
values = sorted(degree.values())
top = max(degree, key=degree.get)
print(f"Degree   median: {values[len(values) // 2]}   max: {degree[top]} ({top})   "
      f"airports with 100+: {sum(d >= 100 for d in values)}   "
      f"random max: {max(d for _, d in R.degree())}")

# 4. Average path: flights between two airports (sample of 300, as in the app)
print(f"Average flights   real: {average_flights(G):.2f}   "
      f"random: {average_flights(R):.2f}")

# 5. Diameter: the longest shortest trip in the main network (exact;
#    usebounds=True gives the same result much faster than all pairs)
print(f"Diameter   real: {nx.diameter(L, usebounds=True)}   "
      f"random: {nx.diameter(L_random, usebounds=True)}")

# 6. Clustering: how often two destinations of an airport are also
#    connected to each other (average over all airports)
print(f"Clustering   real: {nx.average_clustering(G):.3f}   "
      f"random: {nx.average_clustering(R):.3f}")
