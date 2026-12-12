import numpy as np
import pandas as pd
import streamlit as st

from src.plotting import (
    fig_to_png_bytes,
    plot_profile_and_runup_bars,
    plot_profile_with_runup,
    plot_runup_twl_comparison,
)
from src.profile_tools import read_profile
from src.runup_models import MODEL_CITATIONS, MODEL_ORDER, RunupInputs, compute_runup

# ZMPS (Zero Mareografico di Punta della Salute) lies 0.2356 m above the Genova 1942 zero:
# level above G42 = level above ZMPS - 0.2356 m
ZMPS_TO_G42 = 0.2356
REF_ZMPS = "ZMPS (Venice tide-gauge zero)"
REF_G42 = "Genova 1942 (same as the transects)"


def compute_risk_status(results_df: pd.DataFrame, include_swl: bool, threshold: float):
    compare_col = "Total water level [m]" if include_swl else "Runup [m]"
    values = results_df[compare_col].to_numpy(dtype=float)

    mean_val = float(np.mean(values))
    std_val = float(np.std(values, ddof=0))
    max_val = float(np.max(values))

    if threshold > max_val:
        return (
            "green",
            "GREEN",
            f"The critical threshold ({threshold:.2f} m) is above all model outputs.",
        )
    if threshold > mean_val + std_val:
        return (
            "#d8b400",
            "YELLOW",
            f"The threshold ({threshold:.2f} m) is exceeded by some individual models, but remains above the mean + 1 SD level.",
        )
    if threshold > mean_val - std_val:
        return (
            "orange",
            "ORANGE",
            f"The threshold ({threshold:.2f} m) lies within the mean ± 1 SD range of the model outputs.",
        )
    return (
        "red",
        "RED",
        f"The threshold ({threshold:.2f} m) is below the mean - 1 SD level, indicating robust exceedance across the model spread.",
    )


st.title("Manual calculator")

st.info(
    "Use this page to estimate wave runup and, optionally, total water level for a single "
    "user-defined scenario. Enter representative values for significant wave height, peak wave period, "
    f"and beach slope. All {len(MODEL_ORDER)} empirical runup models available in py-wave-runup are computed "
    "and compared. You can add the water level of the event (tide + storm surge), a sea-level-rise "
    "scenario, a critical elevation threshold, and a transect file to see the result on the beach. "
    "Hs and Tp can be sent here from an event chosen in the Wave Explorer."
)

