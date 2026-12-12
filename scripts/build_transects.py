"""Clean and order the Cavallino GNSS beach profiles (Genova 1942) for the
Interdisciplinary case study repository.

Input : raw/G0*_G42.csv  (Emlid Reach exports already converted to Genova 1942;
        not included in the repository)
Output: transects/  (T01.csv ... for the app, qgis/ for GIS)
"""
import glob
import os

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString, Point

OUT = "transects"  # run from the repository root
os.makedirs(f"{OUT}/qgis", exist_ok=True)

frames = []
for f in sorted(glob.glob("raw/G0*_G42.csv")):
    d = pd.read_csv(f)
    d["survey"] = os.path.basename(f)[:3]
    frames.append(d)
raw = pd.concat(frames, ignore_index=True)
raw["t"] = pd.to_datetime(raw["Averaging start"].str.replace(" UTC+02:00", "", regex=False))

dropped = []
profiles = []
for (survey, prof), g in raw.groupby(["survey", "profile"]):
    g = g.sort_values("t").copy()
    if survey == "G06" and prof == 2:
        dropped.append(f"{survey} profile {prof}: 4-point fragment of a sand path, no beach face")
        continue
    if survey == "G05" and prof == 1:
        dropped.append(f"{survey} profile {prof}: landward part bends away from the cross-shore line")
        continue
    if survey == "G01" and prof == 1:
        # first point was taken 6 min before the others, 130 m away on another line
        dropped.append(f"{survey} profile {prof}: first point (test point far from the line)")
        g = g.iloc[1:]
    # seaward end = the lower of the two ends of the walked line
    sea = g.iloc[0] if g["H_G42"].iloc[0] < g["H_G42"].iloc[-1] else g.iloc[-1]
    g["dist_m"] = np.hypot(g["x"] - sea["x"], g["y"] - sea["y"])
    g = g.sort_values("dist_m")
    # drop repeated shots of the same point (< 0.2 m apart)
    keep = np.r_[np.diff(g["dist_m"].to_numpy()) > 0.2, True]
    if (~keep).sum():
        dropped.append(f"{survey} profile {prof}: {(~keep).sum()} repeated point(s)")
    g = g[keep]
    profiles.append(((survey, prof), g))

# alongshore axis: perpendicular to the mean seaward->landward direction
vec = np.mean(
    [
        [g["x"].iloc[-1] - g["x"].iloc[0], g["y"].iloc[-1] - g["y"].iloc[0]]
        for _, g in profiles
    ],
    axis=0,
)
cross = vec / np.hypot(*vec)  # points landward
along = np.array([cross[1], -cross[0]])  # landward rotated: check it points NE
if along[0] < 0:
    along = -along
order = sorted(
    profiles,
    key=lambda p: p[1]["x"].iloc[0] * along[0] + p[1]["y"].iloc[0] * along[1],
)

pts, lines, summary = [], [], []
x0 = order[0][1]["x"].iloc[0] * along[0] + order[0][1]["y"].iloc[0] * along[1]
for i, ((survey, prof), g) in enumerate(order, start=1):
    tid = f"T{i:02d}"
    desc = g["Description"].fillna("")
    # points from "First point of deck path" onwards are on the boardwalk
    surface = np.where(desc.str.contains("deck path", case=False), "boardwalk", "ground")
    p = pd.DataFrame(
        {
            "transect": tid,
            "point": np.arange(1, len(g) + 1),
            "dist_m": g["dist_m"].round(2).to_numpy(),
            "z_G42_m": g["H_G42"].round(3).to_numpy(),
            "z_ZMPS_m": g["H_ZMPS"].round(3).to_numpy(),
            "x_utm33": g["x"].round(2).to_numpy(),
            "y_utm33": g["y"].round(2).to_numpy(),
            "lon": g["Longitude"].round(8).to_numpy(),
            "lat": g["Latitude"].round(8).to_numpy(),
            "surface": surface,
            "field_note": desc.to_numpy(),
            "source": f"{survey}-{prof}",
        }
    )
    pts.append(p)
    # app-ready profile: distance from the seaward end and elevation only
    p[["dist_m", "z_G42_m"]].rename(
        columns={"dist_m": "distance_m", "z_G42_m": "elevation_m"}
    ).to_csv(f"{OUT}/{tid}.csv", index=False)

    imax = p["z_G42_m"].idxmax()
    seaward = p.iloc[0]
    landward = p.iloc[-1]
    notes = []
    if (p["surface"] == "boardwalk").any():
        d0 = p.loc[p["surface"] == "boardwalk", "dist_m"].min()
        notes.append(f"landward of {d0:.0f} m the points are on a boardwalk, not on the ground")
    summary.append(
        {
            "transect": tid,
            "n_points": len(p),
            "length_m": round(p["dist_m"].max(), 1),
            "alongshore_m": round(
                seaward["x_utm33"] * along[0] + seaward["y_utm33"] * along[1] - x0, 0
            ),
            "z_min_G42_m": p["z_G42_m"].min(),
            "z_max_G42_m": p["z_G42_m"].max(),
            "dist_of_z_max_m": p.loc[imax, "dist_m"],
            "x_seaward": seaward["x_utm33"],
            "y_seaward": seaward["y_utm33"],
            "x_landward": landward["x_utm33"],
            "y_landward": landward["y_utm33"],
            "source": f"{survey}-{prof}",
            "notes": "; ".join(notes),
        }
    )
    lines.append(
        {"transect": tid, "geometry": LineString(list(zip(p["x_utm33"], p["y_utm33"])))}
    )

points = pd.concat(pts, ignore_index=True)
summ = pd.DataFrame(summary)

# flag transects walked twice along (almost) the same line
for i, a in summ.iterrows():
    for j, b in summ.iterrows():
        if j <= i:
            continue
        if abs(a["alongshore_m"] - b["alongshore_m"]) < 6:
            for k, other in ((i, b), (j, a)):
                n = summ.at[k, "notes"]
                summ.at[k, "notes"] = (n + "; " if n else "") + f"almost the same line as {other['transect']}"

points.to_csv(f"{OUT}/qgis/transects_points.csv", index=False)
summ.to_csv(f"{OUT}/transects_summary.csv", index=False)

gp = gpd.GeoDataFrame(
    points, geometry=[Point(xy) for xy in zip(points.x_utm33, points.y_utm33)], crs="EPSG:32633"
)
gl = gpd.GeoDataFrame(pd.DataFrame(lines).merge(summ, on="transect"), crs="EPSG:32633")
gpkg = f"{OUT}/qgis/transects_cavallino.gpkg"
if os.path.exists(gpkg):
    os.remove(gpkg)
gl.to_file(gpkg, layer="transect_lines", driver="GPKG")
gp.to_file(gpkg, layer="transect_points", driver="GPKG")

print(summ.to_string())
print("\n".join(dropped))
print("along axis", along)
