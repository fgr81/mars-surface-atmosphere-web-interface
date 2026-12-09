# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2025-2026 Fabio Massimo Grasso and co-authors
# Part of the Martian Surface/Atmosphere Web Interface (see LICENSE).
# -*- coding: utf-8 -*-
#"""
# 7/4/2024 Lori Fenton lfenton@seti.org
# Given an input of (downwind-pointing) sand flux vectors (magnitude and direction), this
# plots a polar histogram of (downwind) sand fluxes, RDD, MGBNT bedform alignment,
# MGBNT bedform obliquity, and MSF bedform alignment. 
#
#"""

import csv
import matplotlib.pyplot as plt
from matplotlib.patches import Wedge
import numpy as np
import pylab 
import sys
import xarray as xr
import os
import glob 
import logging 
import shutil



def BF_bedinstability(input_dirs, input_fluxes, _gamma):
    num_trend_dirs = 180
    trend_dirs = np.arange(num_trend_dirs)
    
    # Vettorizzazione invece del doppio loop
    angles = np.abs(np.radians(input_dirs[:, None] - trend_dirs))
    sin_angles = np.sin(angles)
    q_perp = input_fluxes[:, None] * (1 + _gamma * np.abs(sin_angles)) * np.abs(sin_angles)
    
    q_perp_sum = np.sum(q_perp, axis=0)
    gbnt_dir = trend_dirs[np.argmax(q_perp_sum)]
    
    return gbnt_dir

def finger_mode_direction(input_dirs, input_fluxes, gamma):
    num_trend_dirs = 360
    trend_dirs = np.arange(num_trend_dirs)

    # Calcolo vettorizzato
    angles = np.radians(input_dirs[:, None] - trend_dirs)
    sin_angles = np.sin(angles)
    abs_sin_angles = np.abs(sin_angles)

    q_perp = input_fluxes[:, None] * (1 + gamma * abs_sin_angles) * sin_angles
    q_parl = input_fluxes[:, None] * (1 + gamma * abs_sin_angles) * np.cos(angles)

    q_perp_sum = np.sum(q_perp, axis=0)
    q_parl_sum = np.sum(q_parl, axis=0)

    sign_changes = np.diff(np.sign(q_perp_sum))
    zero_crossing_indices = np.where(np.abs(sign_changes) == 2)[0]
    positive_q_parl_indices = zero_crossing_indices[np.abs(q_parl_sum[zero_crossing_indices]) > 0]

    if len(positive_q_parl_indices) > 0:
        max_parl_index = positive_q_parl_indices[np.argmax(q_parl_sum[positive_q_parl_indices])]
        finger_dir = trend_dirs[max_parl_index]
    else:
        finger_dir = None

    return finger_dir

def rdd_obl(input_dirs, input_fluxes, gbnt_dir):
    # Calcolo vettorizzato
    dir_x = input_fluxes * np.sin(np.radians(input_dirs))
    dir_y = input_fluxes * np.cos(np.radians(input_dirs))

    rdd = np.degrees(np.arctan2(np.sum(dir_y), np.sum(dir_x)))
    rdd = np.where(rdd > 90, 450 - rdd, 90 - rdd)

    obliquity = np.abs(rdd - gbnt_dir)
    obliquity = np.select([
        (obliquity > 90) & (obliquity <= 180),
        (obliquity > 180) & (obliquity <= 270),
        (obliquity > 270) & (obliquity <= 360)
    ], [
        180 - obliquity,
        obliquity - 180,
        360 - obliquity
    ], default=obliquity)

    return rdd, obliquity



