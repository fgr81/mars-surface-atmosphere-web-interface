# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2025-2026 Fabio Massimo Grasso and co-authors
# Part of the Martian Surface/Atmosphere Web Interface (see LICENSE).
import numpy as np
import xarray as xr
from scipy.special import gamma
import sys
import os
import logging 

# Configurazione logging
LOG_DIR = os.environ.get('LOG_DIR', '.')
logging.basicConfig(filename=os.path.join(LOG_DIR, 'calcola_sand_flux_LS.log'), level=logging.DEBUG)

SIMS_DIR = os.environ.get("MARS_SIMS_DIR", "/sims")
PLOTS_DIR = os.environ.get("MARS_PLOTS_DIR", "/plots")
root_lavoro = f"{SIMS_DIR}/{sys.argv[1]}/"
dir_out = f"{PLOTS_DIR}/{sys.argv[1]}/sand_flux_data/"
os.makedirs(dir_out, exist_ok=True)

def logica_comune(func):
    def wrapper(*args, **kwargs):
        logging.info(f"Esecuzione algoritmo: {func.__name__}")
        ds, psf, tsf, wind_surf_x, wind_surf_y, stress, rho_a, ls_series = step_iniziale()
        q, downwind, ustar, ustar_it = func(ds, psf, tsf, wind_surf_x, wind_surf_y, stress, rho_a)
        new_ds = calcola_metriche_LS(q, downwind, ustar, ustar_it, ls_series, func.__name__)
        return 0
    return wrapper

def step_iniziale():
    logging.debug("Apertura dataset...")
    ds = xr.open_dataset(f"{root_lavoro}/04008.atmos_daily.nc", decode_times=False)
    
    psf = ds['ps']
    tsf = ds['tkd']
    wind_surf_x = ds['ukd']
    wind_surf_y = ds['vkd']
    stress = ds['stress']
    
    if 'scalar_axis' in ds['areo'].dims:
        ls_series = ds['areo'].isel(scalar_axis=0) % 360
    else:
        ls_series = ds['areo'] % 360

    if 'time' in ls_series.coords:
        ls_series = ls_series.drop_vars([c for c in ls_series.coords if c != 'time'])

    R = 189.020
    # rho_a DEVE essere un DataArray per supportare .where()
    rho_a = psf / (R * tsf)
    
    if 'co2ice_sfc' in ds:
        mask_no_co2 = ds['co2ice_sfc'] == 0.0
        return ds, psf.where(mask_no_co2), tsf.where(mask_no_co2), \
               wind_surf_x.where(mask_no_co2), wind_surf_y.where(mask_no_co2), \
               stress.where(mask_no_co2), rho_a.where(mask_no_co2), ls_series
    
    return ds, psf, tsf, wind_surf_x, wind_surf_y, stress, rho_a, ls_series

@logica_comune
def kok_2010(ds, psf, tsf, wind_surf_x, wind_surf_y, stress, rho_a):
    AN, G, RHO_P, GAM, D = 0.0123, 3.72, 3000.0, 0.0003, 0.0001
    C1, C2, DP, C3, C4 = 5.5e-3, 49., 100., 0.29, 3.84e-3
    K, CQ = 2.75, 2.61
    gammak = gamma(1. + (1. / K))
    
    ustar = np.sqrt(stress / rho_a)
    ustar_ft = np.sqrt(AN * ((RHO_P * G * D / rho_a) + (GAM / (rho_a * D))))
    ustar_it = C1 * (700. / psf)**(1./6) * (220. / tsf)**0.4 * np.exp((C2/DP)**3 + C3*np.sqrt(DP) - C4*DP)

    inexp_ft = -1 * (ustar_ft * gammak / ustar)**K
    inexp_it = -1 * (ustar_it * gammak / ustar)**K
    
    p_tr = np.exp(inexp_ft) + np.exp(inexp_ft) * ((np.exp(inexp_it) - np.exp(inexp_ft)) / (1 - np.exp(inexp_it) + np.exp(inexp_ft)))
    q = p_tr * CQ * (rho_a / G) * (ustar - ustar_it) * (ustar + ustar_it)**2
    q = q.where(ustar > ustar_it, 0.0)

    downwind = np.degrees(np.arctan2(wind_surf_x, wind_surf_y))
    downwind = xr.where(downwind < 0, downwind + 360, downwind)
    
    return q, downwind, ustar, ustar_it

