# How fragile is the sky?

An explorable explanation of the world air network's robustness.

**Question.** What happens to the world's air network when skies close?
The reader closes whole countries, or the biggest hubs everywhere, and sees
which airports lose their connections, how many passengers are affected and
how the trip from Rome (FCO) changes.

**Main takeaway.** The network is a "small world" held together by a few
hundred hubs: it barely notices random closures, but breaks apart when its
biggest hubs are closed. Closing one country hurts. Closing the hubs everywhere breaks it.

![Section 1: the world from Rome](docs/screenshot_rome.png)
![Section 4: random closures vs closing the hubs](docs/screenshot_experiment.png)

## How to run

### Quick start (processed data is included)

1. Clone the repository (or unzip the project folder) and open a terminal in it.
2. Install the packages, with pip:
   ```
   pip install -r requirements.txt
   ```
   or with Anaconda (~5 min):
   ```
   conda env create -f environment.yml
   conda activate dataviz
   ```
3. Start the app; it opens in the browser at http://localhost:8501 and works offline:
   ```
   streamlit run app.py
   ```

### Rebuild the data from scratch (optional)

The processed files in `data/` are already in the repository. To recreate them:

1. Download the AeroSCOPE global aviation traffic CSV (~67 MB) from
   [Zenodo](https://zenodo.org/records/10125899) and put it in the project folder
   (next to `app.py`).
2. Prepare the data and the slow calculations, in this order:
   ```
   python prepare_data.py           # ~10 s, downloads airport names (OurAirports)
   python precompute_hubs.py        # ~1 min, exact betweenness
   python precompute_robustness.py  # ~5 s, simulated closures
   ```

Step 2 needs internet once (airport names).
Optional: `python eda.py` prints basic network metrics (path length,
diameter, clustering) for the real and a random network.

## Project structure

| File | Role |
|---|---|
| `prepare_data.py` | Cleans the raw AeroSCOPE CSV → `data/routes.csv`, `data/airports.csv` |
| `network.py` | Network calculations: graph, shortest routes, closures, country losses |
| `precompute_hubs.py` | Degree, PageRank, betweenness; real vs random degree distribution |
| `precompute_robustness.py` | Closure experiment (random / hubs first / bridges first) |
| `charts.py` | Colours and all Plotly charts and maps |
| `app.py` | The Streamlit page: texts, controls, layout |
| `eda.py` | Exploratory metrics (the app does not depend on it) |
| `static/` | Hero image and map outlines (served locally, for offline use) |

## Data and methods

- **Flights:** AeroSCOPE 2019, one row per route × airline × aircraft. Summed
  per airport pair; passengers = revenue passenger-km / distance. Routes with
  fewer than 1,000 seats per year are removed (~40% of routes, ~0.15% of
  seats). Ulaanbaatar's two codes (UBN, ULN) are merged. CO₂ columns are not used.
- **Names and countries:** OurAirports; ISO-3 country codes with pycountry.
- **Network:** airports are nodes, routes are undirected edges (NetworkX):
  3,797 airports, 35,218 routes, main network of 3,756 airports.
- **Metrics:** degree, PageRank weighted by passengers, exact betweenness.
  Baseline: Erdős–Rényi random graph with the same number of nodes and edges
  (seed 42).
- **Routes:** fewest flights; among equally short routes, the one with most seats.
- **Robustness:** share of airports still in the largest connected component
  while airports are closed. "Hubs first" (degree) and "Bridges first"
  (betweenness) use a fixed order computed once on the intact network;
  random closures are repeated 10 times.

## Limitations

- 2019 data (before COVID and the 2022 closures): scenarios are hypothetical.
- Overflights are not modelled: a closed country has no take-offs or landings.
- Passengers are counted per flight segment, not per origin–destination trip.
- Part of the routes are model estimates; accuracy is better at country level.
- Small and private aviation and cargo are not included; nodes are airports, not cities.
- The "2010 ash cloud" preset approximates the real closure map.

## Sources

- AeroSCOPE global aviation traffic dataset (2019):
  [zenodo.org/records/10125899](https://zenodo.org/records/10125899).
  Paper: Salgas et al. (2024), *Journal of Open Aviation Science*,
  [doi.org/10.59490/joas.2024.7365](https://doi.org/10.59490/joas.2024.7365)
- Airport, city and country names: [OurAirports](https://ourairports.com/data/) (public domain)
- Country codes: [pycountry](https://pypi.org/project/pycountry/)
- Map outlines: Plotly world TopoJSON ([cdn.plot.ly/un](https://cdn.plot.ly/un/)), stored in `static/topojson/`

## Author

Maksim Sivak, LUISS Guido Carli, Data Visualisation, 2026.
