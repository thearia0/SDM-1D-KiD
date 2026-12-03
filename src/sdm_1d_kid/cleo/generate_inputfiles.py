"""
Copyright (c) 2026 MPI-M, Clara Bayley


----- SDM-1D-KiD -----
File: generate_inputfiles.py
Project: cleo
Created Date: Wednesday 18th November 2026
Author: Clara Bayley (CB)
Additional Contributors:
-----
License: BSD 3-Clause "New" or "Revised" License
https://opensource.org/licenses/BSD-3-Clause
-----
File Description:
Script to generate a real configuration file (by copying and editing a draft one), the initial
superdroplets data ("initsupers_filename"), and the grid data ("grid_filename") which Cleo
requires as model input data, using cleopy modules.
"""

# %% ---------------------------- GLOBAL IMPORTS ----------------------------- #
import logging

logger = logging.getLogger(__name__)


# %% ------------------------- FUNCTION DEFINITIONS -------------------------- #
def parse_arguments():
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "config_filename", type=Path, help="Path to destination (real) YAML config file"
    )
    parser.add_argument(
        "src_config_filename",
        type=Path,
        default=None,
        help="Path to source (draft) YAML config file",
    )
    parser.add_argument(
        "config_params",
        type=json.loads,
        default=None,
        help="Dictionary of configuration parameters to set",
    )
    parser.add_argument(
        "figlabel",
        type=str,
        default="",
        help="Label to save initialiation figures with (if save_figures is True)",
    )
    parser.add_argument(
        "--gen_config",
        action="store_true",  # default is False
        help="Generate YAML configuration file",
    )
    parser.add_argument(
        "--gen_gbxs",
        action="store_true",  # default is False
        help="Generate gridbox boundaries binary file conditions",
    )
    parser.add_argument(
        "--gen_supers",
        action="store_true",  # default is False
        help="Generate initial superdroplet conditions binary file",
    )
    parser.add_argument(
        "--print_info",
        action="store_true",  # default is False
        help="Print details of grid and superdroplet initialisation",
    )
    parser.add_argument(
        "--show_figures",
        action="store_true",  # default is False
        help="Show initialiation figures",
    )
    parser.add_argument(
        "--save_figures",
        action="store_true",  # default is False
        help="Save initialiation figures in savefigpath",
    )
    parser.add_argument(
        "--savefigpath",
        type=Path,
        default=None,
        help="Directory to save initialiation figures in (if save_figures is True)",
    )
    return parser.parse_args()


def generate_configuration_file(src_config_filename, config_filename, config_params):
    import shutil

    from cleopy import editconfigfile

    ### --- copy src_config_filename into config_filename --- ##
    config_filename.unlink(missing_ok=True)  # delete any existing config
    shutil.copy(src_config_filename, config_filename)

    ### --- edit selected parameters of config_filename --- ###
    editconfigfile.edit_config_params(config_filename, config_params)


def generate_gridfile(
    config_filename, print_info, show_figures, save_figures, savefigpath, figlabel
):
    from pathlib import Path

    import numpy as np
    import yaml
    from cleopy import geninitconds

    ### --- load configuration --- ###
    with open(config_filename) as config_file:
        cnfg = yaml.safe_load(config_file)
    constants_filename = str(Path(cnfg["inputfiles"]["constants_filename"]).resolve())
    grid_filename = str(Path(cnfg["inputfiles"]["grid_filename"]).resolve())
    grid_geom = cnfg["generate_inputfiles"]["grid_geometry"]

    if not Path(constants_filename).exists():
        raise ValueError(
            "Cannot generate grid file: Cleo constants .hpp file doesn't exist"
        )
    if not Path(grid_filename).parent.is_dir():
        raise ValueError(
            "Cannot generate grid file: parent directory for grid file doesn't exist"
        )
    if save_figures and not Path(savefigpath).is_dir():
        raise ValueError(
            "Cannot generate grid file: directory for figures doesn't exist"
        )

    ### --- input parameters for z, x, and y coords of gridbox boundaries --- ###
    zgrid = [
        float(grid_geom["zmin"]),
        float(grid_geom["zmax"]),
        float(grid_geom["zdelta"]),
    ]
    xgrid = np.asarray([0, 1])
    ygrid = np.asarray([0, 1])

    ### --- binary file generation --- ###
    Path(grid_filename).unlink(missing_ok=True)  # delete any existing grid file
    geninitconds.generate_gridbox_boundaries(
        grid_filename,
        zgrid,
        xgrid,
        ygrid,
        constants_filename,
        isprintinfo=print_info,
        isfigures=[show_figures, save_figures],
        savefigpath=savefigpath,
        savelabel=figlabel,
    )


