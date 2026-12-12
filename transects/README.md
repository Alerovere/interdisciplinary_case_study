# Cavallino-Treporti beach transects

Fifteen cross-shore transects of the beach at Cavallino-Treporti (Venice), surveyed with RTK GNSS
(Emlid Reach RS+, RS2+ and RS3) on 5 May 2026 during the field exercise of the course
*Coastal Hazards and Processes*.

![Transects and profiles](transects_overview.png)

## Reference systems

| | |
|---|---|
| Elevations | metres above **Genova 1942** (Italian national height datum, IGM) |
| Also given | metres above **ZMPS** (Zero Mareografico di Punta della Salute, the Venice tide-gauge zero): `z_ZMPS_m = z_G42_m + 0.2356` |
| Coordinates | WGS 84 / UTM zone 33N (**EPSG:32633**) and geographic WGS 84 (`lon`, `lat`) |
| Distance | horizontal distance from the **seaward end** of each transect (0 m = lowest point surveyed near the shoreline) |

Water levels for Venice are usually reported in centimetres above ZMPS. To compare them with these
profiles, convert them to Genova 1942: `level_G42 [m] = level_ZMPS [m] − 0.2356`.

## Use a transect in the app

1. Choose your transect(s) on the map above and in `transects_summary.csv`.
2. Open the file of your transect in this folder, for example [`T05.csv`](T05.csv).
3. Click **Download raw file** (the download icon at the top right of the file on GitHub).
4. In the app, open **Manual calculator**, choose *Upload a transect file* and select the file.

Each `Txx.csv` has two columns: `distance_m` (from the seaward end) and `elevation_m` (Genova 1942).

## Files

| File | What it is | Use it in |
|---|---|---|
| `T01.csv` … `T15.csv` | One file per transect: `distance_m`, `elevation_m` | the Streamlit app |
| `transects_summary.csv` | One row per transect: length, highest point, seaward and landward end, notes | choosing transects |
| `transects_overview.png` | Map and profiles above | reports |
| `qgis/transects_cavallino.gpkg` | GeoPackage with two layers, `transect_lines` and `transect_points` (EPSG:32633) | QGIS (drag and drop) |
| `qgis/transects_points.csv` | All points of all transects, with coordinates and field notes | QGIS (*Delimited text*, X = `x_utm33`, Y = `y_utm33`, EPSG:32633), spreadsheets |

### Columns of `qgis/transects_points.csv`

| Column | Meaning |
|---|---|
| `transect` | transect ID, T01–T15, numbered alongshore from south-west to north-east |
| `point` | point number along the transect, from the seaward end |
| `dist_m` | distance from the seaward end [m] |
| `z_G42_m` | elevation above Genova 1942 [m] |
| `z_ZMPS_m` | elevation above the Venice tide-gauge zero ZMPS [m] |
| `x_utm33`, `y_utm33` | easting and northing, EPSG:32633 [m] |
| `lon`, `lat` | WGS 84 longitude and latitude [°] |
| `surface` | `ground`, or `boardwalk` for points measured on a wooden walkway |
| `field_note` | note written in the field (algae band, vegetation, …), when there is one |
| `source` | original survey and line (for traceability) |

## Things to know before you use a transect

- **T05/T06** and **T12/T13** were walked twice along almost the same line: they are useful to see
  how much two surveys of the same beach differ.
- **T07** follows the access path: landward of about 33 m the points are on a **boardwalk**, so they
  give the walkway height, not the ground. Use only the seaward part for the beach face.
- The dune is high and continuous in the south-west (T01–T06, crest 4.3–5.2 m) and lower in the
  north-east (T08–T15, about 3–3.4 m).

## Processing

The original field exports were converted to Genova 1942 and then cleaned with
`scripts/build_transects.py`:

- each line was oriented so that distance is measured from its seaward (lowest) end;
- points shot twice at the same place (less than 0.2 m apart) were kept once;
- one test point recorded 130 m away from its line was removed;
- two lines were left out: a 4-point fragment of a sand path with no beach face, and a line whose
  landward part bends away from the cross-shore direction;
- the transects were numbered alongshore, from south-west to north-east.

Ellipsoidal heights and receiver metadata are not included.
