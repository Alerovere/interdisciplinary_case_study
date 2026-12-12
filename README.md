# Interdisciplinary case study – Coastal flooding at Cavallino-Treporti

Teaching material for the course *Interdisciplinary case study*: a Streamlit app to estimate wave
runup and total water level, and the beach transects of Cavallino-Treporti (Venice) to use it with
QGIS.

## Contents

| Path | What it is |
|---|---|
| `app.py`, `pages/`, `src/` | The Streamlit app (home page, **Manual calculator**, **Wave Explorer**) |
| `data/transects/` | 15 RTK-GNSS beach transects in Genova 1942, for the app and for QGIS – see its [README](data/transects/README.md) |
| `scripts/build_transects.py` | How the transects were cleaned and ordered (the raw field exports are not in this repository) |
| `requirements.txt` | Python packages needed by the app |

### The app

- **Manual calculator** – enter significant wave height, peak period and beach slope, plus the
  observed water level (tide + storm surge), and compare 10 empirical runup models. Choose one of
  the Cavallino transects (or upload your own profile) to see the result on the beach section, and
  download the table and the figure.
- **Wave Explorer** – long-term wave climate at an offshore point (default: off Cavallino,
  45.40 N 12.52 E) from the Copernicus Marine Mediterranean wave reanalysis: largest storms,
  wave rose, return values, and a suggested Hs/Tp for a chosen return period.

All elevations used in the app must be in the same reference system as the transects
(**Genova 1942**). Venice water levels are usually given above the tide-gauge zero ZMPS:
`level_G42 = level_ZMPS − 0.2356 m`.

## Run it locally

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the address shown in the terminal (usually http://localhost:8501).

## Deploy on Streamlit Community Cloud

1. Push this repository to GitHub.
2. On https://share.streamlit.io create a new app from the repository, branch `main`, main file
   `app.py`.
3. The Wave Explorer downloads data from Copernicus Marine. In the app settings, under
   **Secrets**, add:

   ```toml
   COPERNICUSMARINE_USERNAME = "your-username"
   COPERNICUSMARINE_PASSWORD = "your-password"
   ```

   The credentials stay on the server; users of the app do not need a Copernicus account.
   The Manual calculator works without them.

## Credits

The runup models come from the Python package
[py-wave-runup](https://github.com/chrisleaman/py-wave-runup). Wave data: E.U. Copernicus Marine
Service Information. The transects were surveyed on 5 May 2026 by the students of the course
*Coastal Hazards and Processes*.

This app is for teaching and preliminary screening only, not for engineering design or operational
decisions.
