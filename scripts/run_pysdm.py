"""
Copyright (c) 2026 MPI-M, Clara Bayley


----- SDM-1D-KiD -----
File: run_pysdm.py
Project: scripts
Created Date: Monday 23rd November 2026
Author: Clara Bayley (CB)
Additional Contributors:
-----
License: BSD 3-Clause "New" or "Revised" License
https://opensource.org/licenses/BSD-3-Clause
-----
File Description:
This script runs the entire workflow for the PySDM 1-D KiD (generate inputfiles,
run model, post-process output and plot results of an ensemble).
"""

# %% ---------------------------- GLOBAL IMPORTS ----------------------------- #
import logging

logging.basicConfig(
    format="%(levelname)s: %(name)s(%(funcName)s): %(message)s", level=logging.INFO
)
logger = logging.getLogger("run_pysdm." + __name__)


# %% ---------------------------- PARSE ARGUMENTS ---------------------------- #
def parse_arguments():
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument("path2build", type=Path, help="Path to build directory")
    parser.add_argument("ensemble_name", type=str, help="name of ensemble")
    parser.add_argument("ensemble_size", type=int, help="number of runs in ensemble")
    parser.add_argument(
        "--do_inputfiles",
        action="store_true",  # default is False
        help="Generate config, grid, and superdroplet initial condition files",
    )
    parser.add_argument(
        "--do_run",
        action="store_true",  # default is False
        help="Run PySDM 1-D KiD",
    )
    parser.add_argument(
        "--do_postproc",
        action="store_true",  # default is False
        help="Post-process output",
    )
    parser.add_argument(
        "--do_plot",
        action="store_true",  # default is False
        help="Plot post-processed results",
    )
    parser.add_argument(
        "--max_parallel",
        type=int,
        default=1,
        help="Maximum number of ensemble members to run at the same time (default is 1, i.e. one after another)",
    )
    parser.add_argument(
        "--logdir",
        type=Path,
        default=None,
        help="Directory for the log files of ensemble members run in parallel (default is next to their config files)",
    )

    return parser.parse_args()


# %% ---------------------- HELPER FUNCTION DEFINITIONS ---------------------- #
def make_directories(
    path2ensemble,
    tmppath,
    binpath,
    postprocpath,
    ensemble_name,
    ensemble_size,
    savefigpaths=None,
):
    if not path2ensemble.exists():
        logger.warning(
            "path to ensemble doesn't exist, making directory and its parents"
        )

    path2ensemble.mkdir(exist_ok=True, parents=True)
    tmppath.mkdir(exist_ok=True, parents=False)
    binpath.mkdir(exist_ok=True, parents=False)
    postprocpath.mkdir(exist_ok=True, parents=False)

    for n in range(ensemble_size):
        run_name = f"{ensemble_name}_{n}"
        outputdir = binpath / run_name
        outputdir.mkdir(exist_ok=True, parents=False)

    if savefigpaths is not None:
        for figpath in savefigpaths:
            figpath.mkdir(exist_ok=True, parents=False)


