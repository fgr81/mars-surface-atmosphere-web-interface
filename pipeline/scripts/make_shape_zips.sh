#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Zip the shapefiles so that the web page can offer them for download.
#   usage: make_shape_zips.sh <SIM> [<SIM> ...]
# Reads  $MARS_SHAPES_DIR/<SIM>/shape__<alg>__th_<th>_points.*
# Writes $SHAPE_ZIPS_DIR/<SIM>/shape__sim_<SIM>__<alg>__th_<th>_points.zip
source "$(dirname "$0")/common.sh"
[ $# -ge 1 ] || { echo "usage: $0 <SIM> [<SIM> ...]" >&2; exit 1; }
prefix='shape__'; suffix='_points'
ths=(0.001 0.01 0.02 0.03 0.04 0.05 0.06 0.07 0.08 0.09 0.1)
for sim in "$@"; do
  mkdir -p "$SHAPE_ZIPS_DIR/$sim"
  for th in "${ths[@]}"; do
    z="$SHAPE_ZIPS_DIR/$sim/${prefix}sim_${sim}__rubanenko_2023__th_${th}${suffix}.zip"
    rm -f "$z"
    zip -j "$z" "$MARS_SHAPES_DIR/$sim/${prefix}rubanenko_2023__th_${th}${suffix}".*
  done
  z="$SHAPE_ZIPS_DIR/$sim/${prefix}sim_${sim}__kok_2010__th_0.01${suffix}.zip"
  rm -f "$z"
  zip -j "$z" "$MARS_SHAPES_DIR/$sim/${prefix}kok_2010__th_0.01${suffix}".*
done
