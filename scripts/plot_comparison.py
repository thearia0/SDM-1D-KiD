"""
Copyright (c) 2026 MPI-M, Clara Bayley


----- SDM-1D-KiD -----
File: plot_comparison.py
Project: scripts
Created Date: Monday 7th December 2026
Author: Clara Bayley (CB)
Additional Contributors:
-----
License: BSD 3-Clause "New" or "Revised" License
https://opensource.org/licenses/BSD-3-Clause
-----
File Description:
Plot comparison of Cleo and PySDM ensembles from their post-processed datasets.
"""

# %% ---------------------------- GLOBAL IMPORTS ----------------------------- #
import logging

logging.basicConfig(
    format="%(levelname)s: %(name)s(%(funcName)s): %(message)s", level=logging.INFO
)
logger = logging.getLogger("plot_comparison." + __name__)


# %% ---------------------------- PARSE ARGUMENTS ---------------------------- #
def parse_arguments():
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cleo_datasets",
        type=Path,
        nargs="+",
        required=True,
        help="Paths to Cleo post-processed datasets",
    )
    parser.add_argument(
        "--pysdm_datasets",
        type=Path,
        nargs="+",
        required=True,
        help="Paths to PySDM post-processed datasets",
    )
    parser.add_argument(
        "--figlabel",
        type=str,
        default="",
        help="Label to attach to figures (e.g. filenames and titles)",
    )
    parser.add_argument(
        "--savefigpath",
        type=Path,
        default=None,
        help="Path to directory to save figures in",
    )
    return parser.parse_args()


# %% ----------------------- MAIN FUNCTION DEFINITIONS ----------------------- #
def concat_like_datasets(datasets, ignore_attrs=("created",)):
    """Open several post-processed ensemble datasets made with identical settings
    as one dataset, concatenated along the "ensemble" dimension.

    Raises ValueError if the global attributes of any dataset (other than
    those in ignore_attrs) differ from the first dataset's, or if any
    ensemble member (run name) appears more than once.
    """
    import xarray as xr

    def settings(ds):
        return {k: v for k, v in ds.attrs.items() if k not in ignore_attrs}

    dss = [xr.open_zarr(p) for p in datasets]

    reference = settings(dss[0])
    for path, ds in zip(datasets[1:], dss[1:]):
        other = settings(ds)
        differ = sorted(
            k
            for k in reference.keys() | other.keys()
            if reference.get(k) != other.get(k)
        )
        if differ:
            raise ValueError(
                f"{path} has different settings to {datasets[0]}: {differ}"
            )

    ds = xr.concat(
        dss,
        dim="ensemble",
        data_vars="all",
        coords="minimal",
        compat="equals",
        join="exact",
        combine_attrs="override",
    )
    ds.attrs = settings(ds)  # drop attributes that should be ignored
    if ds.indexes["ensemble"].has_duplicates:
        duplicates = ds.indexes["ensemble"][ds.indexes["ensemble"].duplicated()]
        raise ValueError(f"duplicate ensemble members (run names): {list(duplicates)}")

    return ds


def open_datasets(cleo_datasets, pysdm_datasets):

    ### --- SCRIPT INPUT PARAMETERS --- ###
    ignore_attrs = [
        "config.run_ensemble.ensemble_name",
        "config.run_ensemble.original_ensemble_name",  # set by rename_dataset.py
        "config.run_ensemble.ensemble_size",
        "config.run_ensemble.run_name",
        "config.generate_inputfiles.superdroplet_initialisation.alpha_seed",
        "config_filename",
    ]

    cleo_ignore_attrs = ignore_attrs + [
        "created",
        "cleo_setup_filename",
        "config.initsupers.initsupers_filename",
        "config.inputfiles.grid_filename",
        "config.outputdata.setup_filename",
        "config.outputdata.zarrbasedir",
    ]
    pysdm_ignore_attrs = ignore_attrs + [
        "config.outputdata.outputdir",
    ]

    cleo_ds = concat_like_datasets(cleo_datasets, ignore_attrs=cleo_ignore_attrs)
    pysdm_ds = concat_like_datasets(pysdm_datasets, ignore_attrs=pysdm_ignore_attrs)

    return cleo_ds, pysdm_ds