with st.sidebar:
    st.header("Manual inputs")

    event = st.session_state.get("mc_event")
    if event:
        st.info(
            f"**Event from the Wave Explorer**  \n{event['label']}  \n"
            f"Hs = {event['hs']:.2f} m, Tp = {event['tp']:.1f} s"
        )
        if st.button("Clear event", key="mc_clear_event"):
            del st.session_state["mc_event"]
            st.rerun()

    hs = st.number_input(
        "Significant wave height Hs [m]",
        min_value=0.001,
        value=float(event["hs"]) if event else 1.5,
        step=0.1,
        format="%.3f",
        help="Representative offshore or nearshore significant wave height for the scenario being analysed.",
    )

    tp = st.number_input(
        "Wave period Tp [s]",
        min_value=0.001,
        value=float(event["tp"]) if event else 8.0,
        step=0.1,
        format="%.3f",
        help="Representative peak wave period associated with Hs.",
    )

    slope = st.number_input(
        "Beach slope beta [-]",
        min_value=0.001,
        max_value=0.999,
        value=0.05,
        step=0.005,
        format="%.3f",
        help="Beach-face slope entered as a decimal, for example 0.05 = 5%.",
    )

    include_swl = st.checkbox(
        "Include tide + storm surge (eta)",
        value=False,
        help="Enable this if you want to add a still-water-level offset to runup.",
    )

    swl = 0.0
    if include_swl:
        level_ref = st.radio(
            "The water level you found is referred to",
            [REF_ZMPS, REF_G42],
            help=(
                "Venice water levels (Comune di Venezia, ISPRA, news) are usually given in cm above "
                "ZMPS, the zero of the Punta della Salute tide gauge. The Cavallino transects and the "
                "LiDAR are in Genova 1942, so the level must be converted before it is added to runup. "
                "Since 2020, when MOSE is closed, the gauges inside the lagoon do not record the sea: "
                "use a station at sea (e.g. the CNR 'Acqua Alta' platform)."
            ),
        )
        level_cm = st.number_input(
            "Peak water level (tide + storm surge) [cm]",
            value=0.0,
            step=1.0,
            format="%.1f",
            help="Still water level at the peak of the event, as reported, in centimetres.",
        )
        swl = level_cm / 100.0 - (ZMPS_TO_G42 if level_ref == REF_ZMPS else 0.0)
        if level_ref == REF_ZMPS:
            st.caption(
                f"{level_cm:.0f} cm above ZMPS = {level_cm / 100:.3f} − {ZMPS_TO_G42} = "
                f"**{swl:.3f} m above Genova 1942** (used as eta)."
            )
        else:
            st.caption(f"eta = **{swl:.3f} m above Genova 1942**.")

    include_slr = st.checkbox(
        "Add sea-level rise (IPCC scenario)",
        value=False,
        help="Model the same event on a higher sea: the sea-level rise is added to the water level of the event.",
    )
    slr = 0.0
    slr_label = ""
    if include_slr:
        slr_label = st.text_input(
            "Scenario",
            placeholder="e.g. SSP2-4.5, 2100, median",
            help="Write which scenario, year and percentile the value comes from: it is printed with the results.",
        )
        slr = st.number_input(
            "Sea-level rise to add [m]",
            value=0.0,
            step=0.05,
            format="%.2f",
            help=(
                "Look it up yourself, for example in the NASA / IPCC AR6 Sea Level Projection Tool at the "
                "Venezia tide gauge (its projections include the local land subsidence). AR6 values are "
                "relative to the 1995-2014 average sea level."
            ),
        )

    include_threshold = st.checkbox(
        "Include critical elevation threshold",
        value=False,
        help="Enable this to compare modelled elevations against a user-defined critical level.",
    )

    threshold = None
    if include_threshold:
        threshold = st.number_input(
            "Critical elevation threshold [m]",
            value=2.0,
            step=0.1,
            format="%.3f",
            help="Critical elevation used for a qualitative traffic-light style risk interpretation.",
        )

    with st.expander("Advanced: bed roughness"):
        roughness = st.number_input(
            "Bed roughness r [m]",
            min_value=0.0,
            value=0.001,
            step=0.0005,
            format="%.4f",
            help=(
                "Hydraulic roughness length, only used by the Power et al. (2019) model. "
                "Can be approximated as r = 2.5 x D50 (median grain size). "
                "The default of 0.001 m is representative of a fine-to-medium sand beach."
            ),
        )

    uploaded_profile = st.file_uploader(
        "Upload a transect file (.csv, .txt, .dat)",
        type=["csv", "txt", "dat"],
        help=(
            "Optional. Download your transect (T01.csv ... T15.csv) from the transects/ folder of the "
            "course repository, or use your own profile. First column: cross-shore distance from the "
            "seaward end [m]; second column: elevation [m, Genova 1942]."
        ),
    )

    calculate = st.button("Calculate", type="primary", use_container_width=True)

# Streamlit reruns this whole script on every widget interaction, including clicking a
# download button further down the page. A plain st.button() only reads True on the exact
# rerun where it was clicked, so gating everything on "calculate" directly would wipe the
# page as soon as a download button (or any other widget) triggers the next rerun. Instead,
# the results of clicking Calculate are cached in session_state, and the rest of the page
# is gated on "do we have a cached result" rather than "was Calculate just clicked".
TWL_COL = "Total water level [m]"
SLR_COL = "Total water level + sea-level rise [m]"

