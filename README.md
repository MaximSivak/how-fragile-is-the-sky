# How fragile is the sky?

An explorable explanation of the resilience of the global air network
(Data Visualisation, LUISS, 2026).

## How to run

1. Create the environment (Anaconda):
   ```
   conda env create -f environment.yml
   conda activate dataviz
   ```
2. Download the AeroSCOPE dataset (see below) and put the CSV in the project folder.
3. Start the app:
   ```
   streamlit run app.py
   ```

## Data source

- **AeroSCOPE global aviation traffic dataset (2019)**:
  https://zenodo.org/records/10125899
- Paper: https://doi.org/10.59490/joas.2024.7365

The raw CSV (~67 MB) is not stored in this repository.
