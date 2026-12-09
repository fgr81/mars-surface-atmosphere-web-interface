#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Sand-flux datasets for one simulation, all algorithms/thresholds.
#   usage: batch_sand_flux.sh <SIM>      e.g. batch_sand_flux.sh 00
# Reads  $MARS_SIMS_DIR/<SIM>/04008.atmos_daily.nc
# Writes $MARS_PLOTS_DIR/<SIM>/sand_flux_data/<alg>__th_<th>.nc
source "$(dirname "$0")/common.sh"
sim="${1:?usage: $0 <SIM>}"
cd "$(dirname "$0")/.."
{
  for th in "${RUBANENKO_TH[@]}"; do echo "$sim rubanenko_2023 $th"; done
  echo "$sim kok_2010 $KOK_TH"
} | xargs -P "$JOBS" -L1 python calcola_sand_flux2.py
