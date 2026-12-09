# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2025-2026 Fabio Massimo Grasso and co-authors
# Part of the Martian Surface/Atmosphere Web Interface (see LICENSE).
# -*- coding: utf-8 -*-
"""
Script per generare mappe di RDD, allineamento bedform e direzione dominante
con output in NetCDF CF-compliant (proiezione marziana IAU 2015) e Shapefile
"""

import os
import numpy as np
import xarray as xr
import logging 
import click
from pathlib import Path
from calcola_plot3 import BF_bedinstability, finger_mode_direction, rdd_obl
import geopandas as gpd
from shapely.geometry import LineString, Point
from pyproj import CRS, Transformer

class CreateMapDataset():
    """
    Classe per creare file NetCDF CF-compliant e shapefile con variabili:
    - rdd (Ripple Dissipation Index)
    - bedinstability_trend (direzione instabilità lettto)
    - finger_direction (direzione dune a dito)
    """

    def __init__(self, alg, th=0.1, gamma=1.6, folder="./", dest_folder="./"):
        self.alg = alg
        self.th = th
        self.gamma = gamma
        self.folder = Path(folder)
        self.dest_folder = Path(dest_folder)
        
        self.flux_filename = self.folder / f"{self.alg}__th_{th}.nc"
        self.map_filename = self.dest_folder / f"map_cf__{self.alg}__th_{th}.nc"
        self.shapefile_prefix = self.dest_folder / f"shape__{self.alg}__th_{th}"

        self.mars_crs = {
            "grid_mapping_name": "latitude_longitude",
            "longitude_of_prime_meridian": 0.0,
            "semi_major_axis": 3396190.0,
            "semi_minor_axis": 3376200.0,
            "inverse_flattening": 169.894447223612,
            "reference_ellipsoid_name": "Mars IAU 2015",
            "prime_meridian_name": "Reference Meridian",
            "geographic_crs_name": "Mars 2015",
            "horizontal_datum_name": "Mars 2015",
            "spatial_ref": 'GEOGCS["Mars 2015",DATUM["Mars_2015",SPHEROID["Mars_2015_IAU",3396190,169.89444722361179]],PRIMEM["Reference_Meridian",0],UNIT["degree",0.0174532925199433,AUTHORITY["EPSG","9122"]],AXIS["Longitude",EAST],AXIS["Latitude",NORTH]]',
            "epsg_code": "IAU_2015:49910",
            "proj4_string": "+proj=longlat +a=3396190 +b=3376200 +no_defs",
            "crs_wkt": 'GEOGCS["Mars 2015",DATUM["Mars_2015",SPHEROID["Mars_2015_IAU",3396190,169.89444722361179]],PRIMEM["Reference_Meridian",0],UNIT["degree",0.0174532925199433,AUTHORITY["EPSG","9122"]],AXIS["Longitude",EAST],AXIS["Latitude",NORTH]]'
        }


    def _create_cf_compliant_dataset(self, ds, rdd, bedinstability_trend, finger_dir):
        """Crea un dataset xarray CF-compliant per Marte"""
        
        # Crea variabile per la proiezione
        crs = xr.DataArray(
            name='crs',
            attrs=self.mars_crs
        )
        
        # Crea dataset con metadati CF per Marte
        ds_out = xr.Dataset(
            {
                "rdd": (("lat", "lon"), rdd,
                     {"long_name": "Ripple Dissipation Index",
                      "units": "degrees",
                      "valid_min": 0,
                      "valid_max": 360,
                      "_FillValue": -9999,
                      "coordinates": "lat lon",
                      "grid_mapping": "crs",
                      "reference_system": "IAU_2015:49910"}),
                     
                "bedinstability_trend": (("lat", "lon"), bedinstability_trend,
                                       {"long_name": "Bedinstability Trend",
                                        "units": "degrees",
                                        "valid_min": 0,
                                        "valid_max": 180,
                                        "_FillValue": -9999,
                                        "coordinates": "lat lon",
                                        "grid_mapping": "crs",
                                        "reference_system": "IAU_2015:49910"}),
                                        
                "finger_direction": (("lat", "lon"), finger_dir,
                                   {"long_name": "Elongation Direction",
                                    "units": "degrees",
                                    "valid_min": 0,
                                    "valid_max": 360,
                                    "_FillValue": -9999,
                                    "coordinates": "lat lon",
                                    "grid_mapping": "crs",
                                    "reference_system": "IAU_2015:49910"}),
                                    
                "crs": crs
            },
            coords={
                "lat": (("lat",), ds.lat.values,
                      {"standard_name": "latitude",
                       "long_name": "planetographic latitude",
                       "units": "degrees_north",
                       "axis": "Y",
                       "reference": "IAU 2015"}),
                       
                "lon": (("lon",), ds.lon.values,
                      {"standard_name": "longitude",
                       "long_name": "planetographic longitude",
                       "units": "degrees_east",
                       "axis": "X",
                       "positive": "east",
                       "reference": "IAU 2015"})
            },
            attrs={
                "Conventions": "CF-1.8",
                "title": "Martian Sand Transport Direction Data",
                "institution": "CNR ISAC Lecce",
                "source": f"Input sand flux data: {self.flux_filename.name}",
                "history": f"Created {np.datetime64('now')}",
                "references": "Archinal, B.A., et al. (2018). Report of the IAU Working Group on Cartographic Coordinates and Rotational Elements: 2015. Celestial Mechanics and Dynamical Astronomy, 130(22).",
                "comment": f"Threshold={self.th}, gamma={self.gamma}",
                "planet": "Mars",
                "target_type": "Planet",
                "iauwg_reference": "Archinal et al. 2018",
                "coordinate_system": "Planetographic, positive east, IAU 2015",
                "ellipsoid": "Mars IAU 2015 ellipsoid (a=3396190 m, b=3376200 m)"
            }
        )
        
        return ds_out

    def _create_shapefiles(self, ds, rdd, bedinstability_trend, finger_dir):
        logging.debug("Creazione shapefile unico con tutti i dati")

        # Definisci il CRS marziano (IAU 2015)
        mars_crs = CRS.from_wkt("""
            PROJCRS["Mars_2015_IAU",
                BASEGEOGCRS["GCS_Mars_2015",
                    DATUM["Mars (2015)",
                        ELLIPSOID["Mars_2015_IAU",3396190,169.894447223612,
                            LENGTHUNIT["metre",1]],
                    ID["IAU",49901,2015]],
                    PRIMEM["Reference_Meridian",0,
                        ANGLEUNIT["Degree",0.0174532925199433]]],
                CONVERSION["unnamed",
                    METHOD["Equidistant Cylindrical",
                        ID["EPSG",1028]],
                    PARAMETER["Latitude of 1st standard parallel",0,
                        ANGLEUNIT["Degree",0.0174532925199433],
                        ID["EPSG",8823]],
                    PARAMETER["Longitude of natural origin",0,
                        ANGLEUNIT["Degree",0.0174532925199433],
                        ID["EPSG",8802]],
                    PARAMETER["False easting",0,
                        LENGTHUNIT["metre",1],
                        ID["EPSG",8806]],
                    PARAMETER["False northing",0,
                        LENGTHUNIT["metre",1],
                        ID["EPSG",8807]]],
                CS[Cartesian,2],
                    AXIS["(E)",east,
                        ORDER[1],
                        LENGTHUNIT["metre",1,
                            ID["EPSG",9001]]],
                    AXIS["(N)",north,
                        ORDER[2],
                        LENGTHUNIT["metre",1,
                            ID["EPSG",9001]]]]
        """)

        # Crea una lista per memorizzare tutte le feature
        features = []

        for i, lat in enumerate(ds.lat.values):
            for j, lon in enumerate(ds.lon.values):
                if np.isnan(rdd[i,j]) or np.isnan(finger_dir[i,j]) or np.isnan(bedinstability_trend[i,j]):
                    continue

                if not (-180 <= lon <= 180) or not (-90 <= lat <= 90):
                    logging.warning(f"Coordinate fuori range: lon={lon}, lat={lat}")
                    continue

                # Crea la geometria del punto
                point = Point(lon, lat)
                
                # Aggiungi tutti gli attributi
                feature = {
                    'geometry': point,
                    'lat': lat,
                    'lon': lon,
                    'rdd': float(rdd[i,j]),
                    'finger_dir': float(finger_dir[i,j]),
                    'bedinstabi': float(bedinstability_trend[i,j])
                }
                 
                features.append(feature)

        # Crea il GeoDataFrame
        gdf = gpd.GeoDataFrame(features, crs=mars_crs)

        # Salva l'unico shapefile
        output_path = f"{self.shapefile_prefix}_points.shp"
        gdf.to_file(output_path)
        
        # Scrivi il file .prj
        with open(f"{self.shapefile_prefix}_points.prj", "w") as f:
            f.write(mars_crs.to_wkt())

        logging.info(f"Shapefile unico creato in {output_path}")


    def _create_shapefiles_vecchio(self, ds, rdd, bedinstability_trend, finger_dir):
        logging.debug(f"_create_shapefiles")

        # Definisci il CRS geografico per Marte (IAU 2015)
        mars_geodetic_crs = CRS.from_wkt("""
            GEOGCRS["Mars 2015",
                DATUM["Mars (2015)",
                    ELLIPSOID["Mars_2015_IAU",3396190,169.894447223612,
                        LENGTHUNIT["metre",1]]],
                PRIMEM["Reference_Meridian",0,
                    ANGLEUNIT["degree",0.0174532925199433]],
                CS[ellipsoidal,2],
                    AXIS["longitude",east,
                        ORDER[1],
                        ANGLEUNIT["degree",0.0174532925199433]],
                    AXIS["latitude",north,
                        ORDER[2],
                        ANGLEUNIT["degree",0.0174532925199433]]]
            """)

        rdd_arrows = []
        
        for i, lat in enumerate(ds.lat.values):
            for j, lon in enumerate(ds.lon.values):
                if np.isnan(rdd[i,j]):
                    continue

                # Verifica che le coordinate siano nei range corretti
                if not (-180 <= lon <= 180) or not (-90 <= lat <= 90):
                    logging.warning(f"Coordinate fuori range: lon={lon}, lat={lat}")
                    continue

                angle_rad = np.radians(finger_dir[i,j])
                length = 0.5  # Lunghezza freccia in gradi
                rdd_end = Point(
                    lon + length * np.cos(angle_rad),
                    lat + length * np.sin(angle_rad)
                )
                rdd_arrows.append(LineString([Point(lon, lat), rdd_end]))

        gdf = gpd.GeoDataFrame(
            {
                'geometry': rdd_arrows,
                'lat': [p.coords[0][1] for p in rdd_arrows],
                'lon': [p.coords[0][0] for p in rdd_arrows],
                'rdd': [rdd[i,j] for i,j in np.ndindex(rdd.shape) 
                       if not np.isnan(rdd[i,j])]
            },
            crs=mars_geodetic_crs  # Usa la variabile corretta qui
        )
        
        # Salva lo shapefile
        output_path = f"{self.shapefile_prefix}_rdd_arrows.shp"
        gdf.to_file(output_path)
        mars_geodetic_crs = CRS.from_wkt("""
        GEOGCRS["Mars 2015",
            DATUM["Mars (2015)",
                ELLIPSOID["Mars_2015_IAU",3396190,169.894447223612,
                    LENGTHUNIT["metre",1]]],
            PRIMEM["Reference_Meridian",0,
                ANGLEUNIT["degree",0.0174532925199433]],
            CS[ellipsoidal,2],
                AXIS["longitude",east,
                    ORDER[1],
                    ANGLEUNIT["degree",0.0174532925199433]],
                AXIS["latitude",north,
                    ORDER[2],
                    ANGLEUNIT["degree",0.0174532925199433]]]
                """)
        with open(f"{self.shapefile_prefix}_rdd_arrows.prj", "w") as f:
            f.write(mars_geodetic_crs.to_wkt())  # <-- METODO VERO: .to_wkt() 
        
        logging.info(f"Shapefile creato in {output_path}")
        logging.debug(f"Bounding box: {gdf.total_bounds}")

    def _create_shapefiles_sbagliato(self, ds, rdd, bedinstability_trend, finger_dir):
        """Crea shapefile con proiezione marziana"""
        
        points = []
        rdd_arrows = []
        finger_arrows = []
        bedinstability_lines = []
        
        for i, lat in enumerate(ds.lat.values):
            for j, lon in enumerate(ds.lon.values):
                if np.isnan(rdd[i,j]) or np.isnan(finger_dir[i,j]) or np.isnan(bedinstability_trend[i,j]):
                    continue
                    
                point = Point(lon, lat)
                points.append(point)
                
                # Freccia RDD
                rdd_angle = finger_dir[i,j]
                rdd_end = Point(lon + np.cos(rdd_angle), 
                               lat + np.sin(rdd_angle))
                rdd_arrows.append(LineString([point, rdd_end]))
                
                # Freccia direzione dominante
                finger_angle = finger_dir[i,j]
                finger_end = Point(lon + np.cos(finger_angle), 
                                  lat + np.sin(finger_angle))
                finger_arrows.append(LineString([point, finger_end]))
                
                # Linea tendenza instabilità
                bi_angle = bedinstability_trend[i,j]
                bi_end = Point(lon + np.cos(bi_angle), 
                             lat + np.sin(bi_angle))
                bedinstability_lines.append(LineString([point, bi_end]))
        
        # Definizione CRS marziano per GeoPandas
        mars_crs = 'PROJCS["Mars_2015_IAU",GEOGCS["GCS_Mars_2015",DATUM["D_Mars_2015",SPHEROID["Mars_2015_IAU",3396190,169.894447223612]],PRIMEM["Reference_Meridian",0],UNIT["degree",0.0174532925199433]],PROJECTION["Equirectangular"],PARAMETER["latitude_of_origin",0],PARAMETER["central_meridian",0],PARAMETER["false_easting",0],PARAMETER["false_northing",0],UNIT["metre",1,AUTHORITY["EPSG","9001"]]]'
        
        # Crea GeoDataFrame per ciascun tipo di geometria
        gdf_points = gpd.GeoDataFrame({
            'geometry': points,
            'lat': [p.y for p in points],
            'lon': [p.x for p in points],
            'rdd': [rdd[i,j] for i,j in np.ndindex(rdd.shape) if not np.isnan(rdd[i,j])],
            'finger_dir': [np.rad2deg(finger_dir[i,j]) for i,j in np.ndindex(finger_dir.shape) if not np.isnan(finger_dir[i,j])],
            'bedinstability': [np.rad2deg(bedinstability_trend[i,j]) for i,j in np.ndindex(bedinstability_trend.shape) if not np.isnan(bedinstability_trend[i,j])]
        }, crs=mars_crs)
        
        gdf_rdd_arrows = gpd.GeoDataFrame({
            'geometry': rdd_arrows,
            'lat': [p.y for p in points],
            'lon': [p.x for p in points],
            'rdd': [rdd[i,j] for i,j in np.ndindex(rdd.shape) if not np.isnan(rdd[i,j])],
            'direction': [np.rad2deg(finger_dir[i,j]) for i,j in np.ndindex(finger_dir.shape) if not np.isnan(finger_dir[i,j])]
        }, crs=mars_crs)
        
        # Salva shapefiles
        gdf_points.to_file(f"{self.shapefile_prefix}_points.shp")
        gdf_rdd_arrows.to_file(f"{self.shapefile_prefix}_rdd_arrows.shp")
        
        logging.info(f"Shapefiles creati in {self.shapefile_prefix}")

    def make(self):
        """Esegue il calcolo e genera gli output"""
        
        if not self.flux_filename.exists():
            raise FileNotFoundError(f"File di input {self.flux_filename} non trovato!")
        
        ds = xr.open_dataset(self.flux_filename, decode_times=False)
        shape = (ds.lat.size, ds.lon.size)
        
        rdd = np.full(shape, np.nan)
        bedinstability_trend = np.full(shape, np.nan)
        finger_dir = np.full(shape, np.nan)

        logging.info("Calcolo delle variabili...")

        for i, lat in enumerate(ds.lat.values):
            for j, lon in enumerate(ds.lon.values):
                
                input_dirs = ds['downwind'].sel(lat=lat, lon=lon).values
                input_fluxes = ds['q'].sel(lat=lat, lon=lon).values
                
                mask = ~np.isnan(input_dirs) & ~np.isnan(input_fluxes)
                input_dirs = input_dirs[mask]
                input_fluxes = input_fluxes[mask]
                
                if len(input_dirs) == 0:
                    continue
                
                bedinstability_trend[i,j] = BF_bedinstability(input_dirs, input_fluxes, self.gamma)
                rdd[i,j] = rdd_obl(input_dirs, input_fluxes, bedinstability_trend[i,j])[0]
                finger_dir[i,j] = finger_mode_direction(input_dirs, input_fluxes, self.gamma)
        
                logging.info(f"{i=} {lat=} {j=} {lon=} {rdd[i,j]=} {bedinstability_trend[i,j]=} {finger_dir[i,j]=}")

        # Crea dataset CF-compliant
        ds_out = self._create_cf_compliant_dataset(ds, rdd, bedinstability_trend, finger_dir)
        ds_out.to_netcdf(self.map_filename)
        logging.info(f"File NetCDF CF-compliant salvato in {self.map_filename}")
        
        # Crea shapefile
        self._create_shapefiles(ds, rdd, bedinstability_trend, finger_dir)
        
        ds.close()