if calculate:
    profile_df = read_profile(uploaded_profile)

    values = RunupInputs(hs=hs, tp=tp, slope=slope, swl=swl, r=roughness)
    runup_results = compute_runup(values)
    has_twl = include_swl or include_slr

    rows = []
    for model in MODEL_ORDER:
        runup = runup_results.get(model, np.nan)
        if np.isfinite(runup):
            row = {"Model": model, "Runup [m]": round(float(runup), 3)}
            if has_twl:
                row[TWL_COL] = round(float(runup + swl), 3)
            if include_slr:
                row[SLR_COL] = round(float(runup + swl + slr), 3)
            rows.append(row)

    results_df = pd.DataFrame(rows)

    if results_df.empty:
        st.warning("No model returned a valid result.")
        st.stop()

    st.session_state["mc_results_df"] = results_df
    st.session_state["mc_profile_df"] = profile_df
    st.session_state["mc_inputs"] = {
        "hs": hs,
        "tp": tp,
        "slope": slope,
        "swl": swl,
        "include_swl": include_swl,
        "include_slr": include_slr,
        "slr": slr,
        "slr_label": slr_label.strip(),
        "include_threshold": include_threshold,
        "threshold": threshold,
        "event": dict(event) if event else None,
        "profile_name": getattr(uploaded_profile, "name", None),
    }

if "mc_results_df" not in st.session_state:
    st.info("Set the inputs in the sidebar and click Calculate.")
    st.stop()

results_df = st.session_state["mc_results_df"]
profile_df = st.session_state["mc_profile_df"]
cached = st.session_state["mc_inputs"]
hs = cached["hs"]
tp = cached["tp"]
slope = cached["slope"]
swl = cached["swl"]
include_swl = cached["include_swl"]
include_slr = cached.get("include_slr", False)
slr = cached.get("slr", 0.0)
slr_label = cached.get("slr_label", "") or "sea-level rise scenario"
include_threshold = cached["include_threshold"]
threshold = cached["threshold"]
event = cached.get("event")
profile_name = cached.get("profile_name")
has_twl = TWL_COL in results_df.columns

# -----------------------------------------------------------------------
# Results
# -----------------------------------------------------------------------
st.subheader("Results")

lines = []
if event:
    lines.append(f"Event: {event['label']} (Wave Explorer point {event['point']}).")
lines.append(f"Waves and beach: Hs = {hs:.2f} m, Tp = {tp:.2f} s, beta = {slope:.3f}.")
if include_swl:
    lines.append(f"Water level of the event (tide + storm surge): eta = {swl:.3f} m above Genova 1942.")
else:
    lines.append("Water level of the event not included (eta = 0).")
if include_slr:
    lines.append(f"Sea-level rise: +{slr:.2f} m ({slr_label}).")
if profile_name:
    lines.append(f"Transect: {profile_name}.")
st.caption("  \n".join(lines))

n_missing = len(MODEL_ORDER) - len(results_df)
if n_missing:
    st.caption(
        f"{len(results_df)} of {len(MODEL_ORDER)} models returned a valid result for this scenario "
        f"({n_missing} did not, typically because the input falls outside that model's calibration range)."
    )

level_cols = ["Runup [m]"] + ([TWL_COL] if has_twl else []) + ([SLR_COL] if include_slr else [])
metric_names = {
    "Runup [m]": "Runup R2%",
    TWL_COL: "Total water level, event",
    SLR_COL: "Total water level, with sea-level rise",
}
mcols = st.columns(len(level_cols))
for col, name in zip(mcols, level_cols):
    v = results_df[name].to_numpy(dtype=float)
    col.metric(f"{metric_names[name]} (mean of models)", f"{v.mean():.2f} m", help=f"Standard deviation across models: {v.std():.2f} m")
if has_twl:
    st.caption(
        "Total water levels are elevations above Genova 1942, like the transects and the LiDAR: "
        "the mean is the level to use for the flood map in QGIS."
    )

