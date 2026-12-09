# SPDX-License-Identifier: GPL-3.0-or-later
# Shared settings for the batch scripts (sourced, not executed).
set -euo pipefail
JOBS="${JOBS:-4}"
# thresholds (tau_it, Pa) used by the Martin & Kok (2017)-type flux law
RUBANENKO_TH=(0.001 0.005 0.01 0.02 0.03 0.04 0.05 0.06 0.07 0.08 0.09 0.1)
KOK_TH=0.01
