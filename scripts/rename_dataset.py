"""
Copyright (c) 2026 MPI-M, Clara Bayley


----- SDM-1D-KiD -----
File: rename_dataset.py
Project: scripts
Created Date: Thursday 10th December 2026
Author: Clara Bayley (CB)
Additional Contributors:
-----
License: BSD 3-Clause "New" or "Revised" License
https://opensource.org/licenses/BSD-3-Clause
-----
File Description:
Rename a post-processed (Cleo, PySDM or bulk scheme) ensemble dataset,
"<ensemble_name>.zarr", to "<new_name>.zarr" in the same directory and set its
ensemble_name attribute to <new_name>. With --rename_ensembledir the
ensemble's directory, <ensemble_name>/ in
".../<ensemble_name>/postproc/<ensemble_name>.zarr", is renamed to
<new_name>/ too. (Files inside it, e.g. run datasets and configs,
keep their old names.) The first time a dataset is renamed, its
original ensemble_name is kept in an "original_ensemble_name" attribute.
Only the (zarr v2) metadata is edited; the data itself is not rewritten.

usage: uv run python ./scripts/rename_dataset.py <path/to/dataset.zarr> <new_name> [--rename_ensembledir]
"""

import argparse
import json
from pathlib import Path


def rename_attrs(attrs, new_name):
    """Set ensemble_name to 'new_name' and, if not already set, keep the original."""
    if "bulk_scheme_config" in attrs:  # bulk: configuration stored as one json string
        config = json.loads(attrs["bulk_scheme_config"])
        config.setdefault("original_ensemble_name", config["ensemble_name"])
        config["ensemble_name"] = new_name
        attrs["bulk_scheme_config"] = json.dumps(config, indent=2)
    else:  # Cleo and PySDM: one attribute per (flattened) config key
        key = "config.run_ensemble.ensemble_name"
        attrs.setdefault("config.run_ensemble.original_ensemble_name", attrs[key])
        attrs[key] = new_name
    return attrs


def main(dataset, new_name, rename_ensembledir=False):
    dataset = dataset.resolve()
    new_dataset = dataset.parent / f"{new_name}.zarr"
    if new_dataset.exists():
        raise FileExistsError(f"Cannot rename dataset: {new_dataset} already exists")

    ensembledir = dataset.parent.parent  # i.e. .../<ensemble_name>/postproc/../
    new_ensembledir = ensembledir.parent / new_name
    if rename_ensembledir:  # check before renaming anything
        if dataset.parent.name != "postproc" or ensembledir.name != dataset.stem:
            raise ValueError(
                f"Cannot rename ensemble directory: {dataset} is not in "
                f".../{dataset.stem}/postproc/"
            )
        if new_ensembledir.exists():
            raise FileExistsError(
                f"Cannot rename ensemble directory: {new_ensembledir} already exists"
            )

    # global attributes are in .zattrs and (if consolidated) again in .zmetadata
    zattrs = dataset / ".zattrs"
    zattrs.write_text(
        json.dumps(rename_attrs(json.loads(zattrs.read_text()), new_name), indent=4)
    )
    zmetadata = dataset / ".zmetadata"
    if zmetadata.is_file():
        meta = json.loads(zmetadata.read_text())
        rename_attrs(meta["metadata"][".zattrs"], new_name)
        zmetadata.write_text(json.dumps(meta, indent=4))

    dataset.rename(new_dataset)
    print(f"renamed {dataset} to {new_dataset}")

    if rename_ensembledir:
        ensembledir.rename(new_ensembledir)
        print(f"renamed {ensembledir} to {new_ensembledir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("File Description:")[1])
    parser.add_argument(
        "dataset", type=Path, help="path to post-processed .zarr dataset"
    )
    parser.add_argument("new_name", type=str, help="new ensemble name")
    parser.add_argument(
        "--rename_ensembledir",
        action="store_true",  # default False
        help="also rename the ensemble's directory (parent of postproc/) to new_name",
    )
    args = parser.parse_args()
    main(args.dataset, args.new_name, rename_ensembledir=args.rename_ensembledir)