@click.command()
@click.option('--alg', type=click.Choice(['rubanenko_2023', 'kok_2010']), 
              required=True, default='kok_2010', show_default=True,
              help="Algoritmo da usare per il calcolo del sand flux")
@click.option('--th', type=float, default=0.01, show_default=True,
              help="Soglia per il metodo Rubanenko (per Kok è fisso a 0.01)")
@click.option('--gamma', type=float, default=1.6, show_default=True,
              help="Parametro gamma per il calcolo dell'instabilità del letto")
@click.option('--folder', type=click.Path(exists=True), default='./',
              help="Directory per input (default: corrente)")
@click.option('--dest_folder', type=click.Path(exists=True), default='./',
              help="Directory per output (default: corrente)")
@click.option('--log', default=lambda: os.path.join(os.environ.get('LOG_DIR', '.'), 'fai_mappa.log'),
              help="Percorso file di log (default: $LOG_DIR/fai_mappa.log)")
def main(alg, th, gamma, folder, dest_folder, log):
    """Script principale per generare mappe di analisi bedform"""
    
    logging.basicConfig(
        filename=log,
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    logging.info(f"Inizio elaborazione con parametri: {alg}, th={th}, gamma={gamma}")
    
    try:
        creator = CreateMapDataset(alg=alg, th=th, gamma=gamma, folder=folder, dest_folder=dest_folder)
        creator.make()
        
        logging.info("Elaborazione completata con successo")
        print(f"Output creati:")
        print(f"- NetCDF CF-compliant: {creator.map_filename}")
        print(f"- Shapefiles: {creator.shapefile_prefix}_*.shp")
        
    except Exception as e:
        logging.error(f"Errore durante l'elaborazione: {str(e)}", exc_info=True)
        raise click.ClickException(f"ERRORE: {str(e)}")

if __name__ == '__main__':
    main()
