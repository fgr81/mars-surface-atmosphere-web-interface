# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2025-2026 Fabio Massimo Grasso and co-authors
# Part of the Martian Surface/Atmosphere Web Interface (see LICENSE).
# -*- coding: utf-8 -*-
import numpy as np
import xarray as xr
import sys
import logging
import shutil
import matplotlib.pyplot as plt
from dask.distributed import Client
import os

# Configurazione Logging
LOG_DIR = os.environ.get('LOG_DIR', '.')
PLOTS_DIR = os.environ.get('MARS_PLOTS_DIR', '/plots')

logging.basicConfig(
    filename=os.path.join(LOG_DIR, 'region_plot2.log'),
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(filename)s - Line %(lineno)d - %(message)s'
)

# Parametri da riga di comando
root_lavoro = sys.argv[1]
alg = sys.argv[2]
th = float(sys.argv[3])
gamma = float(sys.argv[4])
lat_min = float(sys.argv[5])
lat_max = float(sys.argv[6])
lon_min = float(sys.argv[7])
lon_max = float(sys.argv[8])
TAG = sys.argv[9]

logging.debug(f"START -- Region: Lat[{lat_min}:{lat_max}] Lon[{lon_min}:{lon_max}]")

def BF_bedinstability(input_dirs, input_fluxes, _gamma):
    """Versione vettorizzata: calcola il trend della duna senza cicli for"""
    num_trend_dirs = 180
    trend_dirs = np.arange(num_trend_dirs)
    
    # Prepariamo le matrici per il broadcasting
    # input_dirs diventa (N, 1), trend_dirs diventa (1, 180)
    angle = np.radians(np.abs(input_dirs[:, np.newaxis] - trend_dirs[np.newaxis, :]))
    
    # Calcolo q_perp su tutta la matrice (N x 180)
    sin_angle = np.abs(np.sin(angle))
    q_perp = input_fluxes[:, np.newaxis] * (1 + _gamma * sin_angle) * sin_angle
    
    # Somma lungo l'asse dei flussi e trova il massimo
    q_perp_sum = np.sum(q_perp, axis=0)
    gbnt_dir = trend_dirs[np.argmax(q_perp_sum)]
    
    return gbnt_dir

def finger_mode_direction(input_dirs, input_fluxes, _gamma):
    """Versione vettorizzata per la modalità 'finger'"""
    num_trend_dirs = 360
    trend_dirs = np.arange(num_trend_dirs)
    
    angle = np.radians(input_dirs[:, np.newaxis] - trend_dirs[np.newaxis, :])
    sin_abs = np.abs(np.sin(angle))
    
    # Calcolo q_perp e q_parl matriciale
    q_perp = input_fluxes[:, np.newaxis] * (1 + _gamma * sin_abs) * np.sin(angle)
    q_parl = input_fluxes[:, np.newaxis] * (1 + _gamma * sin_abs) * np.cos(angle)
    
    q_perp_sum = np.sum(q_perp, axis=0)
    q_parl_sum = np.sum(q_parl, axis=0)
    
    # Trova i passaggi per lo zero di q_perp_sum
    sign_changes = np.diff(np.sign(q_perp_sum))
    zero_crossing_indices = np.where(np.abs(sign_changes) == 2)[0]
    
    if len(zero_crossing_indices) > 0:
        # Filtra dove q_parl è positivo e trova il massimo
        valid_indices = zero_crossing_indices[q_parl_sum[zero_crossing_indices] > 0]
        if len(valid_indices) > 0:
            max_idx = valid_indices[np.argmax(q_parl_sum[valid_indices])]
            return trend_dirs[max_idx]
    return None

def rdd_obl(input_dirs, input_fluxes, gbnt_dir):
    """Calcolo RDD e Obliquità"""
    dir_rad = np.radians(input_dirs)
    dir_x = (input_fluxes * np.sin(dir_rad)).sum()
    dir_y = (input_fluxes * np.cos(dir_rad)).sum()
    
    rdd = np.degrees(np.arctan2(dir_y, dir_x))
    rdd = (450 - rdd) if rdd > 90 else (90 - rdd)
    rdd = rdd % 360

    obliquity = np.abs(rdd - gbnt_dir)
    # Normalizzazione obliquità (0-90)
    if obliquity > 180: obliquity = 360 - obliquity
    if obliquity > 90: obliquity = 180 - obliquity
    
    return rdd, obliquity

# --- MAIN ---

