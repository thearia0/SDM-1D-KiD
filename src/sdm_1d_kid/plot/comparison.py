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
def plot_thermodynamics(cleo_ds, pysdm_ds, figtitlelabel=""):
    """Colourmaps (time, height) of the ensemble mean of thermodynamic variables for
    Cleo (left), PySDM (middle) and their difference, Cleo - PySDM (right).

    Each variable has the same colour scale for Cleo and PySDM. For the difference,
    PySDM is linearly interpolated onto Cleo's (time, height) points in case the
    output times or gridbox centres of the two models don't co-incide exactly.
    """
    import matplotlib.pyplot as plt
    import numpy as np

    from sdm_1d_kid.plot.plot_helpers import (
        get_label,
        mark_unavailable,
        plot_ensemble_colourmap,
    )

    variables = {  # variable name: colour map for the Cleo and PySDM columns
        "theta": "viridis",
        "wvel": "RdBu_r",  # diverging, centred on w = 0
        "temp": "viridis",
        "rho_dry": "viridis",
        "press_dry": "viridis",
    }

    cleo_ds = cleo_ds.assign_coords(height=cleo_ds.height / 1000)  # [km]
    pysdm_ds = pysdm_ds.assign_coords(height=pysdm_ds.height / 1000)  # [km]
    coord_differs = [
        c for c in ("time", "height") if not cleo_ds[c].equals(pysdm_ds[c])
    ]
    if coord_differs:
        logger.warning(
            f"Cleo and PySDM {' and '.join(coord_differs)} coords differ, so PySDM is "
            "interpolated onto Cleo's coords for the difference plots"
        )

    fig, axs = plt.subplots(
        nrows=len(variables),
        ncols=3,
        figsize=(18, 18),
        sharex=True,
        sharey=True,
        gridspec_kw={"wspace": 0.45, "hspace": 0.25},
    )

    for row, (name, cmap) in enumerate(variables.items()):
        if name not in cleo_ds or name not in pysdm_ds:
            for ax in axs[row]:
                mark_unavailable(ax, name)
            continue

        units = cleo_ds[name].attrs.get("units", "")
        long_name = cleo_ds[name].attrs.get("long_name", name)
        cleo = cleo_ds[name].mean("ensemble").compute()
        pysdm = pysdm_ds[name].mean("ensemble").compute()
        diff = cleo - pysdm.interp(time=cleo.time, height=cleo.height)

        ### --- Cleo and PySDM with the same colour scale --- ###
        vmin = float(min(cleo.min(), pysdm.min()))
        vmax = float(max(cleo.max(), pysdm.max()))
        if name == "wvel":  # symmetric about zero
            vmax = max(abs(vmin), abs(vmax))
            vmin = -vmax
        for ax, da in zip(axs[row, :2], (cleo, pysdm)):
            plot_ensemble_colourmap(
                ax, da, f"mean / {units}", cmap=cmap, vmin=vmin, vmax=vmax
            )

        ### --- difference, symmetric about zero --- ###
        if name == "wvel":
            dmax = 0.001
        else:
            dmax = 1e-4 * float(np.abs(cleo).mean())
        plot_ensemble_colourmap(
            axs[row, 2],
            diff,
            f"difference / {units}",
            cmap="RdBu_r",
            vmin=-dmax,
            vmax=dmax,
        )
        logger.info(f"{name} max difference = {float(np.abs(diff).max())} {units}")

        for ax, model in zip(axs[row], ("Cleo", "PySDM", "Cleo - PySDM")):
            ax.set_title(f"{model}: {long_name}")
            ax.set_xlabel("")
            ax.set_ylabel("")

    ### --- same time and height axes limits for all plots (axes are shared) --- ###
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

    fig.suptitle(f"KiD Thermodynamics {figtitlelabel}".strip(), y=0.92)

    return fig
