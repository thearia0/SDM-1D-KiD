"""
Copyright (c) 2026 MPI-M, Clara Bayley


----- SDM-1D-KiD -----
File: run_cleo.py
Project: scripts
Created Date: Thursday 19th November 2026
Author: Clara Bayley (CB)
Additional Contributors:
-----
License: BSD 3-Clause "New" or "Revised" License
https://opensource.org/licenses/BSD-3-Clause
-----
File Description:
This script runs the entire workflow for the Cleo 1-D KiD (generate inputfiles,
run model, post-process output and plot results of an ensemble). It assumes
you have already compiled Cleo's python bindings.
"""

# %% ---------------------------- GLOBAL IMPORTS ----------------------------- #
import logging

logging.basicConfig(
    format="%(levelname)s: %(name)s(%(funcName)s): %(message)s", level=logging.INFO
)
logger = logging.getLogger("run_cleo." + __name__)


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
        help="Run Cleo 1-D KiD",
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
        "--path2bindings",
        type=Path,
        default=None,
        help="Path to build directory of Cleo's python bindings (default is path2build)",
    )
    parser.add_argument(
        "--max_parallel",
        type=int,
        default=1,
        help="Maximum number of ensemble members to run at the same time (default is 1, i.e. one after another)",
    )
    parser.add_argument(
        "--nthreads",
        type=int,
        default=None,
        help="OpenMP threads per ensemble member (default for max_parallel > 1 is available CPUs / max_parallel)",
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
    path2ensemble, tmppath, sharepath, binpath, postprocpath, savefigpaths=None
):
    if not path2ensemble.exists():
        logger.warning(
            "path to ensemble doesn't exist, making directory and its parents"
        )

    path2ensemble.mkdir(exist_ok=True, parents=True)
    tmppath.mkdir(exist_ok=True, parents=False)
    sharepath.mkdir(exist_ok=True, parents=False)
    binpath.mkdir(exist_ok=True, parents=False)
    postprocpath.mkdir(exist_ok=True, parents=False)

    if savefigpaths is not None:
        for figpath in savefigpaths:
            figpath.mkdir(exist_ok=True, parents=False)


def generate_random_alpha_seeds(ensemble_size):
    import numpy as np

    base_seed = int(np.random.SeedSequence().entropy)
    return [
        int(child.generate_state(1, dtype=np.uint32)[0])
        for child in np.random.SeedSequence(base_seed).spawn(ensemble_size)
    ]


def available_cpus():
    """Sorted list of the CPUs this process may run on (e.g. those allocated by Slurm),
    or of all the CPUs if the OS can't tell (e.g. on macOS)."""
    import os

    if hasattr(os, "sched_getaffinity"):
        return sorted(os.sched_getaffinity(0))
    return list(range(os.cpu_count()))