# %% ----------------------- MAIN FUNCTION DEFINITIONS ----------------------- #
def inputfiles(tmppath, binpath, ensemble_name, ensemble_size):
    from pathlib import Path

    import numpy as np
    from run_helpers.common import generate_random_alpha_seeds

    from sdm_1d_kid.pysdm import generate_inputfiles

    ### grid_geometry
    zmax = 3200  # maximum z-coord of domain [m]
    zdelta = 25  # z-spacing of gridboxes in domain [m]

    ### superdroplet_initialisation
    ### *(!)Note:* if changing geomean or geosig, be mindful of MINRADIUS/MAXRADIUS in config.yaml
    numconc = 50e6  # number conc. of initial droplet spectrum [m^-3]
    geomean = 4.0e-8  # geometric mean radius of initial droplet spectrum [m]
    geosig = 1.4  # geometric standard deviation of initial droplet spectrum
    nsupers_pergbx = 256  # no. of super-droplets per gridbox to initialise
    alpha = 1.0  # sampling param: 0 -> const xi, 1 -> xi follows spectrum
    alpha_seeds = generate_random_alpha_seeds(
        ensemble_size
    )  # seeds for random number generator for alpha sampling (seed = an integer)
    xi_by_dry_air_density = (
        False  # if True, initialise superdroplets according to dry air density profile
    )

    ### SDM Runtime Parameter
    kappa = (
        1.243  # aerosol hygroscopicity factor (1.243 is approx. equal to Cleo default)
    )
    enable_terminal_velocity = True  # true enables sedimentation of superdroplets
    enable_collisions = True  # true enables collisions in microphysics
    collision_kernel = (
        "berry1967"  # name of collision kernel: berry1967, long1974 or consteffhydro
    )
    colleff = (
        1.0  # constant collision efficiency (only for "consteffhydro" collision_kernel)
    )

    ### timesteps
    timestep = 1.25  # time between SD collision [s]
    t_end = 3600  # time span of integration from 0s to T_END [s]

    ### KiD Dynamics
    wmax_const = 3  # circa. max vertical velocity (is maximum w*rho_dry [kg m^-2 s^-1])
    tscale_const = 600  # timescale of sinusoid [s]
    psurf_hpa = 1000  # surface pressure [hPa]

    ### KiD Dynamics Initial Atmospheric Profile (default is hydrostatic equilibrium)
    is_exner_novapour = (
        False  # use Exner profile without accounting for vapour (Shipway and Hill 2012)
    )
    is_exner_novapour_uniformrho = (
        False  # use Exner also with constant air density (Hill et al. 2023)
    )
    is_approx_drhod_dz = (
        False  # ignore water vapour component in hydrostatic equilibrium profile
    )

    ### Output Parameters ###
    output_timestep = 1.25  # time between SDM observations [s]
    cloud_water_radius_range = (
        1e-6,
        40e-6,
    )  # range of droplet sizes to identify as "cloud" water [m]
    rain_water_radius_range = (
        cloud_water_radius_range[1],
        np.inf,
    )  # range of droplet sizes to identify as "rain" water [m]

    for n in range(ensemble_size):
        ### --- INPUT PARAMETERS FOR EACH RUN --- ###
        ### labels and filenames for single run
        run_name = f"{ensemble_name}_{n}"
        config_filename = tmppath / f"config_{run_name}.yaml"
        outputdir = binpath / f"{run_name}"

        ### --- GENERATE INPUT FILES --- ###
        path2sdm1dkid = Path(__file__).parent.parent.resolve()
        src_config_filename = (
            path2sdm1dkid / "src" / "extern" / "pysdm" / "draft_config.yaml"
        )

        config_params = {
            "ensemble_name": ensemble_name,
            "ensemble_size": ensemble_size,
            "run_name": run_name,
            "geomean": geomean,
            "geosig": geosig,
            "numconc": numconc,
            "nsupers_pergbx": nsupers_pergbx,
            "alpha": alpha,
            "alpha_seed": alpha_seeds[n],
            "xi_by_dry_air_density": xi_by_dry_air_density,
            "zmax": zmax,
            "zdelta": zdelta,
            "wmax_const": wmax_const,
            "tscale_const": tscale_const,
            "psurf_hpa": psurf_hpa,
            "is_exner_novapour": is_exner_novapour,
            "is_exner_novapour_uniformrho": is_exner_novapour_uniformrho,
            "is_approx_drhod_dz": is_approx_drhod_dz,
            "timestep": timestep,
            "t_end": t_end,
            "enable_terminal_velocity": enable_terminal_velocity,
            "enable_collisions": enable_collisions,
            "collision_kernel": collision_kernel,
            "colleff": colleff,
            "kappa": kappa,
            "outputdir": str(outputdir),
            "output_timestep": output_timestep,
            "cloud_water_radius_range": cloud_water_radius_range,
            "rain_water_radius_range": rain_water_radius_range,
        }

        generate_inputfiles.main(
            config_filename=config_filename,
            src_config_filename=src_config_filename,
            config_params=config_params,
        )


def run_model(tmppath, max_parallel=1, logdir=None):
    """Run each member of the ensemble (one per YAML config file in tmppath).

    By default (max_parallel=1) members run one after another in this python process.
    For max_parallel > 1 see ``run_model_parallel``.
    """
    import glob
    import os

    config_files = sorted(glob.glob(os.path.join(tmppath, "*.yaml")))
    if not config_files:
        raise ValueError(
            f"Cannot run PySDM: no configuration files found in search for {tmppath}/*.yaml"
        )

    if max_parallel > 1:
        run_model_parallel(config_files, max_parallel, logdir=logdir)
    else:
        from sdm_1d_kid.pysdm import run

        for config_filename in config_files:
            run.main(config_filename)


def run_model_parallel(config_files, max_parallel, logdir=None):
    """Run the members of the ensemble (one per YAML config file) as their own OS
    processes, with up to 'max_parallel' members running at the same time (limited to
    the number of available CPUs).

    PySDM's (Numba) CPU backend runs serially by default (``"parallel": False`` in its
    JIT flags), so each member is run with one thread (NUMBA_NUM_THREADS and
    OMP_NUM_THREADS = 1, overriding any exported beforehand) so that members running at
    the same time don't over-subscribe the CPUs. The output of each member is written
    to a log file, "[config file name].log", in 'logdir' (default is next to its config
    file).
    """
    import os
    import queue
    import subprocess
    import sys
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path

    from run_helpers.common import available_cpus

    cpus = available_cpus()
    nparallel = max(min(max_parallel, len(config_files), len(cpus)), 1)
    free_cpus = queue.Queue()  # one CPU for each member running at the same time
    for cpu in cpus[:nparallel]:
        free_cpus.put(cpu)
    logger.info(
        f"running {len(config_files)} PySDM ensemble member(s), {nparallel} at a time"
    )

    def run_member(config_filename):
        cpu = free_cpus.get()
        try:
            env = os.environ.copy()
            env["NUMBA_NUM_THREADS"] = "1"
            env["OMP_NUM_THREADS"] = "1"
            env["OMP_PROC_BIND"] = "true"  # bind the member's (one) thread...
            env["OMP_PLACES"] = f"{{{cpu}}}"  # ...to its own CPU
            logfile = Path(config_filename).with_suffix(".log")
            if logdir is not None:
                logfile = Path(logdir) / logfile.name
            logger.info(f"running PySDM run {config_filename} (log: {logfile})")
            with open(logfile, "w") as log:
                ### equivalent to ``run.main(config_filename)`` but in its own process
                subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "sdm_1d_kid.pysdm.run",
                        str(config_filename),
                    ],
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=True,
                )
        finally:
            free_cpus.put(cpu)

    if logdir is not None:
        Path(logdir).mkdir(exist_ok=True, parents=True)

    with ThreadPoolExecutor(max_workers=nparallel) as pool:
        futures = [pool.submit(run_member, cnfg) for cnfg in config_files]
        for future in futures:
            future.result()  # re-raises the error of any member that failed


