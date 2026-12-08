"""
Copyright (c) 2026 MPI-M, Clara Bayley


----- SDM-1D-KiD -----
File: comparison.py
Project: plot
Created Date: Monday 7th December 2026
Author: Clara Bayley (CB)
Additional Contributors:
-----
License: BSD 3-Clause "New" or "Revised" License
https://opensource.org/licenses/BSD-3-Clause
-----
File Description:
Plot comparison of Cleo and PySDM post-processed datasets for an ensemble of
(one or more) runs of 1-D kid test case.
"""

# %% ---------------------------- GLOBAL IMPORTS ----------------------------- #
import logging

logger = logging.getLogger(__name__)


# %% ------------------------- FUNCTION DEFINITIONS -------------------------- #
def plot_cleo_pysdm_difference(axs, cleo_ds, pysdm_ds, name, cmap, dmax_percent=0.01):
    """Colourmaps (time, height) of the ensemble mean of a thermodynamic variable
    for Cleo (left), PySDM (middle) and their difference, Cleo - PySDM (right).

    Each variable has the same colour scale for Cleo and PySDM. For the difference,
    PySDM is linearly interpolated onto Cleo's (time, height) points in case the
    output times or gridbox centres of the two models don't co-incide exactly.
    """
    import numpy as np

    from sdm_1d_kid.plot.plot_helpers import (
        mark_unavailable,
        plot_ensemble_colourmap,
    )

    cleo_ds = cleo_ds.assign_coords(height=cleo_ds.height / 1000)  # [km]
    pysdm_ds = pysdm_ds.assign_coords(height=pysdm_ds.height / 1000)  # [km]

    if name not in cleo_ds or name not in pysdm_ds:
        for ax in axs:
            mark_unavailable(ax, name)
        return

    cleo = cleo_ds[name].mean("ensemble").compute()
    pysdm = pysdm_ds[name].mean("ensemble").compute()
    diff = cleo - pysdm.interp(time=cleo.time, height=cleo.height)
    units = cleo_ds[name].attrs.get("units", "")
    long_name = cleo_ds[name].attrs.get("long_name", name)

    ### --- Cleo and PySDM with the same colour scale --- ###
    vmin = float(min(cleo.min(), pysdm.min()))
    vmax = float(max(cleo.max(), pysdm.max()))
    if name == "wvel":  # cmap symmetric about zero
        vmax = max(abs(vmin), abs(vmax))
        vmin = -vmax

    for ax, da in zip(axs[:2], (cleo, pysdm)):
        plot_ensemble_colourmap(
            ax, da, f"mean / {units}", cmap=cmap, vmin=vmin, vmax=vmax
        )

    ### --- difference, symmetric about zero --- ###
    mean = float(np.abs(cleo).where(cleo != 0).mean())
    dmax = dmax_percent / 100 * mean
    plot_ensemble_colourmap(
        axs[2],
        diff,
        f"difference / {units}",
        cmap="RdBu_r",
        vmin=-dmax,
        vmax=dmax,
    )
    logger.info(
        f"{name} max difference = {float(np.abs(diff).max()):.3g} {units} "
        f"({float(np.abs(diff).max()) / mean * 100:.3g}% relative to mean)"
    )

    for ax, model in zip(axs, ("Cleo", "PySDM", "Cleo - PySDM")):
        ax.set_title(f"{model}:\n{long_name}")
        ax.set_xlabel("")
        ax.set_ylabel("")


def generic_thermodynamics_comparison_plot(
    cleo_ds, pysdm_ds, variables, figsize=(18, 18), figtitle=None
):
    """calls plot_cleo_pysdm_difference for 'variables', variables is dict with
    each variable to plot and their dmax_percent values.
    """
    import matplotlib.pyplot as plt

    from sdm_1d_kid.plot.plot_helpers import (
        get_label,
    )

    ### --- check coords for plot --- ###
    coord_differs = [
        c for c in ("time", "height") if not cleo_ds[c].equals(pysdm_ds[c])
    ]
    if coord_differs:
        logger.warning(
            f"Cleo and PySDM {' and '.join(coord_differs)} coords differ, so PySDM is "
            "interpolated onto Cleo's coords for the difference plots"
        )

    ### --- plot variables in each row of figure --- ###
    fig, axs = plt.subplots(
        nrows=len(variables),
        ncols=3,
        figsize=figsize,
        sharex=True,
        sharey=True,
        gridspec_kw={"wspace": 0.45, "hspace": 0.25},
    )
    for row, (name, plotting) in enumerate(variables.items()):
        cmap, dmax_percent = plotting
        plot_cleo_pysdm_difference(
            axs[row], cleo_ds, pysdm_ds, name, cmap, dmax_percent=dmax_percent
        )

    ### --- same time and height axes for all plots (axes are shared) --- ###
    tmax = max(float(cleo_ds.time.max()), float(pysdm_ds.time.max()))
    zmax = float(cleo_ds.height_upper.max()) / 1000  # [km]
    axs[0, 0].set_xlim([0.0, tmax])
    axs[0, 0].set_ylim([0.0, zmax])
    for ax in axs[:, 0]:
        ax.set_ylabel("height / km")
    for ax in axs[-1]:
        ax.set_xlabel(get_label(cleo_ds.time))
    for ax, letter in zip(axs.flatten(), "abcdefghijklmno"):
        ax.set_title(f"{letter})", loc="left", fontweight="bold")

    if figtitle:
        fig.suptitle(figtitle, y=0.92)

    return fig, axs


