# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2025-2026 Fabio Massimo Grasso and co-authors
# Part of the Martian Surface/Atmosphere Web Interface (see LICENSE).
# -*- coding: utf-8 -*-
import matplotlib.pyplot as plt
import numpy as np
import sys
import xarray as xr
import os
import logging
import shutil
from matplotlib.ticker import PercentFormatter


LOG_DIR = os.environ.get('LOG_DIR', '/log')
DATA_DIR = os.environ.get('DATA_DIR', '/data')

# Configurazione Logging
logging.basicConfig(filename=os.path.join(LOG_DIR, 'bedinstability_plot.log'),
                    level=logging.DEBUG,
                    format='%(asctime)s - %(levelname)s - %(filename)s - Line %(lineno)d - %(message)s')

# Parametri input
root_lavoro = sys.argv[1]
alg = sys.argv[2]
th = float(sys.argv[3])
gamma = float(sys.argv[4])
lat_point = float(sys.argv[5])
lon_point = float(sys.argv[6])

def BF_bedinstability(input_dirs, input_fluxes, _gamma): 
    """Calcolo ultra-veloce vettorizzato (Bed-instability mode)"""
    trend_dirs = np.arange(180)
    dirs_rad = np.radians(input_dirs[:, np.newaxis])
    trends_rad = np.radians(trend_dirs[np.newaxis, :])
    angle = np.abs(dirs_rad - trends_rad)
    sin_angle = np.abs(np.sin(angle))
    q_perp = input_fluxes[:, np.newaxis] * (1 + _gamma * sin_angle) * sin_angle
    q_perp_sum = np.sum(q_perp, axis=0)
    return trend_dirs[np.argmax(q_perp_sum)]

def finger_mode_direction(input_dirs, input_fluxes, _gamma):
    """Calcolo ultra-veloce vettorizzato (Elongation mode)"""
    trend_dirs = np.arange(360)
    dirs_rad = np.radians(input_dirs[:, np.newaxis])
    trends_rad = np.radians(trend_dirs[np.newaxis, :])
    angle = dirs_rad - trends_rad
    sin_abs = np.abs(np.sin(angle))
    q_perp_mat = input_fluxes[:, np.newaxis] * (1 + _gamma * sin_abs) * np.sin(angle)
    q_parl_mat = input_fluxes[:, np.newaxis] * (1 + _gamma * sin_abs) * np.cos(angle)
    q_perp_sum = np.sum(q_perp_mat, axis=0)
    q_parl_sum = np.sum(q_parl_mat, axis=0)
    sign_changes = np.diff(np.sign(q_perp_sum))
    zero_crossing_indices = np.where(np.abs(sign_changes) == 2)[0]
    if len(zero_crossing_indices) > 0:
        valid = zero_crossing_indices[q_parl_sum[zero_crossing_indices] > 0]
        if len(valid) > 0:
            return trend_dirs[valid[np.argmax(q_parl_sum[valid])]]
    return None

def rdd_obl(input_dirs, input_fluxes, gbnt_dir):
    dir_x = input_fluxes * np.sin(np.radians(input_dirs))
    dir_y = input_fluxes * np.cos(np.radians(input_dirs))
    rdd_x, rdd_y = dir_x.sum(), dir_y.sum()
    rdd = np.degrees(np.arctan2(rdd_y, rdd_x))
    rdd = np.where(rdd > 90, 450-rdd, 90-rdd)
    # Calcolo obliquità originale di Lori
    obliquity = np.abs(rdd - gbnt_dir)
    obliquity = np.where((obliquity>90) & (obliquity<=180), 180-obliquity, obliquity)
    obliquity = np.where((obliquity>180) & (obliquity<=270), obliquity-180, obliquity)
    obliquity = np.where((obliquity>270) & (obliquity<=360), 360-obliquity, obliquity)
    return rdd, obliquity

