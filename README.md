# Martian Surface/Atmosphere Web Interface

Web interface and processing pipeline to explore aeolian transport on Mars from
Mars GCM output: sand-flux parameterizations (Kok 2010; Martin & Kok 2017 as
used by Rubanenko et al. 2023), resultant drift direction (RDD), bed-instability
and elongation bedform orientations, seasonal transport windows, and maps of
the results.

Live instance: <https://mars.le.isac.cnr.it>

> **Citation.** If you use this software please cite the associated paper and
> the Zenodo archive (see [`CITATION.cff`](CITATION.cff)).
> Paper: *TODO: reference once available.* Software DOI: *TODO: 10.5281/zenodo.XXXXXXX*

## Architecture

```
browser ──► web        Flask + gunicorn: pages and on-demand analysis (sand flux, polar plot)
        ├─► opendap ──► hyrax     Apache (AJP proxy) + Hyrax OPeNDAP, serves the GCM output
        └─► mapserver             MapServer WMS/WFS (PROJ/GDAL built from source, Mars CRS)
pipeline (offline, docker compose profile)   sand-flux datasets, CF maps + shapefiles, regional plots
```

| Directory   | Content |
|-------------|---------|
| `web/`      | Flask app (`app/`), Jinja templates, static files, `Dockerfile` |
| `opendap/`  | Apache reverse proxy for Hyrax |
| `hyrax/conf`| Hyrax/Tomcat configuration (`olfs.xml`, `viewers.xml`, ...) |
| `mapserver/`| MapServer `Dockerfile`, Apache vhost, `mapserver.conf`, Mars CRS definitions |
| `pipeline/` | Offline processing scripts and batch wrappers (`scripts/`) |
| `docs/`     | [Data layout](docs/DATA.md), [Release and Zenodo](docs/RELEASE.md) |

## Requirements

Docker Engine with Compose v2 (≥ 2.24 for the Traefik overlay), an amd64 host
(the MapServer image uses the Debian multiarch library path), and the data
described in [`docs/DATA.md`](docs/DATA.md).

## Quick start (local)

```bash
cp .env.example .env
# edit .env: host paths of the data and, for a local test,
#   OPENDAP_URL=http://localhost:8082
#   MAPSERVER_URL=http://localhost:8081
docker compose up -d --build
```

* web interface: <http://localhost:8000>
* OPeNDAP (Hyrax): <http://localhost:8082>
* MapServer: <http://localhost:8081/cgi-bin/mapserv?map=/opt/mapserver/maps/mars.map&service=WMS&request=GetCapabilities>

Ports are bound to `127.0.0.1` by default (`BIND_ADDR` in `.env`).
The first build compiles PROJ, GDAL and MapServer (30–60 min, `--build-arg JOBS=N`
to parallelize).

## Production (behind Traefik)

```bash
docker compose -f docker-compose.yml -f docker-compose.traefik.yml up -d --build
```

The overlay removes the published ports and attaches the services to the
external Docker network `http` with Traefik labels (`websecure`, `lets-encrypt`).
Set `WEB_HOST`, `OPENDAP_HOST`, `MAPSERVER_HOST` and the public `*_URL` in `.env`.

## Offline pipeline

```bash
# 1. sand-flux datasets for simulation 00 (all algorithms/thresholds)
docker compose run --rm pipeline scripts/batch_sand_flux.sh 00
# 2. CF-compliant maps + shapefiles
docker compose run --rm pipeline scripts/batch_maps.sh 00
# 3. zip the shapefiles for download
docker compose run --rm pipeline scripts/make_shape_zips.sh 00
# 4. MapServer mapfiles (mars.map + one per algorithm/threshold), written to $MAPS_PATH.
#    New simulations also need their MARS_MAPFILE_* aliases in mapserver/mapserver.conf
docker compose run --rm pipeline python generate_mapfiles.py --sims 00 --public-url https://mapserver.example.org
# single runs
docker compose run --rm pipeline python calcola_sand_flux2.py 00 rubanenko_2023 0.01
docker compose run --rm pipeline python calcola_sand_flux3.py 00 kok_2010      # seasonal (Ls) binning
docker compose run --rm pipeline python region_plots2.py /plots/00 kok_2010 0.01 1.6 -2.5 2.5 -9.0 -3.0 MyRegion
```

Paths inside the containers are set through `MARS_SIMS_DIR`, `MARS_PLOTS_DIR`,
`MARS_SHAPES_DIR`, `SHAPE_ZIPS_DIR`, `LOG_DIR`.

## Base map (DEM)

The `Marte_DEM` layer of every mapfile reads
`$SHAPES_PATH/Mars_HRSC_MOLA_BlendDEM_Global_200mp_v2_IAU_2015_49910.tif` (about 11 GB):
the Mars HRSC+MOLA blended global DEM at 200 m/pixel, 106694 x 53347 pixels, in the
equirectangular CRS of a sphere of radius 3396190 m (`IAU_2015:49910`, defined in
`mapserver/proj/IAU_2015`). The file is not distributed here (public product, 11 GB).

Source: USGS Astrogeology Science Center, *Mars MGS MOLA - MEX HRSC Blended DEM Global 200m v2*
(<https://astrogeology.usgs.gov/search/map/mars_mgs_mola_mex_hrsc_blended_dem_global_200m>),
file `Mars_HRSC_MOLA_BlendDEM_Global_200mp_v2.tif`. Cite as Fergason, R. L., Hare, T. M.,
& Laura, J. (2018), *HRSC and MOLA Blended Digital Elevation Model at 200m v2*,
Astrogeology PDS Annex, U.S. Geological Survey.

The original is already a 200 m/pixel equirectangular grid on the same sphere, so the
only step needed is (to be confirmed against `gdalinfo` of the original):

```bash
cp Mars_HRSC_MOLA_BlendDEM_Global_200mp_v2.tif "$SHAPES_PATH/Mars_HRSC_MOLA_BlendDEM_Global_200mp_v2_IAU_2015_49910.tif"
gdal_edit.py -a_srs IAU_2015:49910 "$SHAPES_PATH/Mars_HRSC_MOLA_BlendDEM_Global_200mp_v2_IAU_2015_49910.tif"
```

<!-- TODO(fm): confirm the command actually used (relabel vs gdalwarp) -->

## Third-party components

Not stored in this repository, fetched at build time or loaded by the browser:

| Component | Licence | How |
|-----------|---------|-----|
| [Hyrax](https://github.com/OPeNDAP/hyrax) 1.16.8 | LGPL-2.1 | Docker image `opendap/hyrax` |
| [MapServer](https://mapserver.org), [GDAL](https://gdal.org), [PROJ](https://proj.org) | MIT | built in `mapserver/Dockerfile` |
| OpenLayers, proj4js, Bootstrap, Google Fonts | BSD-2 / MIT / MIT / OFL | CDN links in the templates |

The text content of the web pages is released under CC BY 4.0 (see the page footer). The funder and project logos in `web/static/images/` are **not** covered by the
GPL; they remain property of their respective owners.

## Licence

Copyright (C) 2025–2026 the authors. Released under the GNU General Public
License v3.0 or later — see [`LICENSE`](LICENSE).
