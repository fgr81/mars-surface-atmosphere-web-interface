#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# CF-compliant NetCDF maps + shapefiles for one simulation.
#   usage: batch_maps.sh <SIM>
# Reads  $MARS_PLOTS_DIR/<SIM>/sand_flux_data
# Writes $MARS_SHAPES_DIR/<SIM>
source "$(dirname "$0")/common.sh"
sim="${1:?usage: $0 <SIM>}"
cd "$(dirname "$0")/.."
in="$MARS_PLOTS_DIR/$sim/sand_flux_data"
out="$MARS_SHAPES_DIR/$sim"
mkdir -p "$out"
{
  echo "--alg kok_2010 --folder $in --dest_folder $out"
  for th in "${RUBANENKO_TH[@]}"; do
    echo "--alg rubanenko_2023 --th $th --folder $in --dest_folder $out"
  done
} | xargs -P "$JOBS" -L1 python calcola_mappa2.py
