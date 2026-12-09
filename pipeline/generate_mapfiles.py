#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2025-2026 Fabio Massimo Grasso and co-authors
# Part of the Martian Surface/Atmosphere Web Interface (see LICENSE).
"""Generate the MapServer mapfiles served by the web interface.

One mapfile per (simulation, algorithm, threshold): a point layer ``rdd_data``
read from ``<data-dir>/<sim>/shape__<alg>__th_<th>_points.shp`` (written by
``calcola_mappa2.py``) and the raster layer ``Marte_DEM`` (Mars HRSC+MOLA
blended DEM, 200 m/pixel, in the IAU_2015:49910 equirectangular CRS).

Also writes ``mars.map``, the base map with the DEM only (alias ``MARS_MAPFILE``).

File names follow the convention used by the web pages and by mapserver.conf:
``mars_<sim>_<alg>_th_<th without dot>.map`` (0.001 -> 0001, 0.01 -> 001, 0.10 -> 010). The URLs advertised in
GetCapabilities use the ``MARS_MAPFILE_*`` aliases defined in mapserver.conf.

Example:
    python generate_mapfiles.py --sims 00 --public-url https://mapserver.example.org
"""
import argparse
import os

ALGORITHMS = {
    "kok_2010": ["0.01"],
    "rubanenko_2023": ["0.001", "0.01", "0.02", "0.03", "0.04", "0.05",
                       "0.06", "0.07", "0.08", "0.09", "0.10"],
}

PROJ = '"+proj=eqc +lat_0=0 +lon_0=0 +x_0=0 +y_0=0 +R=3396190 +units=m +no_defs"\n    "init=IAU_2015:49910"'

TEMPLATE = """MAP
  NAME "Marte_DEM_RDD_{sim}_{alg}_th_{th}"
  STATUS ON
  SIZE 800 600
  EXTENT -10669445.554 -5334677.223 10669354.446 5334722.777
  UNITS meters
  IMAGECOLOR 255 255 255
  CONFIG "MS_ERRORFILE" "/var/log/apache2/mapserver.log"
  DEBUG {debug}
  PROJECTION
    {proj}
  END

  WEB
    METADATA
      "wms_title" "Mars DEM with RDD (sim={sim}, alg={alg}, th={th})"
      "wms_onlineresource" "{url}/cgi-bin/mapserv?map={alias}&"
      "wms_srs" "IAU_2015:49910"
      "wms_enable_request" "*"
      "wfs_title" "WFS Mars"
      "wfs_onlineresource" "{url}/cgi-bin/mapserv?map={alias}&"
      "wfs_srs" "IAU_2015:49910"
      "wfs_enable_request" "*"
      "wfs_getfeature_formatlist" "GML3"
      "wfs_imagemode" "FEATURE"
    END
  END

  LAYER
    NAME "rdd_data"
    TYPE POINT
    STATUS ON
    DATA "{data}/{sim}/shape__{alg}__th_{th_file}_points.shp"
    METADATA
      "wfs_title" "RDD data (sim={sim}, alg={alg}, th={th})"
      "wfs_enable_request" "*"
      "gml_include_items" "all"
      "wfs_getfeature_formatlist" "GML3"
      "wfs_srs" "IAU_2015:49910"
    END
    PROJECTION
      {proj}
    END
    CLASS
      STYLE
        COLOR 255 0 0
        SYMBOL "circle"
        SIZE 8
        OUTLINECOLOR 0 0 0
      END
    END
  END

  LAYER
    NAME "Marte_DEM"
    TYPE RASTER
    STATUS ON
    DATA "{data}/{dem}"
    PROJECTION
      {proj}
    END
    METADATA
      "wms_title" "Mars digital terrain model (HRSC+MOLA blend)"
    END
    PROCESSING "NODATA=-32768"
    CLASS
      EXPRESSION ([pixel] > -32768)
      STYLE
        COLORRANGE 0 0 0  255 255 255
        DATARANGE -8000 10000
      END
    END
  END
END
"""