display_df = results_df[["Model"] + level_cols]
st.dataframe(display_df, use_container_width=True, hide_index=True)


def show_figure(plot_df: pd.DataFrame, title: str, png_name: str):
    """Draw the model comparison (and the profile, if any) for one set of levels."""
    risk_color = risk_label = risk_text = None
    if include_threshold and threshold is not None:
        risk_color, risk_label, risk_text = compute_risk_status(plot_df, TWL_COL in plot_df.columns, float(threshold))

    st.subheader(title)
    fig = None
    if profile_df is not None:
        st.caption(
            "Left: model-by-model comparison. Right: the transect with the individual modelled elevations, "
            "their mean and the ±1 standard deviation range, on the same vertical scale."
        )
        try:
            fig = plot_profile_and_runup_bars(
                profile_df, plot_df, threshold=threshold if include_threshold else None
            )
        except Exception as e:
            st.warning(f"Could not plot the beach profile: {e}")
    if fig is None:
        st.caption(
            "Model-by-model comparison. When a water level is included, the darker bar is runup and the "
            "lighter extension is the water level added to it."
        )
        fig = plot_runup_twl_comparison(
            plot_df,
            threshold=threshold if include_threshold else None,
            risk_color=risk_color,
            risk_label=risk_label,
        )
    png = fig_to_png_bytes(fig)
    st.pyplot(fig, clear_figure=False, use_container_width=False)
    if risk_text:
        st.markdown(
            f"<div style='padding:0.6rem 0.8rem;border-radius:0.5rem;background:{risk_color};color:white;font-weight:600;'>{risk_text}</div>",
            unsafe_allow_html=True,
        )
    st.download_button(
        "Download this figure (PNG)",
        data=png,
        file_name=png_name,
        mime="image/png",
        key=f"dl_{png_name}",
    )


base_cols = ["Model", "Runup [m]"] + ([TWL_COL] if has_twl else [])
show_figure(
    results_df[base_cols],
    "The event" if not include_slr else "The event, with today's sea level",
    "runup_event.png",
)

if include_slr:
    future_df = results_df[["Model", "Runup [m]"]].copy()
    future_df[TWL_COL] = results_df[SLR_COL]
    show_figure(future_df, f"The same event with sea-level rise: +{slr:.2f} m ({slr_label})", "runup_event_slr.png")

if include_threshold and threshold is not None:
    st.markdown(
        f"""
**Threshold interpretation.** The dashed red line marks the critical elevation threshold ({threshold:.2f} m).
Green = threshold above all model outputs.
Yellow = threshold exceeded by some individual models only.
Orange = threshold lies within the mean ± 1 SD model range.
Red = threshold below mean - 1 SD, indicating robust exceedance.
"""
    )

# -----------------------------------------------------------------------
# Downloads
# -----------------------------------------------------------------------
st.subheader("Download the results")

export_df = display_df.copy()
export_df["Hs [m]"] = hs
export_df["Tp [s]"] = tp
export_df["beta"] = slope
export_df["eta [m G42]"] = swl
if include_slr:
    export_df["sea-level rise [m]"] = slr
    export_df["scenario"] = slr_label
if event:
    export_df["event"] = event["label"]
if profile_name:
    export_df["transect"] = profile_name

st.download_button(
    "Download results table (CSV)",
    data=export_df.to_csv(index=False).encode("utf-8"),
    file_name="runup_results.csv",
    mime="text/csv",
)
st.caption("The CSV contains the results of every model and, in the last columns, all the inputs you used.")

# -----------------------------------------------------------------------
# Citations
# -----------------------------------------------------------------------
st.subheader("References")
st.caption("Citations for the empirical models that returned a valid result for this scenario.")

for model_name in results_df["Model"]:
    citation = MODEL_CITATIONS.get(model_name)
    if citation:
        st.markdown(citation)
