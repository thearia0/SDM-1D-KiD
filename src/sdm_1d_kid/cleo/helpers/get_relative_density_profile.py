"""
Copyright (c) 2026 MPI-M, Clara Bayley


----- SDM-1D-KiD -----
File: get_relative_density_profile.py
Project: helpers
Created Date: Friday 20th November 2026
Author: Clara Bayley (CB)
Additional Contributors:
-----
License: BSD 3-Clause "New" or "Revised" License
https://opensource.org/licenses/BSD-3-Clause
-----
File Description:
Method to get dictionary of {gbxindex: relative_dry_air_density}
to set initial dry air density profile relative to density in standard (dry)
Temp. and pressure conditions when superdroplet xi (number concentration)
initialisation requires it (see generate_inputfiles.py)
"""


def get_relative_dry_air_density_profile(grid_filename, kid_config):
    import numpy as np
    from cleopy.gbxboundariesbinary_src import read_gbxboundaries as rgrid
    from PyMPDATA_examples.Shipway_and_Hill_2012 import si
    from scipy import constants as sci

    from sdm_1d_kid.pympdata_driver.settings import Settings

    ### Constants copied from PySDM/physics/constants_defaults.py
    P_STP, T_STP = 101325.0, 288.15  # [Pa], [K]
    R_str, Md = sci.R, 28.966 / 1000  # [J/K/mole], [kg/mole]
    Rd = R_str / Md
    rho_STP = P_STP / (Rd * T_STP)  # [kg/m^3] dry density in standard T and P

    ### add SI units to config variables
    p_surf = float(kid_config["psurf_hpa"]) * si.hPa
    z_min = float(kid_config["zmin"]) * si.m
    z_max = float(kid_config["zmax"]) * si.m
    dz = float(kid_config["zdelta"]) * si.m
    is_exner_novapour = kid_config["is_exner_novapour"]
    is_exner_novapour_uniformrho = kid_config["is_exner_novapour_uniformrho"]
    is_approx_drhod_dz = kid_config["is_approx_drhod_dz"]

    ### dummy settings just to get the dry air density profile
    settings = Settings(
        dt=None,
        dz=dz,
        wmax_const=None,
        tscale_const=None,
        t_max=None,
        z_min=z_min,
        z_max=z_max,
        p_surf=p_surf,
        is_exner_novapour=is_exner_novapour,
        is_exner_novapour_uniformrho=is_exner_novapour_uniformrho,
        is_approx_drhod_dz=is_approx_drhod_dz,
    )
    zfull = np.arange(z_min + dz / 2, z_max + dz / 2, dz)
    rhod_prof = settings.rhod(zfull)
    relative_rhod = rhod_prof / rho_STP

    gbxbounds = rgrid.read_dimless_gbxboundaries_binary(grid_filename, isprint=False)

    assert len(relative_rhod) == len(gbxbounds.keys()), (
        "number of gbxindexes and number of relative density values are not equal"
    )

    return dict(zip(gbxbounds.keys(), relative_rhod))