def postprocess(tmppath, binpath, ensemble_name, ensemble_size, postprocpath):
    import glob
    import os

    from sdm_1d_kid.pysdm import postprocess

    config_files = sorted(
        glob.glob(os.path.join(tmppath, f"config_{ensemble_name}_*.yaml"))
    )
    run_datasets = [binpath / f"{ensemble_name}_{n}" for n in range(ensemble_size)]

    missing = [str(r) for r in run_datasets if not r.is_dir()]
    run_datasets = [str(r) for r in run_datasets]
    if not config_files or not run_datasets:
        raise ValueError(
            f"Cannot postprocess PySDM: no output data found in search of {binpath}"
        )
    elif missing:
        raise ValueError(f"Cannot postprocess PySDM: missing output data for {missing}")
    else:
        postprocess.main(config_files[0], run_datasets, postprocpath=postprocpath)


def plot_results(postprocpath, ensemble_name, figpath):
    import glob
    import os
    from pathlib import Path

    from sdm_1d_kid.plot import one_ensemble

    ensemble_datasets = sorted(glob.glob(os.path.join(postprocpath, "*.zarr")))
    if not ensemble_datasets:
        raise ValueError(
            f"Cannot plot PySDM: no ensemble dataset found in search of {postprocpath}"
        )
    elif len(ensemble_datasets) > 1:
        raise ValueError(
            f"Cannot plot PySDM: search of {postprocpath} is ambiguous, more than one ensemble dataset found"
        )
    else:
        ensemble_dataset = Path(ensemble_datasets[0])
        if ensemble_dataset != postprocpath / f"{ensemble_name}.zarr":
            logger.warning(
                "plotting of PySDM ensemble dataset which doesn't match the ensemble name"
            )
        one_ensemble.main(
            ensemble_dataset=ensemble_dataset, model_name="PySDM", savefigpath=figpath
        )


# %% ----------------------------- MAIN PROGRAM ------------------------------ #
def main():
    ### --- SCRIPT INPUT PARAMETERS --- ###
    args = parse_arguments()
    path2build = args.path2build.resolve()
    do_inputfiles = args.do_inputfiles
    do_run = args.do_run
    do_postproc = args.do_postproc
    do_plot = args.do_plot
    ensemble_name = args.ensemble_name
    ensemble_size = args.ensemble_size

    ### directories for specific ensemble
    path2ensemble = path2build / "pysdm" / ensemble_name
    tmppath = path2ensemble / "tmp"
    binpath = path2ensemble / "bin"
    postprocpath = path2ensemble / "postproc"
    resultspath = postprocpath / "results"

    if do_inputfiles:
        logger.info("generating inputfiles")
        make_directories(
            path2ensemble,
            tmppath,
            binpath,
            postprocpath,
            ensemble_name,
            ensemble_size,
            savefigpaths=[resultspath],
        )
        inputfiles(tmppath, binpath, ensemble_name, ensemble_size)
        logger.info("generating inputfiles -> completed")

    if do_run:
        logger.info("running PySDM 1-D KiD model")
        run_model(tmppath, max_parallel=args.max_parallel, logdir=args.logdir)
        logger.info("running PySDM 1-D KiD model -> completed")

    if do_postproc:
        logger.info("post-processing PySDM 1-D KiD output")
        postprocess(tmppath, binpath, ensemble_name, ensemble_size, postprocpath)
        logger.info("post-processing PySDM 1-D KiD output -> completed")

    if do_plot:
        logger.info("plotting results of PySDM 1-D KiD")
        plot_results(postprocpath, ensemble_name, resultspath)
        logger.info("plotting results of PySDM 1-D KiD -> completed")

    if not do_inputfiles and not do_run and not do_postproc and not do_plot:
        logger.warning("run PySDM called without any action")


# %% ----------------------------- RUN PROGRAM ------------------------------- #
if __name__ == "__main__":
    main()