# %% ----------------------------- MAIN PROGRAM ------------------------------ #
def main(
    do_plot_thermodynamics=True,
    do_plot_precip=True,
    do_plot_hill=True,
    do_plot_dsds=True,
):
    import matplotlib

    from sdm_1d_kid.plot import comparison
    from sdm_1d_kid.plot.plot_helpers import save_or_show_figure, set_seaborn_plot_style

    def add_figlabel_to_filename(filename, figlabel):
        return filename + (f"_{figlabel}" if figlabel else "") + ".png"

    args = parse_arguments()
    if args.savefigpath is not None:
        matplotlib.use("Agg")
        if not args.savefigpath.is_dir():
            raise FileNotFoundError(
                f"directory to save figures in does not exist: {args.savefigpath}"
            )

    # open datasets and cut out any reservoir below the surface
    cleo_ds_full, pysdm_ds_full = open_datasets(args.cleo_datasets, args.pysdm_datasets)
    cleo_ds = cleo_ds_full.isel(height=(cleo_ds_full.height_lower >= 0.0).values)
    pysdm_ds = pysdm_ds_full.isel(height=(pysdm_ds_full.height_lower >= 0.0).values)

    # plot comparison between datasets
    figlabel = args.figlabel
    savefigpath = args.savefigpath.resolve() if args.savefigpath is not None else None
    set_seaborn_plot_style()

    if do_plot_thermodynamics:
        fig = comparison.plot_dry_thermodynamics(
            cleo_ds=cleo_ds,
            pysdm_ds=pysdm_ds,
            figtitlelabel=figlabel,
        )
        filename = add_figlabel_to_filename("comparison_dry_thermodynamics", figlabel)
        save_or_show_figure(fig, savefigpath, filename)

        fig = comparison.plot_moist_thermodynamics(
            cleo_ds=cleo_ds,
            pysdm_ds=pysdm_ds,
            figtitlelabel=figlabel,
        )
        filename = add_figlabel_to_filename("comparison_moist_thermodynamics", figlabel)
        save_or_show_figure(fig, savefigpath, filename)

    if do_plot_precip:
        fig = comparison.plot_surface_precipitation(
            cleo_ds=cleo_ds,
            pysdm_ds=pysdm_ds,
            figtitlelabel=figlabel,
        )
        filename = add_figlabel_to_filename(
            "comparison_surface_precipitation", figlabel
        )
        save_or_show_figure(fig, savefigpath, filename)

    if do_plot_hill:
        fig = comparison.plot_hill_precip(
            cleo_ds=cleo_ds,
            pysdm_ds=pysdm_ds,
            figtitlelabel=figlabel,
        )
        filename = add_figlabel_to_filename("comparison_hill_precip", figlabel)
        save_or_show_figure(fig, savefigpath, filename)

    if do_plot_dsds:
        fig_number, fig_mass = comparison.plot_droplet_size_distributions(
            cleo_ds=cleo_ds_full,
            pysdm_ds=pysdm_ds_full,
            figtitlelabel=figlabel,
        )
        filename = add_figlabel_to_filename("comparison_dsds_number", figlabel)
        save_or_show_figure(fig_number, savefigpath, filename)
        filename = add_figlabel_to_filename("comparison_dsds_mass", figlabel)
        save_or_show_figure(fig_mass, savefigpath, filename)


# %% ----------------------------- RUN PROGRAM ------------------------------- #
if __name__ == "__main__":
    main(
        do_plot_thermodynamics=True,
        do_plot_precip=True,
        do_plot_hill=True,
        do_plot_dsds=True,
    )
