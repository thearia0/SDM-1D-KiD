#!/bin/bash
#SBATCH --job-name=run_sdm_1d_kid
#SBATCH --partition=compute
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --hint=nomultithread
#SBATCH --mem=0
#SBATCH --time=02:30:00
#SBATCH --mail-user=clara.bayley@mpimet.mpg.de
#SBATCH --mail-type=FAIL
#SBATCH --account=mh0731
#SBATCH --output=./build/log/run_sdm_1d_kid.%j.out
#SBATCH --error=./build/log/run_sdm_1d_kid.%j.out

### script to launch python scripts for ensembles of runs of various 1-D KiD setups,
### either for Levante HPC or a generic "vanilla" computer.
### It assumes you have already compiled Cleo's python bindings (compile_cleo_python_bindings.sh)

jobid=${SLURM_JOB_ID:-"$(date +%Y%m%d_%H%M%S)"} # Job ID for naming logs folders

### ------------------ input parameters ---------------- ###
### ------- You may want to edit these lines to -------- ###
### --------- specify your build configuration --------- ###
### ---------------------------------------------------- ###

### ------------- generic input parameters ------------- ###
### _NOTE_: best to use absolute paths here
machine=${1:-"levante"}                                    # machine, either "levante" or "vanilla"
model=${2:-"cleo"}                                         # model, either "cleo" "pysdm" or "bulk"
run_flags=${3:-""}                                         # flags to pass to run_[model].py script
path2sdm1dkid=${4:-"/home/m/m300950/SDM-1D-KiD"}           # path to SDM-1D-KiD repository
path2build=${5:-"/home/m/m300950/SDM-1D-KiD/build"}        # path to build directory (will be created)
python=${6:-"/home/m/m300950/SDM-1D-KiD/.venv/bin/python"} # path to sdm1dkid python interpreter
path2bindings=${7:-"${path2build}"}                        # path to build directory of Cleo's python bindings
### ---------------------------------------------------- ###

### --------- extra run parameters for Cleo ---------- ###
cleo_ensemble_name="testing"
cleo_ensemble_size=10
cleo_max_parallel=8 # max. no. of ensemble members to run at the same time (1 = one after another)
cleo_nthreads=16    # OpenMP threads per member ("" = default, see run_cleo.py)
cleo_logdir="./build/log/${jobid}_runs/cleo"      # directory for logs of members run in parallel ("" = default, see run_cleo.py)
### ---------------------------------------------------- ###

### ------- extra run parameters for bulk scheme ------- ###
bulk_ensemble_name="testing"
bulk_ensemble_size=1
### ---------------------------------------------------- ###

### ------- extra run parameters for pysdm scheme ------- ###
pysdm_ensemble_name="testing"
pysdm_ensemble_size=10
pysdm_max_parallel=30 # max. no. of ensemble members to run at the same time (1 = one after another)
pysdm_logdir="./build/log/${jobid}_runs/pysdm"      # directory for logs of members run in parallel ("" = default, see run_pysdm.py)
### ---------------------------------------------------- ###

### ---------------------------------------------------- ###
### ---------------------------------------------------- ###
### ---------------------------------------------------- ###

### ------------------ check arguments ----------------- ###
if [[ "${machine}" != "levante" && "${machine}" != "vanilla" ]]; then
    echo "Error: ${machine} machine not recognised. Please choose either 'levante' or 'vanilla'"
    exit 1
fi

if [[ "${model}" != "cleo" && "${model}" != "pysdm" && "${model}" != "bulk" ]]; then
    echo "Error: ${model} model not recognised. Please choose either 'cleo', 'pysdm' or 'bulk'"
    exit 1
fi
### ---------------------------------------------------- ###

### --- set relevant compiler, packages and paths ------ ###
source "${path2sdm1dkid}/scripts/bash/helpers/${machine}.sh"
load_runtime_packages "${path2sdm1dkid}" "${path2bindings}"
### ---------------------------------------------------- ###

### ----------------- print build bindings ------------- ###
echo "### --------------- Build Inputs -------------- ###"
echo "machine=${machine}"
echo "python=${python}"
echo "running model=${model}"
echo "run flags=${run_flags}"
echo "SDM 1-D KiD directory=${path2sdm1dkid}"
echo "build directory=${path2build}"

if [[ "${model}" == "cleo" ]]; then
  echo "Cleo ensemble name=${cleo_ensemble_name}"
  echo "Cleo ensemble size=${cleo_ensemble_size}"
  echo "Cleo bindings build directory=${path2bindings}"
  echo "Cleo max. ensemble members at the same time=${cleo_max_parallel}"
  echo "Cleo OpenMP threads per member=${cleo_nthreads:-"(default)"}"
  echo "Cleo log directory for members run in parallel=${cleo_logdir:-"(default)"}"
fi

if [[ "${model}" == "bulk" ]]; then
  echo "Bulk ensemble name=${bulk_ensemble_name}"
  echo "Bulk ensemble size=${bulk_ensemble_size}"
fi

if [[ "${model}" == "pysdm" ]]; then
  echo "PySDM ensemble name=${pysdm_ensemble_name}"
  echo "PySDM ensemble size=${pysdm_ensemble_size}"
  echo "PySDM max. ensemble members at the same time=${pysdm_max_parallel}"
  echo "PySDM log directory for members run in parallel=${pysdm_logdir:-"(default)"}"
fi
echo "### ------------------------------------------- ###"
### ---------------------------------------------------- ###

### ------------------- run Cleo 1-D KiD --------------- ###
if [[ "${model}" == "cleo" ]]; then
  cmd="${python} ${path2sdm1dkid}/scripts/run_cleo.py \
    ${path2build} \
    --path2bindings ${path2bindings} \
    --max_parallel ${cleo_max_parallel} \
    ${cleo_nthreads:+--nthreads ${cleo_nthreads}} \
    ${cleo_logdir:+--logdir ${cleo_logdir}} \
    ${cleo_ensemble_name} \
    ${cleo_ensemble_size} \
    ${run_flags}"
  echo ${cmd}
  eval ${cmd}
fi
### ---------------------------------------------------- ###

### --------------- run bulk scheme 1-D KiD ------------ ###
if [[ "${model}" == "bulk" ]]; then
  cmd="${python} ${path2sdm1dkid}/scripts/run_bulk_scheme.py \
    ${path2build} \
    ${bulk_ensemble_name} \
    ${bulk_ensemble_size} \
    ${run_flags}"
  echo ${cmd}
  eval ${cmd}
fi
### ---------------------------------------------------- ###

### --------------- run pysdm scheme 1-D KiD ------------ ###
if [[ "${model}" == "pysdm" ]]; then
  cmd="${python} ${path2sdm1dkid}/scripts/run_pysdm.py \
    ${path2build} \
    --max_parallel ${pysdm_max_parallel} \
    ${pysdm_logdir:+--logdir ${pysdm_logdir}} \
    ${pysdm_ensemble_name} \
    ${pysdm_ensemble_size} \
    ${run_flags}"
  echo ${cmd}
  eval ${cmd}
fi
### ---------------------------------------------------- ###