if __name__ == "__main__":
    # Inizializza Dask con 10 core
    client = Client(n_workers=int(os.environ.get('DASK_WORKERS', 4)), threads_per_worker=1, memory_limit='4GB')
    
    url = f"{root_lavoro}/sand_flux_data/{alg}__th_{th}.nc"
    
    # Apriamo il dataset con Dask (chunking)
    # Sostituisci i nomi delle dimensioni se diversi (es. 'lat'/'lon' o 'latitude'/'longitude')
    ds = xr.open_dataset(url, decode_times=False, chunks={'lat': 5, 'lon': 5})
    
    # Selezione Regione
    subset = ds.sel(lat=slice(lat_min, lat_max), lon=slice(lon_min, lon_max))
    
    # Caricamento dati e appiattimento (qui avviene il calcolo parallelo)
    logging.debug("Caricamento dati in corso...")
    input_dirs = subset['downwind'].compute().values.flatten()
    input_fluxes = subset['q'].compute().values.flatten()
    
    # Pulizia NaN
    mask = ~np.isnan(input_dirs) & ~np.isnan(input_fluxes)
    input_dirs = input_dirs[mask]
    input_fluxes = input_fluxes[mask]
    
    if len(input_dirs) == 0:
        os.makedirs(f"{root_lavoro}/plots", exist_ok=True)
        target_path = f"{root_lavoro}/plots/{alg}__th_{th}__gamma_{gamma}__reg_{TAG}_.svg"
        shutil.copy(os.path.join(PLOTS_DIR, "no_data.svg"), target_path)
        logging.debug("Regione vuota, uscita.")
        sys.exit(0)

    # Calcoli Vettorizzati (Molto veloci)
    gbnt_dir = BF_bedinstability(input_dirs, input_fluxes, gamma)
    finger_dir = finger_mode_direction(input_dirs, input_fluxes, gamma)
    rdd, obliquity = rdd_obl(input_dirs, input_fluxes, gbnt_dir)
    
    # --- Plotting ---
    # --- Plotting (Ripristinato stile originale) ---
    num_bins = 72
    wedge_size = 360/num_bins
    
    radius, theta = np.histogram(input_dirs, bins=np.arange(num_bins + 1) * wedge_size, weights=input_fluxes)
    radius_normalized = radius / radius.sum() if radius.sum() > 0 else radius

    fig = plt.figure(figsize=(10, 8)) # Puoi regolare la dimensione se serve
    ax = plt.subplot(projection='polar')
    
    # Ripristinato colore originale [0.5, 0.5, 0.5, 1] e rimosso alpha
    ax.bar(
        np.radians(theta[:-1]), 
        radius_normalized, 
        width=np.radians(wedge_size),  
        bottom=0.0, 
        color=[0.5, 0.5, 0.5, 1]
    )
    
    ax.set_theta_zero_location('N')
    ax.set_theta_direction(-1)
    ax.spines['polar'].set_visible(False) # Rimosso il cerchio esterno come nel vecchio

    # Calcolo dinamico frecce (Ripristinato)
    radial_ticks = ax.get_yticks()
    tick_scale = radial_ticks[-1]
    arrow_head_width = 0.1 * tick_scale / radius_normalized.max() if radius_normalized.max() > 0 else 0.1
    arrow_head_length = 0.2 * tick_scale

    # Titolo (Ripristinato formato originale)
    plot_title = 'Bed-instability obliquity = ' + str('{:.0f}').format(obliquity)  +  '°'
    ax.set_title(plot_title, size=16)

    # Linee dei trend (Ripristinato linewidth=2)
    ax.plot([np.radians(gbnt_dir), np.radians(gbnt_dir)], [0, tick_scale], linewidth=2, color=[1,0,0,1], label='Bed-instability trend: '+str(gbnt_dir)+'°')
    ax.plot([np.radians(gbnt_dir)+np.pi, np.radians(gbnt_dir)+np.pi], [0, tick_scale], linewidth=2, color=[1,0,0,1])
    
    # Frecce RDD e Finger (Ripristinato head_width/length originali)
    ax.arrow(np.radians(rdd), 0, 0, 0.8*tick_scale, linewidth=2, color=[0,0,0,1], 
             head_width=arrow_head_width, head_length=arrow_head_length, label='RDD: '+str('{:.0f}'.format(rdd)+'°'))
    
    if finger_dir is not None:
        ax.arrow(np.radians(finger_dir), 0, 0, 0.8*tick_scale, linewidth=2, color=[0,0,1,1], 
                 head_width=arrow_head_width, head_length=arrow_head_length, label='Elongation direction: '+str(finger_dir)+'°')

    # Legenda (Ripristinato calcolo trigonometrico originale)
    legend_angle = np.deg2rad(250)
    ax.legend(loc='lower right', bbox_to_anchor=(0.5+np.cos(legend_angle)/2, 0.5+np.sin(legend_angle)/2))
    
    # Salvataggio
    out_dir = f"{root_lavoro}/plots"
    if not os.path.exists(out_dir): os.makedirs(out_dir)
    fig_filename = f"{out_dir}/{alg}__th_{th}__gamma_{gamma}__reg_{TAG}_.svg"
    plt.savefig(fig_filename, bbox_inches='tight')
    logging.debug(f"Plot salvato: {fig_filename}")
    
    client.close()
