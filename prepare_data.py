"""Clean the raw AeroSCOPE 2019 dataset and save two small files.

Input:  AeroSCOPE_global_aviation_traffic_dataset_26_09.csv (raw, ~67 MB)
Output: data/routes.csv   - one row per directed airport pair (A -> B)
        data/airports.csv - one row per airport (code, coordinates, country)

Run once:  python prepare_data.py
"""
from pathlib import Path

import pandas as pd

RAW_FILE = "AeroSCOPE_global_aviation_traffic_dataset_26_09.csv"
OUT_DIR = Path("data")

# Routes with fewer seats per year are treated as noise (tiny charter or
# seaplane flights). This removes ~40% of routes but only ~0.15% of seats.
MIN_SEATS_PER_YEAR = 1000

COLUMNS = [
    "iata_departure", "iata_arrival",
    "departure_lon", "departure_lat", "departure_country", "departure_continent",
    "arrival_lon", "arrival_lat", "arrival_country", "arrival_continent",
    "seats", "distance_km", "rpk",
]


def load_raw(path):
    # keep_default_na=False: otherwise pandas reads the codes "NA"
    # (North America, Namibia) as missing values.
    # na_values=[""]: only truly empty cells count as missing.
    return pd.read_csv(path, usecols=COLUMNS,
                       keep_default_na=False, na_values=[""])


def clean(df):
    # 1. Drop rows without coordinates or country (small unknown airfields).
    df = df.dropna(subset=["departure_country", "arrival_country"])
    # 2. Drop loops (departure == arrival, e.g. sightseeing flights)
    #    and rows with zero distance.
    df = df[(df["iata_departure"] != df["iata_arrival"]) & (df["distance_km"] > 0)]
    # 3. Estimate passengers: revenue passenger-km / km = passengers.
    df = df.assign(passengers=df["rpk"] / df["distance_km"])
    return df


def build_routes(df):
    # The raw data has one row per route x airline x aircraft type.
    # We sum them into one row per directed airport pair.
    routes = (
        df.groupby(["iata_departure", "iata_arrival"], as_index=False)
        .agg(seats=("seats", "sum"),
             passengers=("passengers", "sum"),
             distance_km=("distance_km", "first"))
    )
    routes = routes[routes["seats"] >= MIN_SEATS_PER_YEAR]
    return routes.rename(columns={"iata_departure": "origin",
                                  "iata_arrival": "destination"})


def build_airports(df, routes):
    # Take airport info from both the departure and the arrival side.
    dep = df[["iata_departure", "departure_lat", "departure_lon",
              "departure_country", "departure_continent"]]
    arr = df[["iata_arrival", "arrival_lat", "arrival_lon",
              "arrival_country", "arrival_continent"]]
    names = ["iata", "lat", "lon", "country", "continent"]
    dep.columns = names
    arr.columns = names
    airports = pd.concat([dep, arr]).drop_duplicates(subset="iata")

    # Keep only airports that still have at least one route after filtering.
    used = set(routes["origin"]) | set(routes["destination"])
    return airports[airports["iata"].isin(used)].sort_values("iata")


def main():
    raw = load_raw(RAW_FILE)
    df = clean(raw)
    routes = build_routes(df)
    airports = build_airports(df, routes)

    OUT_DIR.mkdir(exist_ok=True)
    routes.to_csv(OUT_DIR / "routes.csv", index=False)
    airports.to_csv(OUT_DIR / "airports.csv", index=False)

    print(f"Raw rows:      {len(raw):,}")
    print(f"After cleaning:{len(df):,}")
    print(f"Routes:        {len(routes):,}")
    print(f"Airports:      {len(airports):,}")
    print(f"Countries:     {airports['country'].nunique()}")
    print(f"Passengers:    {routes['passengers'].sum() / 1e9:.2f} billion")


if __name__ == "__main__":
    main()
