"""
Copyright (c) 2026 MPI-M, Clara Bayley


----- SDM-1D-KiD -----
File: common.py
Project: helpers
Created Date: Monday 7th December 2026
Author: Clara Bayley (CB)
Additional Contributors:
-----
License: BSD 3-Clause "New" or "Revised" License
https://opensource.org/licenses/BSD-3-Clause
-----
File Description:
Helper functions shared between run_XXX.py scripts
"""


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