@logica_comune
def rubanenko_2023(ds, psf, tsf, wind_surf_x, wind_surf_y, stress, rho_a):
    tau_it = float(sys.argv[3])
    ustar = np.sqrt(stress / rho_a)
    ustar_it = np.sqrt(tau_it / rho_a)
    q = xr.where(stress > tau_it, np.sqrt(tau_it / rho_a) * (stress - tau_it), 0.0)
    downwind = np.degrees(np.arctan2(wind_surf_x, wind_surf_y))
    downwind = xr.where(downwind < 0, downwind + 360, downwind)
    return q, downwind, ustar, ustar_it

def calcola_metriche_LS(q, downwind, ustar, ustar_it, ls_series, alg_name):
    logging.debug(f"Eseguo binning Ls per {alg_name}...")
    
    qx = np.sin(np.radians(downwind)) * q
    qy = np.cos(np.radians(downwind)) * q
    
    tmp = xr.Dataset({
        'q': q, 'qx': qx, 'qy': qy, 
        'ust': ustar, 'ust_it': ustar_it,
        'ls_val': ls_series
    })
    
    ls_bins = np.arange(0, 362, 2)
    # 1. Raggruppamento
    ds_binned = tmp.groupby_bins('ls_val', ls_bins).mean().compute()
    
    # 2. RISOLUZIONE DEL PROBLEMA INTERVAL:
    # Estraiamo i punti medi e sostituiamo la coordinata ls_val_bins (che è Interval) con float
    ls_mids = np.array([b.mid for b in ds_binned.ls_val_bins.values], dtype=float)
    
    # Sovrascriviamo la coordinata e poi rinominiamo la dimensione
    ds_binned = ds_binned.assign_coords(ls_val_bins=ls_mids)
    ds_binned = ds_binned.rename({'ls_val_bins': 'ls'})
    
    # 3. Calcolo RDD
    rdd_seasonal = np.degrees(np.arctan2(ds_binned['qx'], ds_binned['qy']))
    rdd_seasonal = xr.where(rdd_seasonal < 0, rdd_seasonal + 360, rdd_seasonal)
    
    # 4. Creazione Dataset Finale (tutte le variabili ora usano la dimensione 'ls' numerica)
    final_ds = xr.Dataset({
        'q_seasonal': ds_binned['q'],
        'qx_seasonal': ds_binned['qx'],
        'qy_seasonal': ds_binned['qy'],
        'ustar_seasonal': ds_binned['ust'],
        'ustar_it_seasonal': ds_binned['ust_it'],
        'rdd_seasonal': rdd_seasonal
    })

    suffix = sys.argv[3] if len(sys.argv) > 3 else "default"
    file_dest = os.path.join(dir_out, f"{alg_name}__th_{suffix}__seasonal.nc")
    
    # Salvataggio sicuro
    final_ds.to_netcdf(file_dest)
    
    logging.info(f"DONE. File salvato: {file_dest}")
    print(f"Successo! File salvato in: {file_dest}")
    return final_ds

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Uso: python script.py <SIM_NAME> <kok_2010|rubanenko_2023> <THRESHOLD>")
        sys.exit(1)
    alg = sys.argv[2]
    if alg == "kok_2010":
        kok_2010()
    elif alg == "rubanenko_2023":
        if len(sys.argv) < 4:
            print("Errore: Rubanenko richiede una soglia")
            sys.exit(1)
        rubanenko_2023()