BASE_TEMPLATE = """MAP
  NAME "Marte_DEM"
  STATUS ON
  SIZE 800 600
  EXTENT -10669445.554 -5334677.223 10669354.446 5334722.777
  UNITS meters
  IMAGECOLOR 255 255 255
  CONFIG "MS_ERRORFILE" "/var/log/apache2/mapserver.log"
  DEBUG {debug}
  PROJECTION
    {proj}
  END

  WEB
    METADATA
      "wms_title" "Mars DEM"
      "wms_onlineresource" "{url}/cgi-bin/mapserv?map=MARS_MAPFILE&"
      "wms_srs" "IAU_2015:49910"
      "wms_enable_request" "*"
      "wfs_title" "WFS Mars"
      "wfs_onlineresource" "{url}/cgi-bin/mapserv?map=MARS_MAPFILE&"
      "wfs_srs" "IAU_2015:49910"
      "wfs_enable_request" "*"
      "wfs_getfeature_formatlist" "GML3"
      "wfs_imagemode" "FEATURE"
      "ows_enable_request" "*"
      "ows_http_max_age" "86400"
      "ows_access_control_allow_origin" "*"
    END
  END

  LAYER
    NAME "Marte_DEM"
    TYPE RASTER
    STATUS ON
    DATA "{data}/{dem}"
    PROJECTION
      {proj}
    END
    METADATA
      "wms_title" "Mars digital terrain model (HRSC+MOLA blend)"
    END
    PROCESSING "NODATA=-32768"
    CLASS
      EXPRESSION ([pixel] > -32768)
      STYLE
        COLORRANGE 0 0 0  255 255 255
        DATARANGE -8000 10000
      END
    END
  END
END
"""


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sims", nargs="+", default=["00"], help="simulation ids (default: 00)")
    p.add_argument("--output-dir", default=os.environ.get("MARS_MAPS_DIR", "./"),
                   help="where to write the .map files (default: $MARS_MAPS_DIR or .)")
    p.add_argument("--public-url", default=os.environ.get("MAPSERVER_URL", "http://localhost:8081"),
                   help="public base URL of MapServer, scheme included (default: $MAPSERVER_URL)")
    p.add_argument("--data-dir", default="/data", help="data directory as seen by MapServer (default: /data)")
    p.add_argument("--dem", default="Mars_HRSC_MOLA_BlendDEM_Global_200mp_v2_IAU_2015_49910.tif",
                   help="DEM file name inside --data-dir")
    p.add_argument("--no-base", action="store_true", help="do not write mars.map")
    p.add_argument("--debug", type=int, default=0, help="MapServer DEBUG level (default: 0)")
    args = p.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)
    url = args.public_url.rstrip("/")
    n = 0
    for sim in args.sims:
        for alg, ths in ALGORITHMS.items():
            for th in ths:
                tag = th.replace('.', '')
                filename = f"mars_{sim}_{alg}_th_{tag}.map"
                alias = f"MARS_MAPFILE_{sim}_{alg}".upper()
                if alg != "kok_2010":
                    alias += f"_TH_{tag}"
                content = TEMPLATE.format(
                    sim=sim, alg=alg, th=th,
                    # the pipeline writes shapefiles with th as typed on its command line (0.1, not 0.10)
                    th_file=f"{float(th):g}",
                    alias=alias, url=url, data=args.data_dir.rstrip("/"),
                    dem=args.dem, debug=args.debug, proj=PROJ)
                with open(os.path.join(args.output_dir, filename), "w") as f:
                    f.write(content)
                print(filename)
                n += 1
    if not args.no_base:
        with open(os.path.join(args.output_dir, "mars.map"), "w") as f:
            f.write(BASE_TEMPLATE.format(url=url, data=args.data_dir.rstrip("/"),
                                         dem=args.dem, debug=args.debug, proj=PROJ))
        print("mars.map")
        n += 1
    print(f"\n{n} mapfiles written to {args.output_dir}")


if __name__ == "__main__":
    main()
