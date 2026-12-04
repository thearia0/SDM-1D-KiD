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


def mark_unavailable(ax, what):
    """Mark axes 'ax' as empty because 'what' is not in the dataset (e.g. the bulk scheme
    has no superdroplet diagnostics)."""
    ax.text(
        0.5,
        0.5,
        f"no {what}\nin dataset",
        ha="center",
        va="center",
        transform=ax.transAxes,
        color="grey",
    )
    ax.set_xticks([])
    ax.set_yticks([])


def plot_initial_distributions(ds, ax_num, ax_mass, heights, lines4heights):
    """Plot number and mass concentration distributions of real droplets, dN/dlnr and
    dM/dlnr, at the initial time at the surface, middle and top of the domain on axes
    'ax_num' and 'ax_mass' respectively."""
    ds0 = ds.isel(time=0)
    ds0_sds = ds.isel(time_sds=0)
    assert float(ds0.time) == float(ds0_sds.time_sds), (
        "first superdroplet diagnostics time is not the initial time"
    )
    height = ds.height / 1000  # [km]
    radius = ds.radius_bin * 1e6  # [um]
    axs = [ax_num, ax_mass]

    dndlnr = ds0_sds.numconc_distrib / ds.radius_bin_dlnr  # [cm^-3]
    dmdlnr = ds0_sds.mass_distrib / ds.radius_bin_dlnr  # [g m^-3]
    for (name, i), ls in zip(heights.items(), lines4heights):
        lab = f"{name} ({height.values[i]:.2f} km)"
        ### g) number concentration distribution of real droplets, dN/dlnr
        plot_ensemble_line(
            axs[0],
            radius,
            dndlnr.isel(height=i),
            "radius_bin",
            step="mid",
            label=lab,
            linestyle=ls,
        )
        ### h) mass concentration distribution of real droplets, dM/dlnr
        plot_ensemble_line(
            axs[1],
            radius,
            dmdlnr.isel(height=i),
            "radius_bin",
            step="mid",
            label=lab,
            linestyle=ls,
        )
    axs[0].set_ylabel(f"dN/dlnr / {ds.numconc_distrib.attrs['units']} (per unit lnr)")
    axs[0].set_title("droplet number distribution")
    axs[1].set_ylabel(f"dM/dlnr / {ds.mass_distrib.attrs['units']} (per unit lnr)")
    axs[1].set_title("droplet mass distribution")
    for ax in axs:
        ax.set_xlim([5e-3, 0.5])
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel(r"radius / $\mu$m")
        ax.legend()


def plot_initial_conditions(ds, model_name):
    import matplotlib.pyplot as plt

    ds0 = ds.isel(time=0)
    height = ds.height / 1000  # [km]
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
    if "wvel" in ds:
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
    else:
        mark_unavailable(ax, "vertical wind velocity")

    ### --- droplet size distributions at the surface, middle and top --- ###
    if "numconc_distrib" in ds and "mass_distrib" in ds:
        plot_initial_distributions(ds, axs[6], axs[7], heights, lines4heights)
    else:
        mark_unavailable(axs[6], "droplet number distribution")
        mark_unavailable(axs[7], "droplet mass distribution")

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


def plot_ensemble_colourmap(ax, da, cbar_label, cbar_kwargs=None, **kwargs):
    """Colourmap of 'da' (dims: height, time) with time on the x-axis and height
    on the y-axis, and its colourbar just to the right of the axes (so that
    the axes keep the same width as axes without a colourbar)."""
    cax = ax.inset_axes([1.02, 0.0, 0.03, 1.0])
    da.plot.pcolormesh(
        ax=ax,
        x="time",
        y="height",
        cbar_ax=cax,
        cbar_kwargs={"label": cbar_label, **(cbar_kwargs or {})},
        **kwargs,
    )
    ax.set_title("")