def plot_dry_thermodynamics(cleo_ds, pysdm_ds, figtitlelabel=""):
    """calls plot_cleo_pysdm_difference (via generic_thermodynamics_comparison_plot)
    for theta_dry, wvel, temp., dry air pressure and dry air density - all
    variables which should be constant in time, apart from wvel
    (prescribed sinusoid over time).
    """
    variables = {  # variable name: [cmap, dmax_percent]
        "theta_dry": ["plasma", 0.001],
        "wvel": ["bwr", 0.03],  # cmap symmetric about zero
        "temp": ["plasma", 0.005],
        "rho_dry": ["PuBuGn", 0.01],
        "press_dry": ["PuBuGn", 0.01],
    }
    figtitle = f"KiD Dry Thermodynamics {figtitlelabel}".strip()
    return generic_thermodynamics_comparison_plot(
        cleo_ds, pysdm_ds, variables, figsize=(18, 18), figtitle=figtitle
    )[0]


def plot_moist_thermodynamics(cleo_ds, pysdm_ds, figtitlelabel=""):
    """calls plot_cleo_pysdm_difference for moist thermodynamics variables
    (theta, relative humidity, qvap, qliq) - all variables which change over
    time.
    """
    variables = {  # variable name: [cmap, dmax_percent]
        "theta": ["plasma", 0.01],
        "relh": ["YlGnBu", 1],
        "qvap": ["YlGnBu", 1],
        "qliq": ["YlGnBu", 100.0],
    }
    figtitle = f"KiD Moist Thermodynamics {figtitlelabel}".strip()
    fig, axs = generic_thermodynamics_comparison_plot(
        cleo_ds, pysdm_ds, variables, figsize=(18, 18), figtitle=figtitle
    )
    for ax in axs.flatten():
        ax.axhline(0.7, color="grey", linestyle="--", linewidth=0.8)  # 700 m [km]
    return fig


def plot_surface_precipitation(cleo_ds, pysdm_ds, figtitlelabel=""):
    """Time series of surface precipitation for Cleo and PySDM (left) and their
    difference, Cleo - PySDM (right): (a, b) rate, (c, d) centred rolling mean of the rate
    and (e, f) accumulated precipitation.

    Left: lines are the ensemble mean and shading the minimum to maximum across ensemble
    members. Right: difference of the ensemble means, with PySDM linearly interpolated onto
    Cleo's times in case the output times of the two models don't coincide exactly.
    """
    import matplotlib.pyplot as plt

    from sdm_1d_kid.plot.plot_helpers import (
        get_label,
        mark_unavailable,
        plot_ensemble_line,
    )

    variables = {  # variable name: y label
        "surfprecip_rate": "surface precip. rate",
        "surfprecip_rolling": "rolling mean\nsurface precip. rate",
        "surfprecip_cumulative": "accumulated\nsurface precip.",
    }
    models = {"Cleo": (cleo_ds, "C0"), "PySDM": (pysdm_ds, "C1")}

    fig, axs = plt.subplots(
        nrows=len(variables),
        ncols=2,
        figsize=(12, 10),
        sharex=True,
        gridspec_kw={"wspace": 0.35},
    )

    for row, (name, ylabel) in enumerate(variables.items()):
        ax_models, ax_diff = axs[row]
        if name not in cleo_ds or name not in pysdm_ds:
            mark_unavailable(ax_models, name)
            mark_unavailable(ax_diff, name)
            continue
        units = cleo_ds[name].attrs.get("units", "")

        ### --- Cleo and PySDM --- ###
        for model, (ds, colour) in models.items():
            plot_ensemble_line(
                ax_models, ds.time, ds[name], "time", color=colour, label=model
            )
        ax_models.set_ylabel(f"{ylabel}\n/ {units}")

        ### --- difference of ensemble means --- ###
        cleo = cleo_ds[name].mean("ensemble")
        pysdm = pysdm_ds[name].mean("ensemble").interp(time=cleo_ds.time)
        ax_diff.plot(cleo_ds.time, cleo - pysdm, color="grey")
        ax_diff.axhline(0.0, color="grey", linestyle="--", linewidth=0.8)
        ax_diff.set_ylabel(f"Cleo - PySDM\n/ {units}")

    ### --- same time axis for all plots (axes are shared) --- ###
    tmax = max(float(cleo_ds.time.max()), float(pysdm_ds.time.max()))
    axs[0, 0].set_xlim([0.0, tmax])
    for ax in axs[-1]:
        ax.set_xlabel(get_label(cleo_ds.time))
    axs[0, 0].legend(loc="upper left")
    for ax, letter in zip(axs.flatten(), "abcdef"):
        ax.set_title(f"{letter})", loc="left", fontweight="bold")

    axs[0, 0].set_ylim([0.0, 10.0])
    axs[0, 1].set_ylim([-5.0, 5.0])

    axs[1, 0].set_ylim([0.0, 4.0])
    axs[1, 1].set_ylim([-4.0, 4.0])

    axs[2, 0].set_ylim([0.0, 0.8])
    axs[2, 1].set_ylim([-0.5, 0.5])

    fig.suptitle(f"KiD Surface Precipitation {figtitlelabel}".strip(), y=0.95)

    return fig


