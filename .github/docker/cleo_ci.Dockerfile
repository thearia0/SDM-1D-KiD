# Image for building and running the Cleo 1-D KiD in our continuous integration (CI):
# Ubuntu with the system packages Cleo needs (MPI, NetCDF, LAPACK, libfyaml), YAXT and YAC
# already built, and uv. Built and pushed to the GitHub Container Registry by
# .github/workflows/build_ci_image.yaml and used by .github/workflows/test_cleo.yaml.
#
# Build locally with e.g.:
#   docker build -f .github/docker/cleo_ci.Dockerfile -t sdm-1d-kid-cleo-ci .github/docker
FROM ubuntu:24.04

ARG YAXT_VERSION=0.12.1
ARG YAC_VERSION=3.20.2
# YAXT and YAC are installed in ${YACYAXT_ROOT}/yaxt and ${YACYAXT_ROOT}/yac
ARG YACYAXT_ROOT=/opt/yacyaxt

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential gfortran cmake pkg-config git curl ca-certificates \
        libopenmpi-dev openmpi-bin libnetcdff-dev liblapack-dev libfyaml-dev \
    && rm -rf /var/lib/apt/lists/*

# CI jobs run as root inside the container, which OpenMPI otherwise refuses to do
ENV OMPI_ALLOW_RUN_AS_ROOT=1 \
    OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1

WORKDIR /tmp/build
RUN mkdir yaxt && cd yaxt \
    && curl -s -L "https://mpimet.files.academiccloud.de/s/NGgBGjDKkTyJonk/download?path=%2F&files=yaxt-gitlab-release-${YAXT_VERSION}.tar.gz" \
        | tar xz --strip-components=1 \
    && ./configure --without-regard-for-quality --without-example-programs \
        --without-perf-programs --with-pic --prefix=${YACYAXT_ROOT}/yaxt \
    && make -j 4 && make install

RUN mkdir yac && cd yac \
    && curl -s -L "https://mpimet.files.academiccloud.de/s/NGgBGjDKkTyJonk/download?path=%2F&files=yac-v${YAC_VERSION}.tar.gz" \
        | tar xz --strip-components=1 \
    && ./configure CFLAGS="-fPIC" CC=mpicc FC=mpif90 --disable-mpi-checks \
        --with-yaxt-root=${YACYAXT_ROOT}/yaxt --prefix=${YACYAXT_ROOT}/yac \
    && make -j 4 && make install

WORKDIR /
RUN rm -rf /tmp/build

# uv (installs python and the python packages from uv.lock when CI runs "uv sync")
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/
