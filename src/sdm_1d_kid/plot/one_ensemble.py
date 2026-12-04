"""
Copyright (c) 2026 MPI-M, Clara Bayley


----- SDM-1D-KiD -----
File: one_ensemble.py
Project: plot
Created Date: Friday 4th December 2026
Author: Clara Bayley (CB)
Additional Contributors:
-----
License: BSD 3-Clause "New" or "Revised" License
https://opensource.org/licenses/BSD-3-Clause
-----
File Description:
Plot basic results from the post-processed dataset of an ensemble of
(one or more) runs of 1-D kid test case.
"""

# %% ---------------------------- GLOBAL IMPORTS ----------------------------- #
import logging

logger = logging.getLogger(__name__)


# %% ------------------------- FUNCTION DEFINITIONS -------------------------- #
def parse_arguments():
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "ensemble_dataset",
        type=Path,
        help="Path to post-processed ensemble .zarr dataset",
    )
    parser.add_argument(
        "--model_name",
        type=str,
        default="",
        help="Name of model, e.g. 'Cleo', 'PySDM' or 'bulk scheme'",
    )
    parser.add_argument(
        "--savefigpath",
        type=Path,
        default=None,
        help="Path to directory to save figures in",
    )
    return parser.parse_args()


def open_ensemble_dataset(ensemble_dataset):
    """Open (lazily) the post-processed ensemble dataset written by
    sdm_1d_kid.[model].postprocess.main. Exclude dataset from
    reservoir below surface"""
    import xarray as xr

    ds = xr.open_zarr(ensemble_dataset)
    ds = ds.isel(height=(ds.height_lower >= 0.0).values)
    return ds


def label(da, units=None):
    """Axis label from the "long_name" and "units" attributes of a DataArray."""
    units = da.attrs.get("units", "") if units is None else units
    return f"{da.attrs.get('long_name', da.name)} / {units}"


def select_heights(ds):
    """Indexes of the gridboxes at the surface, middle and top of the domain.

    The surface gridbox is the lowest gridbox above the ground (i.e. excluding any
    reservoir gridboxes below 0 m), the middle gridbox is the one closest to half-way
    between the surface and the top of the domain, and the top gridbox is the highest.

    Returns:
        dict: {"surface": index, "middle": index, "top": index} along "height".
    """
    import numpy as np

    height = ds.height.values
    is_above_ground = ds.height_lower.values >= 0.0
    isurf = int(np.flatnonzero(is_above_ground)[0])
    itop = int(np.argmax(height))
    zmid = (ds.height_lower.values[isurf] + ds.height_upper.values[itop]) / 2
    imid = int(np.argmin(np.abs(height - zmid)))
    return {"surface": isurf, "middle": imid, "top": itop}


def plot_ensemble_profile(ax, da, height, **kwargs):
    """Plot ensemble mean of 'da' (dims: ensemble, height) against height, with
    shading for the minimum to maximum across ensemble members."""
    mean = da.mean("ensemble")
    (line,) = ax.plot(mean, height, **kwargs)
    ax.fill_betweenx(
        height,
        da.min("ensemble"),
        da.max("ensemble"),
        color=line.get_color(),
        alpha=0.3,
        linewidth=0,
    )


def plot_ensemble_line(ax, x, da, dim, step=None, **kwargs):
    """Plot ensemble mean of 'da' (dims: ensemble, dim) against x, with shading for
    the minimum to maximum across ensemble members."""
    da = da.transpose("ensemble", dim)
    mean = da.mean("ensemble")
    if step is not None:
        (line,) = ax.step(x, mean, where=step, **kwargs)
    else:
        (line,) = ax.plot(x, mean, **kwargs)
    ax.fill_between(
        x,
        da.min("ensemble"),
        da.max("ensemble"),
        step=step,
        color=line.get_color(),
        alpha=0.3,
        linewidth=0,
    )


