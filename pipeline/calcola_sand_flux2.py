# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2025-2026 Fabio Massimo Grasso and co-authors
# Part of the Martian Surface/Atmosphere Web Interface (see LICENSE).
from datetime import datetime, time
import numpy as np
import xarray as xr
from scipy.special import gamma
import sys
import logging
import dask
import os

# NUOVO: il run di kok_2010 si e' impantanato per 20+ minuti dopo aver fatto
# solo 55 secondi di CPU (visto con "ps -o pid,stat,etime,time" -- TIME
# fermo, STAT=S, nessuna crescita del file di output). Causa piu' probabile:
# deadlock fra lo scheduler dask a thread multipli e la (non thread-safe)
# libreria HDF5/netCDF4, quando si legge un dataset "chunked" e si scrive
# contemporaneamente un altro netCDF nello stesso processo. Fix: forziamo
# dask allo scheduler single-thread per tutto lo script, cosi' i chunk
# vengono eseguiti uno alla volta e non c'e' piu' contesa sul lock HDF5.
dask.config.set(scheduler='synchronous')

SIMS_DIR = os.environ.get('MARS_SIMS_DIR', '/sims')
PLOTS_DIR = os.environ.get('MARS_PLOTS_DIR', '/plots')
LOG_DIR = os.environ.get('LOG_DIR', '.')
logging.basicConfig(filename=os.path.join(LOG_DIR, 'calcola_sand_flux2.log'), level=logging.DEBUG)
root_lavoro = f"{SIMS_DIR}/{sys.argv[1]}/"

def logica_comune(func):
    def wrapper(*args, **kwargs):
        logging.info(func.__name__)
        logging.debug('step_iniziale')
        # Recuperiamo tutto, inclusa la maschera CO2 e areo
        ds, psf, tsf, wind_surf_x, wind_surf_y, stress, rho_a, mask_no_co2, areo = step_iniziale(*args, **kwargs)

        logging.debug('Esecuzione algoritmo...')
        # Passiamo anche areo alla funzione
        result_algo = func(ds, psf, tsf, wind_surf_x, wind_surf_y, stress, rho_a, mask_no_co2, areo)

        logging.debug('Calcola metriche...')
        new_ds = calcola_metriche(*result_algo)

        logging.debug('Salvataggio NetCDF...')
        os.makedirs(f"{PLOTS_DIR}/{sys.argv[1]}/sand_flux_data", exist_ok=True)
        file_dest = f"{PLOTS_DIR}/{sys.argv[1]}/sand_flux_data/{func.__name__}__th_{sys.argv[3]}.nc"
        new_ds.to_netcdf(file_dest)
        return 0
    return wrapper

def step_iniziale(*args, **kwargs):
    logging.debug("Open dataset globale con chunks...")
    try:
        ds = xr.open_dataset(f"{root_lavoro}/04008.atmos_daily.nc",
                decode_times=False,
                chunks={'time': 1, 'lat': 90, 'lon': 144})
    except Exception as e:
        logging.error(f"Errore apertura file: {e}")
        sys.exit(1)

    psf = ds['ps']
    tsf = ds['tkd']
    wind_surf_x = ds['ukd']
    wind_surf_y = ds['vkd']
    stress = ds['stress']
    co2 = ds['co2ice_sfc']
    areo = ds['areo'] # Estraggo la Solar Longitude

    R = 189.020
    rho_a = psf / (R * tsf)
    mask_no_co2 = (co2 == 0.0)

    return ds, psf, tsf, wind_surf_x, wind_surf_y, stress, rho_a, mask_no_co2, areo