# --- CARICAMENTO DATI ---
url = f"{DATA_DIR}/{root_lavoro}/sand_flux_data/{alg}__th_{th}.nc"
new_ds = xr.open_dataset(url, decode_times=False)
input_dirs_ds = new_ds['downwind'].interp(lat=lat_point, lon=lon_point)
input_fluxes_ds = new_ds['q'].interp(lat=lat_point, lon=lon_point)

mask = ~np.isnan(input_dirs_ds.values)
input_dirs = input_dirs_ds.values[mask]
input_fluxes = input_fluxes_ds.values[mask]

if len(input_dirs) == 0:
    dest = f"{DATA_DIR}/{root_lavoro}/plots/{alg}__th_{th}__gamma_{gamma}__lat_{lat_point:.1f}__lon_{lon_point:.1f}_.svg"
    shutil.copy(f"{DATA_DIR}/no_data.svg", dest)
    exit(0)

# Calcoli
gbnt_dir = BF_bedinstability(input_dirs, input_fluxes, gamma)
finger_dir = finger_mode_direction(input_dirs, input_fluxes, gamma)
rdd, obliquity = rdd_obl(input_dirs, input_fluxes, gbnt_dir)

# --- PLOT (STILE ORIGINALE RIPRISTINATO) ---
num_bins = 72
wedge_size = 360/num_bins
radius, theta = np.histogram(input_dirs, bins=np.arange(num_bins + 1) * wedge_size, weights=input_fluxes)
radius_normalized = radius / radius.sum()

fig = plt.figure(figsize=(8, 8))
ax = plt.subplot(projection='polar')
ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))

# Istogramma con colore originale [0.5, 0.5, 0.5, 1]
ax.bar(np.radians(theta[:-1]), radius_normalized, width=np.radians(wedge_size), 
       bottom=0.0, color=[0.5, 0.5, 0.5, 1], edgecolor='none')

ax.set_theta_zero_location('N')
ax.set_theta_direction(-1)
ax.spines['polar'].set_visible(False)

# Titolo identico all'originale
plot_title = 'Bed-instability obliquity = ' + str('{:.0f}').format(float(obliquity)) + '°'
ax.set_title(plot_title, size=16, pad=20)

# Calcolo scale per frecce
radial_ticks = ax.get_yticks()
tick_scale = radial_ticks[-1]
arrow_head_width = 0.1 * tick_scale / radius_normalized.max()
arrow_head_length = 0.2 * tick_scale

# Disegno Trend (Linea Rossa lunga tutto il raggio)
ax.plot([np.radians(gbnt_dir), np.radians(gbnt_dir)], [0, tick_scale], 
        linewidth=2, color=[1,0,0,1], label='Bed-instability trend: '+str(gbnt_dir)+'°')
ax.plot([np.radians(gbnt_dir)+np.pi, np.radians(gbnt_dir)+np.pi], [0, tick_scale], 
        linewidth=2, color=[1,0,0,1])

# Disegno RDD (Freccia Nera)
ax.arrow(np.radians(rdd), 0, 0, 0.8*tick_scale, linewidth=2, color=[0,0,0,1],
         head_width=arrow_head_width, head_length=arrow_head_length, 
         label='RDD: '+str('{:.0f}'.format(rdd)+'°'))

# Disegno Finger (Freccia Blu)
if finger_dir is not None:
    ax.arrow(np.radians(finger_dir), 0, 0, 0.8*tick_scale, linewidth=2, color=[0,0,1,1],
             head_width=arrow_head_width, head_length=arrow_head_length, 
             label='Elongation direction: '+str(finger_dir)+'°')

# Legenda con posizione originale complessa
legend_angle = np.deg2rad(250)
ax.legend(loc='lower right', bbox_to_anchor=(0.5+np.cos(legend_angle)/2, 0.5+np.sin(legend_angle)/2))

# Salvataggio con formattazione robusta :g
fig_filename = f"{DATA_DIR}/{root_lavoro}/plots/{alg}__th_{th}__gamma_{gamma}__lat_{float(lat_point):.1f}__lon_{float(lon_point):.1f}_.svg"

plt.savefig(fig_filename, bbox_inches='tight')
plt.close()