# %% ----------------------- MAIN FUNCTION DEFINITIONS ----------------------- #
def inputfiles(
    path2bindings, tmppath, sharepath, binpath, figpath, ensemble_name, ensemble_size
):
    from pathlib import Path

    import numpy as np

    from sdm_1d_kid.cleo import generate_inputfiles

    ### --- INPUT PARAMETERS FOR ENSEMBLE --- ###
    gen_config = True
    gen_gbxs = True
    gen_supers = True

    ### directories and filenames for ensemble
    constants_filename = (
        path2bindings / "_deps" / "cleo-src" / "libs" / "cleoconstants.hpp"
    )
    grid_filename = sharepath / "dimlessGBxboundaries.dat"

    ### grid_geometry
    zmin = -25  # minimum z-coord of domain [m]
    zmax = 3200  # maximum z-coord of domain [m]
    zdelta = 25  # z-spacing of gridboxes in domain [m]

    ### superdroplet_initialisation
    ### *(!)Note:* if changing geomean or geosig, be mindful of MINRADIUS/MAXRADIUS in config.yaml
    numconc = 50e6  # number conc. of initial droplet spectrum [m^-3]
    geomean = 4.0e-8  # geometric mean radius of initial droplet spectrum [m]
    geosig = 1.4  # geometric standard deviation of initial droplet spectrum
    nsupers_pergbx = 256  # no. of super-droplets per gridbox to initialise
    alpha = 1.0  # sampling param: 0 -> const xi, 1 -> xi follows spectrum;
    alpha_seeds = generate_random_alpha_seeds(
        ensemble_size
    )  # seeds for random number generator for alpha sampling (seed = an integer)
    xi_by_dry_air_density = (
        False  # if True, initialise superdroplets according to dry air density profile
    )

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

    ### timesteps
    CONDTSTEP = 0.1  # time between SD condensation [s]
    COLLTSTEP = 1.25  # time between SD collision [s]
    MOTIONTSTEP = 1.25  # time between SDM motion [s]
    COUPLTSTEP = 1.25  # time between dynamic couplings [s]
    OBSTSTEP = 1.25  # time between SDM observations [s]
    T_END = 3600  # time span of integration from 0s to T_END [s]

    ### python_bindings
    enable_terminal_velocity = (
        True  # true enables terminal velocity in superdroplet motion
    )
    enable_condensation = True  # true enables condensation in microphysics
    enable_collisions = True  # true enables collisions in microphysics

    ### domain
    ngbxs = int(np.ceil((zmax - zmin) / zdelta))  # total number of gridboxes
    initnsupers = ngbxs * nsupers_pergbx  # initial no. of super-droplets to initialise
    maxnsupers = initnsupers * 2  # maximum number of SDs

    ### boundary_conditions
    LOWER_COORD3LIM = 0  # SDs added to domain with coord3 < LOWER_COORD3LIM [m]
    newnsupers = nsupers_pergbx  # number SDs to add to each gridbox below/above LOWER/UPPER_COORD3LIM
    NUMCONC_a = numconc  # number conc. of 1st droplet lognormal dist [m^-3]
    GEOMEAN_a = geomean  # geometric mean radius of 1st lognormal dist [m]
    geosigma_a = geosig  # geometric standard deviation of 1st lognormal dist

    ### booleans for figures of grid and superdroplet initial conditions
    print_info = False
    show_figures = False
    save_figures = True

    for n in range(ensemble_size):
        ### --- INPUT PARAMETERS FOR EACH RUN --- ###
        ### labels and filenames for single run
        run_name = f"{ensemble_name}_{n}"
        config_filename = tmppath / f"config_{run_name}.yaml"
        initsupers_filename = sharepath / f"dimlessSDsinit_{run_name}.dat"
        setup_filename = binpath / f"setup_{run_name}.txt"
        zarrbasedir = binpath / f"{run_name}.zarr"
        figlabel = f"_{run_name}"

        ### --- GENERATE INPUT FILES --- ###
        path2sdm1dkid = Path(__file__).parent.parent.resolve()
        src_config_filename = (
            path2sdm1dkid / "src" / "extern" / "cleo" / "draft_config.yaml"
        )
        config_params = {
            "ensemble_name": ensemble_name,
            "ensemble_size": ensemble_size,
            "run_name": run_name,
            "constants_filename": str(constants_filename),
            "grid_filename": str(grid_filename),
            "initsupers_filename": str(initsupers_filename),
            "setup_filename": str(setup_filename),
            "zarrbasedir": str(zarrbasedir),
            "zmin": zmin,
            "zmax": zmax,
            "zdelta": zdelta,
            "numconc": numconc,
            "geomean": geomean,
            "geosig": geosig,
            "nsupers_pergbx": nsupers_pergbx,
            "alpha": alpha,
            "alpha_seed": alpha_seeds[n],
            "xi_by_dry_air_density": xi_by_dry_air_density,
            "wmax_const": wmax_const,
            "tscale_const": tscale_const,
            "is_exner_novapour": is_exner_novapour,
            "is_exner_novapour_uniformrho": is_exner_novapour_uniformrho,
            "is_approx_drhod_dz": is_approx_drhod_dz,
            "psurf_hpa": psurf_hpa,
            "timestep": COUPLTSTEP,
            "t_end": T_END,
            "ngbxs": ngbxs,
            "initnsupers": initnsupers,
            "maxnsupers": maxnsupers,
            "CONDTSTEP": CONDTSTEP,
            "COLLTSTEP": COLLTSTEP,
            "MOTIONTSTEP": MOTIONTSTEP,
            "COUPLTSTEP": COUPLTSTEP,
            "OBSTSTEP": OBSTSTEP,
            "T_END": T_END,
            "LOWER_COORD3LIM": LOWER_COORD3LIM,
            "UPPER_COORD3LIM": zmax,
            "newnsupers": newnsupers,
            "NUMCONC_a": NUMCONC_a,
            "GEOMEAN_a": GEOMEAN_a,
            "geosigma_a": geosigma_a,
            "enable_terminal_velocity": enable_terminal_velocity,
            "enable_condensation": enable_condensation,
            "enable_collisions": enable_collisions,
        }
        generate_inputfiles.main(
            config_filename,
            gen_config=gen_config,
            gen_gbxs=gen_gbxs,
            gen_supers=gen_supers,
            src_config_filename=src_config_filename,
            config_params=config_params,
            print_info=print_info,
            show_figures=show_figures,
            save_figures=save_figures,
            savefigpath=figpath,
            figlabel=figlabel,
        )

        gen_gbxs = False  # only need one grid file for whole ensemble of runs