def plot_moisture_evolution(ds, model_name):
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm

    ds = ds.assign_coords(height=ds.height / 1000)  # [km]

    fig, axs = plt.subplots(
        nrows=4,
        ncols=2,
        figsize=(14, 14),
        sharex=True,
        gridspec_kw={"wspace": 0.45, "hspace": 0.25},
    )

    ### --- a) to f) colourmaps of ensemble mean and standard deviation --- ###
    mean_kwargs = {
        "qvap": {"cmap": "Blues", "vmin": 0.0, "vmax": 16.0},  # [g/kg]
        "qliq": {"cmap": "Blues", "vmin": 0.0, "vmax": 2.0},  # [g/kg]
        "relh": {  # diverging around saturation (100 %)
            "cmap": "RdBu_r",
            "norm": TwoSlopeNorm(vcenter=100.0, vmin=70.0, vmax=105.0),  # [%]
            "cbar_kwargs": {"ticks": [70, 80, 90, 100, 102.5, 105]},
        },
    }
    range_kwargs = {
        "qvap": {"vmin": 0.0, "vmax": 0.5},
        "qliq": {"vmin": 0.0, "vmax": 1.5},
        "relh": {"vmin": 0.0, "vmax": 3.0},
    }
    for row, (name, kwargs) in enumerate(mean_kwargs.items()):
        if name not in ds:
            mark_unavailable(axs[row, 0], name)
            mark_unavailable(axs[row, 1], name)
            continue
        da = ds[name]
        units = da.attrs.get("units", "")
        mean = da.mean("ensemble")
        plot_ensemble_colourmap(axs[row, 0], mean, f"mean / {units}", **kwargs)
        plot_ensemble_colourmap(
            axs[row, 1],
            da.max("ensemble") - da.min("ensemble"),
            f"range / {units}",
            cmap="Greys",
            **range_kwargs[name],
        )
        for ax in axs[row]:
            ax.set_title(da.attrs.get("long_name", name))
            ax.set_ylabel("height / km")
            ax.set_xlabel("")

    ### --- g) liquid water path --- ###
    ax = axs[3, 0]
    plot_ensemble_line(ax, ds.time, ds.lwp, "time", color="darkblue")
    ax.set_ylabel(f"liquid water path / {ds.lwp.units}")
    ax.set_ylim([0.0, 1.5])

    ### --- h) surface precipitation rate --- ###
    ax = axs[3, 1]
    if "surfprecip_rolling" in ds and "surfprecip_cumulative" in ds:
        plot_ensemble_line(ax, ds.time, ds.surfprecip_rolling, "time", color="darkblue")
        ax.set_ylabel(
            f"rolling mean\nsurface precip. rate / {ds.surfprecip_rolling.units}",
            color="darkblue",
        )
        ax.set_ylim(0.0, 3.0)
        ax_b = ax.twinx()
        ax_b.spines["right"].set_visible(True)
        plot_ensemble_line(
            ax_b, ds.time, ds.surfprecip_cumulative, "time", color="darkgreen"
        )
        ax_b.set_ylabel(
            f"cumulative surface precip / {ds.surfprecip_cumulative.units}",
            color="darkgreen",
        )
        ax_b.set_ylim(0.0, 0.35)
    else:
        mark_unavailable(ax, "surface precipitation")

    for ax in axs[3]:
        ax.set_xlabel(label(ds.time))
    for ax, letter in zip(axs.flatten(), "abcdefgh"):
        ax.set_title(f"{letter})", loc="left", fontweight="bold")

    fig.suptitle(f"{model_name} KiD Moisture Evolution".strip(), y=0.92)

    return fig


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

    fig = plot_moisture_evolution(ds, model_name)
    filename = f"moisture_evolution{figlabel}.png"
    save_or_show_figure(fig, savefigpath, filename)

    return ds


# %% --------------------------- RUN PROGRAM --------------------------------- #
if __name__ == "__main__":
    args = parse_arguments()
    main(
        args.ensemble_dataset, model_name=args.model_name, savefigpath=args.savefigpath
    )