def plot_initial_conditions(ds, model_name):
    import matplotlib.pyplot as plt

    ds0 = ds.isel(time=0)
    ds0_sds = ds.isel(time_sds=0)
    assert float(ds0.time) == float(ds0_sds.time_sds), (
        "first superdroplet diagnostics time is not the initial time"
    )
    height = ds.height / 1000  # [km]
    radius = ds.radius_bin * 1e6  # [um]
    heights = select_heights(ds)

    fig = plt.figure(figsize=(12, 14))
    gs = fig.add_gridspec(nrows=3, ncols=6)
    axs = [
        fig.add_subplot(gs[row, 2 * col : 2 * col + 2])
        for row in range(2)
        for col in range(3)
    ]
    axs += [fig.add_subplot(gs[2, :3]), fig.add_subplot(gs[2, 3:])]

    color_const = "darkblue"  # colour for variables that stay constant in time
    color_change = "brown"  # colour for variables that change over time

    lines4heights = ["-", "-.", ":"]

    ### --- vertical profiles --- ###
    ### a) potential temperature and dry-air potential temperature profiles
    ax = axs[0]
    plot_ensemble_profile(ax, ds0.theta, height, label=r"$\theta$", color=color_change)
    plot_ensemble_profile(
        ax, ds0.theta_dry, height, label=r"$\theta_{\rm dry}$", color=color_const
    )
    ax.set_xlabel(f"potential temperature / {ds.theta.attrs['units']}")
    ax.legend()

    ### b) water vapour mass mixing ratio profile
    ax = axs[1]
    plot_ensemble_profile(ax, ds0.qvap, height, color=color_change)
    ax.set_xlabel(label(ds.qvap))

    ### c) temperature profile
    ax = axs[2]
    plot_ensemble_profile(ax, ds0.temp, height, color=color_const)
    ax.set_xlabel(label(ds.temp))

    ### d) moist and dry air density profiles
    ax = axs[3]
    plot_ensemble_profile(ax, ds0.rho, height, label="moist air", color=color_change)
    plot_ensemble_profile(ax, ds0.rho_dry, height, label="dry air", color=color_const)
    ax.set_xlabel(f"density / {ds.rho.attrs['units']}")
    ax.legend()

    ### e) pressure and partial pressures of dry air profiles
    ax = axs[4]
    plot_ensemble_profile(ax, ds0.press, height, label="total", color=color_change)
    plot_ensemble_profile(ax, ds0.press_dry, height, label="dry air", color=color_const)
    ax.set_xlabel(f"pressure / {ds.press.attrs['units']}")
    ax.legend()

    for ax in axs[:5]:
        ax.set_ylabel("height / km")
        ax.set_ylim([0.0, float(ds.height_upper.max()) / 1000])

    ### --- f) time series of vertical wind velocity --- ###
    ax = axs[5]
    for (name, i), ls in zip(heights.items(), lines4heights):
        plot_ensemble_line(
            ax,
            ds.time,
            ds.wvel.isel(height=i),
            "time",
            color="black",
            label=f"{name} ({height.values[i]:.2f} km)",
            linestyle=ls,
        )
    ax.set_xlim([0, 1000])
    ax.set_xlabel(label(ds.time))
    ax.set_ylabel(label(ds.wvel))
    ax.legend()

    ### --- droplet size distributions at the surface, middle and top --- ###
    dndlnr = ds0_sds.numconc_distrib / ds.radius_bin_dlnr  # [cm^-3]
    dmdlnr = ds0_sds.mass_distrib / ds.radius_bin_dlnr  # [g m^-3]
    for (name, i), ls in zip(heights.items(), lines4heights):
        lab = f"{name} ({height.values[i]:.2f} km)"
        ### g) number concentration distribution of real droplets, dN/dlnr
        plot_ensemble_line(
            axs[6],
            radius,
            dndlnr.isel(height=i),
            "radius_bin",
            step="mid",
            label=lab,
            linestyle=ls,
        )
        ### h) mass concentration distribution of real droplets, dM/dlnr
        plot_ensemble_line(
            axs[7],
            radius,
            dmdlnr.isel(height=i),
            "radius_bin",
            step="mid",
            label=lab,
            linestyle=ls,
        )
    axs[6].set_ylabel(f"dN/dlnr / {ds.numconc_distrib.attrs['units']} (per unit lnr)")
    axs[6].set_title("droplet number distribution")
    axs[7].set_ylabel(f"dM/dlnr / {ds.mass_distrib.attrs['units']} (per unit lnr)")
    axs[7].set_title("droplet mass distribution")
    for ax in axs[6:]:
        ax.set_xlim([5e-3, 0.5])
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel(r"radius / $\mu$m")
        ax.legend()

    for ax, letter in zip(axs, "abcdefgh"):
        ax.set_title(f"{letter})", loc="left", fontweight="bold")

    fig.suptitle(
        f"{model_name} KiD Initial Conditions (t = {float(ds0.time):g} s)".strip()
    )
    fig.tight_layout()

    return fig


def save_or_show_figure(fig, savefigpath, filename):
    import matplotlib.pyplot as plt

    if savefigpath is not None:
        filename = savefigpath / filename
        fig.savefig(filename, dpi=300, bbox_inches="tight")
        logger.info(f"figure saved as: {filename}")
    else:
        plt.show()
    plt.close(fig)


def plot_moisture_evolution(ds, model_name):
    print("WIP")


# %% -------------------------------- MAIN ----------------------------------- #
def main(ensemble_dataset, model_name="", savefigpath=None):
    from pathlib import Path

    import seaborn as sns

    sns.set_theme(
        style="ticks",
        context="notebook",
        rc={"axes.spines.top": False, "axes.spines.right": False},
    )

    ensemble_dataset = Path(ensemble_dataset)
    savefigpath = Path(savefigpath) if savefigpath is not None else None
    figlabel = f"_{ensemble_dataset.stem}"

    if savefigpath is None or not savefigpath.is_dir():
        logger.warning(
            f"No directory to save figures in, savefigpath={savefigpath}, only showing not saving plots"
        )
        savefigpath = None

    ds = open_ensemble_dataset(ensemble_dataset)
    logger.info(f"opened post-processed ensemble dataset: {ensemble_dataset}")

    ### --- PLOTS --- ###
    fig = plot_initial_conditions(ds, model_name)
    filename = f"initial_conditions{figlabel}.png"
    save_or_show_figure(fig, savefigpath, filename)

    return ds


# %% --------------------------- RUN PROGRAM --------------------------------- #
if __name__ == "__main__":
    args = parse_arguments()
    main(
        args.ensemble_dataset, model_name=args.model_name, savefigpath=args.savefigpath
    )