def run_model(path2bindings, tmppath, max_parallel=1, nthreads=None, logdir=None):
    """Run each member of the ensemble (one per YAML config file in tmppath) as its own
    OS process.

    By default (max_parallel=1) members run one after another with your environment's
    OpenMP settings (except OMP_NUM_THREADS is set to 'nthreads' if it is given).
    For max_parallel > 1 see ``run_model_parallel``.
    """
    import glob
    import os
    import subprocess
    import sys

    ### export path to cleo_python_bindings as environment variable
    path2cleo_python_bindings = (
        path2bindings / "_deps" / "cleo-build" / "cleo_python_bindings"
    )
    os.environ["CLEO_PYTHON_BINDINGS"] = str(path2cleo_python_bindings)

    config_files = sorted(glob.glob(os.path.join(tmppath, "*.yaml")))
    if not config_files:
        raise ValueError(
            f"Cannot run Cleo: no configuration files found in search for {tmppath}/*.yaml"
        )

    if max_parallel > 1:
        run_model_parallel(config_files, max_parallel, nthreads, logdir=logdir)
    else:
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        if nthreads is not None:
            env["OMP_NUM_THREADS"] = str(nthreads)
        for config_filename in config_files:
            ### equivalent to ``run.main(config_filename)`` but launches separate OS processes
            subprocess.run(
                [sys.executable, "-m", "sdm_1d_kid.cleo.run", str(config_filename)],
                env=env,
                check=True,
            )


def run_model_parallel(config_files, max_parallel, nthreads=None, logdir=None):
    """Run the members of the ensemble (one per YAML config file) as their own OS
    processes, with up to 'max_parallel' members running at the same time (limited to
    the number of available CPUs).

    Each member gets 'nthreads' OpenMP threads (default is the available CPUs divided
    evenly between the members running at the same time) bound to its own set of CPUs
    (via OMP_NUM_THREADS, OMP_PLACES and OMP_PROC_BIND, which are set here for each
    member and so override any exported beforehand), so that members running at the
    same time don't compete for the same cores. The output of each member is written
    to a log file, "[config file name].log", in 'logdir' (default is next to its config
    file).
    """
    import os
    import queue
    import subprocess
    import sys
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path

    ### split available CPUs between the members that run at the same time
    cpus = available_cpus()
    nparallel = max(min(max_parallel, len(config_files), len(cpus)), 1)
    nthreads = len(cpus) // nparallel if nthreads is None else nthreads
    if nthreads < 1 or nparallel * nthreads > len(cpus):
        raise ValueError(
            f"Cannot run Cleo: {nparallel} member(s) x {nthreads} thread(s) doesn't fit "
            f"on the {len(cpus)} available CPU(s)"
        )
    slots = queue.Queue()  # each slot is a set of CPUs free for one member
    for n in range(nparallel):
        slots.put(cpus[n * nthreads : (n + 1) * nthreads])
    logger.info(
        f"running {len(config_files)} Cleo ensemble member(s), {nparallel} at a time "
        f"with {nthreads} OpenMP thread(s) each"
    )

    def run_member(config_filename):
        slot = slots.get()
        try:
            env = os.environ.copy()
            env["OMP_NUM_THREADS"] = str(nthreads)
            env["OMP_PROC_BIND"] = "close"
            env["OMP_PLACES"] = ",".join(f"{{{c}}}" for c in slot)
            logfile = Path(config_filename).with_suffix(".log")
            if logdir is not None:
                logfile = Path(logdir) / logfile.name
            logger.info(f"running Cleo run {config_filename} (log: {logfile})")
            with open(logfile, "w") as log:
                ### equivalent to ``run.main(config_filename)`` but in its own process
                subprocess.run(
                    [sys.executable, "-m", "sdm_1d_kid.cleo.run", str(config_filename)],
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=True,
                )
        finally:
            slots.put(slot)

    if logdir is not None:
        Path(logdir).mkdir(exist_ok=True, parents=True)

    with ThreadPoolExecutor(max_workers=nparallel) as pool:
        futures = [pool.submit(run_member, cnfg) for cnfg in config_files]
        for future in futures:
            future.result()  # re-raises the error of any member that failed


