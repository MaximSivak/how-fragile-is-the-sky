# How fragile is the sky?

An explorable explanation of the resilience of the global air network
(Data Visualisation, LUISS, 2026).

## How to run

1. Create the environment (Anaconda):
   ```
   conda env create -f environment.yml
   conda activate dataviz
   ```
2. Download the AeroSCOPE dataset (see below), put the CSV in the project folder
   and run, in this order:
   ```
   python prepare_data.py
   python precompute_hubs.py
   python precompute_robustness.py
   ```
   The last two scripts save slow calculations for the app: hub metrics such
   as betweenness (~1 minute) and simulated airport closures (~10 seconds,
   it uses the betweenness from the previous step).
3. Start the app:
   ```
   streamlit run app.py
   ```
4. Optional: `python eda.py` prints basic network metrics (components,
   degrees, average path, diameter, clustering) for the real network and a
   random network of the same size. The app does not depend on it.

Once the data files exist, the app works **offline**: the map outlines are
served from `static/topojson/` (see `.streamlit/config.toml`) instead of
Plotly's CDN.

## Data source

- **AeroSCOPE global aviation traffic dataset (2019)**:
  https://zenodo.org/records/10125899
- Paper: https://doi.org/10.59490/joas.2024.7365
- Airport, city and country names: OurAirports, https://ourairports.com/data/
  (public domain, downloaded automatically by `prepare_data.py`)
- Map outlines: Plotly's world TopoJSON files (https://cdn.plot.ly/un/),
  stored in `static/topojson/`

The raw CSV (~67 MB) is not stored in this repository.

## Data preparation

`prepare_data.py` reads the raw CSV and writes two small files to `data/`:

- `routes.csv`: one row per directed airport pair, with yearly seats and
  estimated passengers (`rpk / distance_km`).
- `airports.csv`: airport code, name, city, coordinates, country and continent.

Cleaning steps: rows without coordinates or country are dropped, as well as
loops (same departure and arrival airport). Ulaanbaatar's two codes (UBN for
domestic, ULN for international flights) are merged into ULN. Routes with fewer than 1,000
seats per year are removed as noise (~40% of routes, ~0.15% of seats).
CO₂ and fuel columns are not used.

```
python prepare_data.py
```
