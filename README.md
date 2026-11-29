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
   and run `python prepare_data.py`, then `python precompute_robustness.py`
   (about 15 seconds: it simulates airport closures for the app).
3. Start the app:
   ```
   streamlit run app.py
   ```

## Data source

- **AeroSCOPE global aviation traffic dataset (2019)**:
  https://zenodo.org/records/10125899
- Paper: https://doi.org/10.59490/joas.2024.7365
- Airport and city names: OurAirports, https://ourairports.com/data/ (public domain,
  downloaded automatically by `prepare_data.py`)

The raw CSV (~67 MB) is not stored in this repository.

## Data preparation

`prepare_data.py` reads the raw CSV and writes two small files to `data/`:

- `routes.csv`: one row per directed airport pair, with yearly seats and
  estimated passengers (`rpk / distance_km`).
- `airports.csv`: airport code, coordinates, country and continent.

Cleaning steps: rows without coordinates or country are dropped, as well as
loops (same departure and arrival airport). Routes with fewer than 1,000
seats per year are removed as noise (~40% of routes, ~0.15% of seats).
CO₂ and fuel columns are not used.

```
python prepare_data.py
```