def postprocess(tmppath, binpath, postprocpath):
    import glob
    import os

    from sdm_1d_kid.cleo import postprocess

    config_files = sorted(glob.glob(os.path.join(tmppath, "*.yaml")))
    setup_files = sorted(glob.glob(os.path.join(binpath, "*.txt")))
    run_datasets = sorted(glob.glob(os.path.join(binpath, "*.zarr")))
    if not config_files or not setup_files or not run_datasets:
        raise ValueError(
            f"Cannot postprocess Cleo: no output data found in search of {binpath}"
        )
    else:
        postprocess.main(
            config_files[0], setup_files[0], run_datasets, postprocpath=postprocpath
        )


def plot_results(postprocpath, ensemble_name, figpath):
    import glob
    import os
    from pathlib import Path

    from sdm_1d_kid.plot import one_ensemble

    ensemble_datasets = sorted(glob.glob(os.path.join(postprocpath, "*.zarr")))
    if not ensemble_datasets:
        raise ValueError(
            f"Cannot plot Cleo: no ensemble dataset found in search of {postprocpath}"
        )
    elif len(ensemble_datasets) > 1:
        raise ValueError(
            f"Cannot plot Cleo: search of {postprocpath} is ambiguous, more than one ensemble dataset found"
        )
    else:
        ensemble_dataset = Path(ensemble_datasets[0])
        if ensemble_dataset != postprocpath / f"{ensemble_name}.zarr":
            logger.warning(
                "plotting of Cleo ensemble dataset which doesn't match the ensemble name"
            )
        one_ensemble.main(
            ensemble_dataset=ensemble_dataset, model_name="Cleo", savefigpath=figpath
        )


# %% ----------------------------- MAIN PROGRAM ------------------------------ #
def main():
    ### --- SCRIPT INPUT PARAMETERS --- ###
    args = parse_arguments()
    path2build = args.path2build.resolve()
    path2bindings = (
        args.path2bindings.resolve() if args.path2bindings is not None else path2build
    )
    do_inputfiles = args.do_inputfiles
    do_run = args.do_run
    do_postproc = args.do_postproc
    do_plot = args.do_plot
    ensemble_name = args.ensemble_name
    ensemble_size = args.ensemble_size

    ### directories for specific ensemble
    path2ensemble = path2build / "cleo" / ensemble_name
    tmppath = path2ensemble / "tmp"
    sharepath = path2ensemble / "share"
    binpath = path2ensemble / "bin"
    postprocpath = path2ensemble / "postproc"
    resultspath = postprocpath / "results"

    if do_inputfiles:
        logger.info("generating inputfiles")
        make_directories(
            path2ensemble,
            tmppath,
            sharepath,
            binpath,
            postprocpath,
            savefigpaths=[binpath, resultspath],
        )
        inputfiles(
            path2bindings,
            tmppath,
            sharepath,
            binpath,
            binpath,
            ensemble_name,
            ensemble_size,
        )
        logger.info("generating inputfiles -> completed")

    if do_run:
        logger.info("running Cleo 1-D KiD model")
        run_model(
            path2bindings,
            tmppath,
            max_parallel=args.max_parallel,
            nthreads=args.nthreads,
            logdir=args.logdir,
        )
        logger.info("running Cleo 1-D KiD model -> completed")

    if do_postproc:
        logger.info("post-processing Cleo 1-D KiD output")
        postprocess(tmppath, binpath, postprocpath)
        logger.info("post-processing Cleo 1-D KiD output -> completed")

    if do_plot:
        logger.info("plotting results of Cleo 1-D KiD")
        plot_results(postprocpath, ensemble_name, resultspath)
        logger.info("plotting results of Cleo 1-D KiD -> completed")

    if not do_inputfiles and not do_run and not do_postproc and not do_plot:
        logger.warning("run Cleo called without any action")


# %% ----------------------------- RUN PROGRAM ------------------------------- #
if __name__ == "__main__":
    main()
