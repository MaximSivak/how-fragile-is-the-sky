"""Clean the raw AeroSCOPE 2019 dataset and save two small files.

Input:  the raw AeroSCOPE CSV from Zenodo (~67 MB), any AeroSCOPE*.csv file
        in the project folder
Output: data/routes.csv   - one row per directed airport pair (A -> B):
                            seats and passengers per year
        data/airports.csv - one row per airport (code, names, coordinates,
                            country, continent)

Run once:  python prepare_data.py
"""
from pathlib import Path
from urllib.request import urlretrieve

import pandas as pd
import pycountry

RAW_PATTERN = "AeroSCOPE*.csv"   # the Zenodo file name contains a date
OUT_DIR = Path("data")

# City and airport names (open data, downloaded automatically if missing).
NAMES_URL = "https://davidmegginson.github.io/ourairports-data/airports.csv"
NAMES_FILE = "data/external/ourairports_airports.csv"
COUNTRIES_URL = "https://davidmegginson.github.io/ourairports-data/countries.csv"
COUNTRIES_FILE = "data/external/ourairports_countries.csv"

# Two codes for one airport: Ulaanbaatar's domestic flights are recorded
# as UBN (code of the airport that opened in 2021) and its international
# flights as ULN. Without the fix, Mongolia's domestic network looks
# disconnected from the rest of the world.
CODE_FIXES = {"UBN": "ULN"}

# Routes with fewer seats per year are treated as noise (tiny charter or
# seaplane flights). This removes ~40% of routes but only ~0.15% of seats.
MIN_SEATS_PER_YEAR = 1000

COLUMNS = [
    "iata_departure", "iata_arrival",
    "departure_lon", "departure_lat", "departure_country", "departure_continent",
    "arrival_lon", "arrival_lat", "arrival_country", "arrival_continent",
    "seats", "distance_km", "rpk",
]


def find_raw_file():
    """The one AeroSCOPE*.csv in the project folder; a clear error otherwise."""
    files = sorted(Path(".").glob(RAW_PATTERN))
    if not files:
        raise SystemExit("No AeroSCOPE*.csv found in the project folder. "
                         "Download it from https://zenodo.org/records/10125899")
    if len(files) > 1:
        raise SystemExit("Several AeroSCOPE*.csv files found, keep only one: "
                         + ", ".join(f.name for f in files))
    return files[0]


def load_raw(path):
    # keep_default_na=False: otherwise pandas reads the codes "NA"
    # (North America, Namibia) as missing values.
    # na_values=[""]: only truly empty cells count as missing.
    return pd.read_csv(path, usecols=COLUMNS,
                       keep_default_na=False, na_values=[""])


def fix_codes(df):
    """Merge airport codes that are the same airport (see CODE_FIXES).

    The old code is replaced by the new one, and its coordinates by the
    coordinates of the new code, so the merged airport has one position.
    """
    df = df.copy()
    for old, new in CODE_FIXES.items():
        for side in ["departure", "arrival"]:
            code = f"iata_{side}"
            reference = df[df[code] == new].iloc[0]
            rows = df[code] == old
            df.loc[rows, code] = new
            for col in [f"{side}_lat", f"{side}_lon"]:
                df.loc[rows, col] = reference[col]
    return df


def clean(df):
    # 1. Drop rows without coordinates or country (small unknown airfields).
    df = df.dropna(subset=["departure_country", "arrival_country"])
    # 2. Merge codes of the same airport. Done before step 3, because a
    #    flight between the two old codes becomes a loop.
    df = fix_codes(df)
    # 3. Drop loops (departure == arrival, e.g. sightseeing flights)
    #    and rows with zero distance.
    df = df[(df["iata_departure"] != df["iata_arrival"]) & (df["distance_km"] > 0)]
    # 4. Estimate passengers: revenue passenger-km / km = passengers.
    df = df.assign(passengers=df["rpk"] / df["distance_km"])
    return df


def build_routes(df):
    # The raw data has one row per route x airline x aircraft type.
    # We sum them into one row per directed airport pair.
    routes = (
        df.groupby(["iata_departure", "iata_arrival"], as_index=False)
        .agg(seats=("seats", "sum"), passengers=("passengers", "sum"))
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


def download_if_missing(url, file):
    path = Path(file)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        urlretrieve(url, path)
    return path


def add_names(airports):
    """Add airport, city and country names from OurAirports.

    AeroSCOPE has only codes (FCO, IT); readers need names (Rome, Italy).
    """
    path = download_if_missing(NAMES_URL, NAMES_FILE)
    names = pd.read_csv(path, usecols=["iata_code", "name", "municipality"],
                        keep_default_na=False, na_values=[""])
    names = names.dropna(subset=["iata_code"]).rename(
        columns={"iata_code": "iata", "municipality": "city"})
    airports = airports.merge(names, on="iata", how="left")
    # ~80 small airports are not in OurAirports: show the code instead.
    airports["city"] = airports["city"].fillna(airports["iata"])
    airports["name"] = airports["name"].fillna(airports["iata"])

    # keep_default_na=False: "NA" is Namibia here, not a missing value.
    path = download_if_missing(COUNTRIES_URL, COUNTRIES_FILE)
    countries = pd.read_csv(path, usecols=["code", "name"],
                            keep_default_na=False, na_values=[""])
    countries = countries.rename(columns={"code": "country",
                                          "name": "country_name"})
    airports = airports.merge(countries, on="country", how="left")
    airports["country_name"] = airports["country_name"].fillna(airports["country"])
    airports["country_iso3"] = airports["country"].map(iso3)
    return airports


def iso3(code):
    """Two-letter country code -> three-letter code (IT -> ITA).

    Plotly's country map (choropleth) identifies countries by ISO-3 codes.
    Kosovo (XK) has no official ISO code; XKX is the common convention.
    """
    if code == "XK":
        return "XKX"
    return pycountry.countries.get(alpha_2=code).alpha_3


def main():
    raw_file = find_raw_file()
    print(f"Reading {raw_file.name}")
    raw = load_raw(raw_file)
    df = clean(raw)
    routes = build_routes(df)
    airports = add_names(build_airports(df, routes))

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