def plot_hill_precip(cleo_ds, pysdm_ds, figtitlelabel=""):
    """Time series for Cleo and PySDM like (one column of) Figures 3/4 of Hill et al. (2023):
    (a) liquid water path,
    (b) surface precipitation rate,
    (c) mean in-cloud droplet number concentration,
    (d) mean volume diameter, D_vol, and
    (e) its standard deviation, sigma, at 700 m (just above cloud base).

    Lines are the ensemble mean and shading the minimum to maximum across ensemble members.
    The in-cloud mean of N_d is over the gridboxes with N_d > 0, i.e. where
    LWC > 1e-5 kg m^-3, as in Hill et al. (2023) (numconc_d is zero outside cloud).
    """
    import matplotlib.pyplot as plt

    from sdm_1d_kid.plot.plot_helpers import (
        get_label,
        mark_unavailable,
        plot_ensemble_line,
    )

    height_dvol = 700.0  # height of D_vol and sigma, as in Hill et al. (2023) [m]

    def incloud_mean_numconc(ds):
        return ds.numconc_d.where(ds.numconc_d > 0.0).mean("height")

    def at_dvol_height(da):
        return da.sel(height=height_dvol, method="nearest")

    # rolling mean of surface precipitation rate if both models have it, else raw rate
    is_rolling = all("surfprecip_rolling" in ds for ds in (cleo_ds, pysdm_ds))
    precip = "surfprecip_rolling" if is_rolling else "surfprecip_rate"
    precip_label = (
        "rolling mean\nsurface precip. rate" if is_rolling else "surface precip. rate"
    )

    rows = [  # (variable required, function of dataset to plot, time dim, y label)
        (["lwp"], lambda ds: ds.lwp, "time", "LWP"),
        ([precip], lambda ds: ds[precip], "time", precip_label),
        (["numconc_d"], incloud_mean_numconc, "time_sds", "in-cloud mean $N_d$"),
        (
            ["dvol"],
            lambda ds: at_dvol_height(ds.dvol),
            "time_sds",
            f"$D_{{vol}}$ at {height_dvol:.0f} m",
        ),
        (
            ["dvol_sigma"],
            lambda ds: at_dvol_height(ds.dvol_sigma),
            "time_sds",
            f"$\\sigma$ at {height_dvol:.0f} m",
        ),
    ]
    models = {"Cleo": (cleo_ds, "C0"), "PySDM": (pysdm_ds, "C1")}

    for name, (ds, _) in models.items():
        z = float(ds.height.sel(height=height_dvol, method="nearest"))
        logger.info(f"{name} D_vol and sigma plotted at height = {z} m")

    fig, axs = plt.subplots(nrows=len(rows), ncols=1, figsize=(6, 12), sharex=True)

    for ax, (required, get_da, dim, ylabel) in zip(axs, rows):
        is_available = all(v in ds for ds, _ in models.values() for v in required)
        if not is_available:
            mark_unavailable(ax, ", ".join(required))
            continue

        for model, (ds, colour) in models.items():
            da = get_da(ds)
            plot_ensemble_line(ax, ds[dim], da, dim, color=colour, label=model)
        units = cleo_ds[required[0]].attrs.get("units", "")
        ax.set_ylabel(f"{ylabel}\n/ {units}" if units else ylabel)

    ### --- same time axis for all plots (axes are shared) --- ###
    tmax = max(float(cleo_ds.time.max()), float(pysdm_ds.time.max()))
    axs[0].set_xlim([0.0, tmax])
    axs[-1].set_xlabel(get_label(cleo_ds.time))
    axs[0].legend(loc="upper left")
    for ax, letter in zip(axs, "abcde"):
        ax.set_title(f"{letter})", loc="left", fontweight="bold")
    axs[0].set_ylim([0.0, 2])
    axs[1].set_ylim([0.0, 5])
    axs[2].set_ylim([0.0, 60])
    axs[3].set_ylim([10, 2.5e3])
    axs[4].set_ylim([1, 2e3])
    for ax in axs[3:]:
        ax.set_yscale("log")

    fig.suptitle(
        f"Column of KiD Hill et al. (2023) Fig. 3/4 {figtitlelabel}".strip(), y=0.92
    )

    return fig
