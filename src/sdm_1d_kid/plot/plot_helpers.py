"""
Copyright (c) 2026 MPI-M, Clara Bayley


----- SDM-1D-KiD -----
File: plot_helpers.py
Project: plot
Created Date: Monday 7th December 2026
Author: Clara Bayley (CB)
Additional Contributors:
-----
License: BSD 3-Clause "New" or "Revised" License
https://opensource.org/licenses/BSD-3-Clause
-----
File Description:
Helper functions for plotting post-processed datasets
"""

# %% ---------------------------- GLOBAL IMPORTS ----------------------------- #
import logging

logger = logging.getLogger(__name__)


# %% ------------------------- FUNCTION DEFINITIONS -------------------------- #
def set_seaborn_plot_style():
    """Seaborn style used for all figures (white background, ticks, no top/right spines)."""
    import seaborn as sns

    sns.set_theme(
        style="ticks",
        context="notebook",
        rc={"axes.spines.top": False, "axes.spines.right": False},
    )


def save_or_show_figure(fig, savefigpath, filename):
    import matplotlib.pyplot as plt

    if savefigpath is not None:
        filename = savefigpath / filename
        fig.savefig(filename, dpi=300, bbox_inches="tight")
        logger.info(f"figure saved as: {filename}")
    else:
        plt.show()
    plt.close(fig)


def get_label(da, units=None):
    """Axis label from the "long_name" and "units" attributes of a DataArray."""
    units = da.attrs.get("units", "") if units is None else units
    return f"{da.attrs.get('long_name', da.name)} / {units}"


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


def plot_ensemble_line(ax, x, da, dim, step=None, plot_each_member=False, **kwargs):
    """Plot ensemble mean of 'da' (dims: ensemble, dim) against x, with shading for
    the minimum to maximum across ensemble members."""
    da = da.transpose("ensemble", dim)
    mean = da.mean("ensemble")
    if step is not None:
        if plot_each_member:
            ax.step(x, da.T, where=step, color="grey", linewidth=0.5, alpha=0.3)
        (line,) = ax.step(x, mean, where=step, **kwargs)
    else:
        if plot_each_member:
            ax.plot(x, da.T, color="grey", linewidth=0.5, alpha=0.3)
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