def generate_superdroplet_initial_conditions_file(
    config_filename,
    print_info,
    show_figures,
    save_figures,
    savefigpath,
    figlabel,
):
    from pathlib import Path

    import yaml
    from cleopy import geninitconds
    from cleopy.initsuperdropsbinary_src import attrsgen, crdgens, dryrgens

    import sdm_1d_kid.common as cmn
    from sdm_1d_kid.cleo.helpers import alpha_sampling_wrapper as asw
    from sdm_1d_kid.cleo.helpers import get_relative_density_profile as grdp

    ### --- load configuration --- ###
    with open(config_filename) as config_file:
        cnfg = yaml.safe_load(config_file)
    constants_filename = str(Path(cnfg["inputfiles"]["constants_filename"]).resolve())
    grid_filename = str(Path(cnfg["inputfiles"]["grid_filename"]).resolve())
    initsupers_filename = str(Path(cnfg["initsupers"]["initsupers_filename"]).resolve())
    sds_init = cnfg["generate_inputfiles"]["superdroplet_initialisation"]

    if not Path(constants_filename).exists():
        raise ValueError(
            "Cannot generate superdroplet initial conditions file: Cleo constants .hpp file doesn't exist"
        )
    if not Path(grid_filename).exists():
        raise ValueError(
            "Cannot generate superdroplet initial conditions file: grid file doesn't exist"
        )
    if save_figures and not Path(savefigpath).is_dir():
        raise ValueError(
            "Cannot generate superdroplet initial conditions file: directory for figures doesn't exist"
        )

    ### --- Choice of Droplet Radius Probability Distribution and Radii Generator --- ###
    geomean = float(sds_init["geomean"])
    geosig = float(sds_init["geosig"])
    numconc = float(sds_init["numconc"])
    spectrum, size_range = cmn.get_initial_spectrum_and_size_range(1.0, geomean, geosig)
    nsupers_pergbx = int(sds_init["nsupers_pergbx"])
    alpha = float(sds_init["alpha"])
    alpha_seed = int(sds_init["alpha_seed"])
    radiigen, xiprobdist = asw.AlphaSamplingWrapper(
        spectrum, alpha, alpha_seed, size_range
    )
    numconc_tolerance = (
        0.001  # 0.1% tolerance on actual numconc not being equal to input numconc
    )
    xi_by_dry_air_density = sds_init[
        "xi_by_dry_air_density"
    ]  # if True, initialise superdroplets according to dry air density profile

    ### --- If Initialise Superdroplets According to Dry Air Density Profile --- ###
    if xi_by_dry_air_density:
        kid_config = cnfg["kid_config"]
        relative_dry_air_density = grdp.get_relative_dry_air_density_profile(
            grid_filename,
            kid_config,
        )
    else:
        relative_dry_air_density = None

    ### --- Choice of Droplet Dry Radii (i.e. mass of solute) Generator --- ###
    dryr_sf = 1.0  # scale factor for dry radii [m]
    dryradiigen = dryrgens.ScaledRadiiGen(dryr_sf)  # dryradii are 1/sf of radii [m]

    ### --- Choice of Droplet Spatial Coordinate Generators --- ###
    coord3gen = crdgens.SampleCoordGen(True)  # sample coord3 range randomly or not
    coord1gen = None  # do not generate superdroplet coord1s
    coord2gen = None  # do not generate superdroplet coord2s

    ### --- Extra Settings for Plots of Initial Superdroplets --- ###
    if show_figures or save_figures:
        gbxs2plt = [
            0,
            int(cnfg["domain"]["ngbxs"]) // 2,
            int(cnfg["domain"]["ngbxs"]) - 1,
        ]  # indexes of gridboxes of SDs to plot (nb. "all" can be very slow)

    ### --- binary file generation --- ###
    Path(initsupers_filename).unlink(missing_ok=True)  # delete any existing supers file
    initattrsgen = attrsgen.AttrsGenerator(
        radiigen,
        dryradiigen,
        xiprobdist,
        coord3gen,
        coord1gen,
        coord2gen,
        xi_proportional=relative_dry_air_density,
    )
    geninitconds.generate_initial_superdroplet_conditions(
        initattrsgen,
        initsupers_filename,
        config_filename,
        constants_filename,
        grid_filename,
        nsupers_pergbx,
        numconc,
        numconc_tolerance=numconc_tolerance,
        isprintinfo=print_info,
        isfigures=[show_figures, save_figures],
        savefigpath=savefigpath,
        gbxs2plt=gbxs2plt,
        savelabel=figlabel,
    )


# %% -------------------------------- MAIN ----------------------------------- #
def main(
    config_filename,
    gen_config=False,
    gen_gbxs=False,
    gen_supers=False,
    src_config_filename=None,
    config_params=None,
    print_info=False,
    show_figures=False,
    save_figures=False,
    savefigpath=None,
    figlabel="",
):
    if gen_config:
        if src_config_filename is None or config_filename is None:
            raise ValueError(
                "Cannot generate config file: source and/or destination config filename(s) missing"
            )
        elif not src_config_filename.exists():
            raise ValueError(
                "Cannot generate config file: source config file doesn't exist"
            )
        else:
            logger.info("generating configuration file")
            generate_configuration_file(
                src_config_filename, config_filename, config_params
            )

    if gen_gbxs:
        if not config_filename.exists():
            raise ValueError("Cannot generate grid file: config doesn't exist")
        else:
            logger.info("generation grid file")
            generate_gridfile(
                config_filename,
                print_info,
                show_figures,
                save_figures,
                savefigpath,
                figlabel,
            )

    if gen_supers:
        if not config_filename.exists():
            raise ValueError(
                "Cannot generate superdroplet initial conditions file: config doesn't exist"
            )
        else:
            logger.info("generating superdroplet initial conditions file ")
            generate_superdroplet_initial_conditions_file(
                config_filename,
                print_info,
                show_figures,
                save_figures,
                savefigpath,
                figlabel,
            )


# %% --------------------------- RUN PROGRAM --------------------------------- #
if __name__ == "__main__":
    args = parse_arguments()
    main(
        args.config_filename.resolve(),
        gen_config=args.gen_config,
        gen_gbxs=args.gen_gbxs,
        gen_supers=args.gen_supers,
        src_config_filename=args.src_config_filename.resolve(),
        config_params=args.config_params,
        print_info=args.print_info,
        show_figures=args.show_figures,
        save_figures=args.save_figures,
        savefigpath=args.savefigpath,
        figlabel=args.figlabel,
    )