@logica_comune
def kok_2010(ds, psf, tsf, wind_surf_x, wind_surf_y, stress, rho_a, mask_no_co2, areo):
    AN, G, RHO_P, GAM, D = 0.0123, 3.72, 3000.0, 0.0003, 0.0001

    ustar_ft = np.sqrt(AN * ((RHO_P * G * D / rho_a) + (GAM / (rho_a * D))))

    C1, C2, DP_val, C3, C4 = 5.5e-3, 49., 100., 0.29, 3.84e-3
    ustar_it = C1 * (700. / psf) ** (1. / 6) * (220. / tsf) ** 0.4 * np.exp((C2 / DP_val) ** 3 + C3 * np.sqrt(DP_val) - C4 * DP_val)

    downwind = np.arctan2(wind_surf_x, wind_surf_y) * (180. / np.pi)
    downwind = xr.where((downwind < 0.), downwind + 360., downwind)

    K_param, CQ = 2.75, 2.61
    gammak = gamma(1. + (1. / K_param))
    ustar = np.sqrt(stress / rho_a)

    inexp_ft = -1. * (ustar_ft * gammak / ustar)**K_param
    inexp_it = -1. * (ustar_it * gammak / ustar)**K_param

    p_tr = np.exp(inexp_ft) + np.exp(inexp_ft) * ((np.exp(inexp_it) - np.exp(inexp_ft)) / (1. - np.exp(inexp_it) + np.exp(inexp_ft)))
    q_raw = p_tr * CQ * (rho_a / G) * (ustar - ustar_it) * (ustar + ustar_it)**2

    # Applicazione filtri
    #q = xr.where(ustar > ustar_it, q_raw, 0.0)

    #q = xr.where(mask_no_co2, q, 0.0)
    q = xr.where(mask_no_co2, q_raw, 0.0)

    # 2. CUTOFF STRESS FISICO (Ammazziamo il vento fantasma)
    # Proviamo con 0.01 Pa. Se lo stress è sotto questa soglia, Q = 0.
    # Fenton spesso usa 0.02, quindi 0.01 è conservativo.
    #threshold_stress_cutoff = 0.01
    #q = xr.where(stress > threshold_stress_cutoff, q, 0.0)

    #q = xr.where(q < 0.0, 0.0, q)

    # NUOVO: restituiamo anche mask_no_co2 cosi' finisce salvata nel netCDF
    # di output (vedi calcola_metriche) -- serve per disegnare le bande
    # grigie "no transport" nelle Fig. 10/11 usando la VERA copertura di
    # ghiaccio CO2 istante per istante, invece di un proxy ricavato da q
    # (che essendo il trasporto pulsato produce bande sbagliate).
    return q, downwind, wind_surf_x, wind_surf_y, areo, mask_no_co2

'''
@logica_comune
def rubanenko_2023(ds, psf, tsf, wind_surf_x, wind_surf_y, stress, rho_a, mask_no_co2, areo):
    tau_it = float(sys.argv[3])

    downwind = np.arctan2(wind_surf_x, wind_surf_y) * (180. / np.pi)
    downwind = xr.where((downwind < 0.), downwind + 360., downwind)

    q_raw = np.sqrt(tau_it / rho_a) * (stress - tau_it)

    q = xr.where(stress > tau_it, q_raw, 0.0)
    q = xr.where(mask_no_co2, q, 0.0)
    q = xr.where(q < 0.0, 0.0, q)

    return q, downwind, wind_surf_x, wind_surf_y, areo
'''

@logica_comune
def rubanenko_2023(ds, psf, tsf, wind_surf_x, wind_surf_y, stress, rho_a, mask_no_co2, areo):
    tau_it = float(sys.argv[3])

    downwind = np.arctan2(wind_surf_x, wind_surf_y) * (180. / np.pi)
    downwind = xr.where((downwind < 0.), downwind + 360., downwind)

    # Linear excess-stress saltation flux law (Martin & Kok 2017, Sci. Adv. 3, e1602569,
    # Eq. 10/16: Q = C_Q * (u*_it/g) * (tau - tau_it)), as used by Rubanenko et al. (2023,
    # GRL, Eq. 2-3) for wind-direction weighting. C_Q = 5 is the theoretical value from
    # Kok et al. (2012, Rep. Prog. Phys. 75, 106901), consistent with the field-measured
    # value of 6.1 +/- 0.4 in Martin & Kok (2017).
    C_Q = 5.0
    G = 3.72  # Mars gravity, m/s^2 (matches the constant already used in kok_2010())

    u_star_it = np.sqrt(tau_it / rho_a)
    q_raw = C_Q * (u_star_it / G) * (stress - tau_it)

    q = xr.where(stress > tau_it, q_raw, 0.0)
    q = xr.where(mask_no_co2, q, 0.0)
    q = xr.where(q < 0.0, 0.0, q)

    # NUOVO: vedi commento in kok_2010() -- stessa ragione.
    return q, downwind, wind_surf_x, wind_surf_y, areo, mask_no_co2

def calcola_metriche(q, downwind, wind_surf_x, wind_surf_y, areo, mask_no_co2):
    # Sum lungo l'asse del tempo per il Drift Potential globale
    dp = q.sum(dim='time')

    new_ds = xr.Dataset({
        'wind_surf_x': wind_surf_x,
        'wind_surf_y': wind_surf_y,
        'downwind': downwind,
        'q': q,
        'dp': dp,
        'areo': areo,
        # NUOVO: True/1 = niente ghiaccio CO2 in quell'istante (trasporto
        # fisicamente possibile), False/0 = superficie coperta di ghiaccio
        # (trasporto impossibile a prescindere dal vento). Salvata come
        # int8 perche' netCDF4/xarray non gestisce bene i bool nativi.
        'mask_no_co2': mask_no_co2.astype('int8'),
    })

    # Centratura longitudine
    if 'lon' in new_ds.dims:
        new_ds = new_ds.roll(lon=new_ds.sizes['lon'] // 2, roll_coords=True)
        new_ds['lon'] = (new_ds['lon'] + 180) % 360 - 180

    return new_ds

if __name__ == "__main__":
    if sys.argv[2] == "kok_2010":
        kok_2010()
    elif sys.argv[2] == "rubanenko_2023":
        rubanenko_2023()
