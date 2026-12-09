# SPDX-License-Identifier: GPL-3.0-or-later
#
# MapServer (CGI/FastCGI under Apache) built from source against a recent PROJ
# (needed for the Mars/IAU celestial-body CRSs) and GDAL with NetCDF/HDF support.
#
# amd64 only: the libproj symlink below uses the Debian multiarch path.
# Versions are pinned for reproducibility; override with --build-arg.
FROM ubuntu:22.04

LABEL description="MapServer for the Martian Surface/Atmosphere Web Interface"

ARG DEBIAN_FRONTEND=noninteractive
ARG PROJ_VERSION=9.6.0
ARG GDAL_VERSION=3.10.3
ARG MAPSERVER_VERSION=rel-8-4-0
ARG MAPSERVER_HOST=localhost
ARG JOBS=4

RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential cmake git ca-certificates curl pkg-config \
      libtiff-dev libcurl4-openssl-dev zlib1g-dev libsqlite3-dev sqlite3 \
      libjpeg-dev libfreetype-dev libharfbuzz-dev libfcgi-dev libcairo2-dev \
      libpq-dev libgif-dev libfribidi-dev libprotobuf-c-dev protobuf-c-compiler \
      libxml2-dev libgeos-dev libspatialite-dev libspatialite7 \
      libhdf5-dev libnetcdf-dev libhdf4-alt-dev \
      apache2 libapache2-mod-fcgid gettext-base \
 && rm -rf /var/lib/apt/lists/*

# ---- PROJ
WORKDIR /tmp
RUN git clone --depth 1 --branch ${PROJ_VERSION} https://github.com/OSGeo/PROJ.git \
 && cmake -S PROJ -B PROJ/build -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local -DBUILD_TESTING=OFF \
 && cmake --build PROJ/build -j${JOBS} && cmake --install PROJ/build \
 && rm -rf PROJ \
 && echo "/usr/local/lib" > /etc/ld.so.conf.d/local.conf && ldconfig
# Ubuntu's libspatialite is linked to libproj.so.22: point it at the new PROJ
# so that a single PROJ is loaded in the process.
RUN rm -f /usr/lib/x86_64-linux-gnu/libproj.so.22* \
 && ln -s "$(readlink -f /usr/local/lib/libproj.so)" /usr/lib/x86_64-linux-gnu/libproj.so.22

# ---- GDAL
RUN git clone --depth 1 --branch v${GDAL_VERSION} https://github.com/OSGeo/gdal.git \
 && cmake -S gdal -B gdal/build \
      -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local \
      -DPROJ_INCLUDE_DIR=/usr/local/include -DPROJ_LIBRARY=/usr/local/lib/libproj.so \
      -DGDAL_USE_NETCDF=ON -DGDAL_USE_HDF5=ON -DGDAL_USE_HDF4=ON \
      -DBUILD_TESTING=OFF -DBUILD_PYTHON_BINDINGS=OFF \
 && cmake --build gdal/build -j${JOBS} && cmake --install gdal/build \
 && rm -rf gdal && ldconfig

# ---- MapServer
# Local patch: with an OGR connection MapServer opens the datasource with
# GDAL_OF_VECTOR only, so raster layers are not found. Allow rasters too.
RUN git clone --depth 1 --branch ${MAPSERVER_VERSION} https://github.com/MapServer/MapServer.git \
 && sed -i 's/GDAL_OF_VECTOR/GDAL_OF_VECTOR | GDAL_OF_RASTER/' MapServer/src/mapogr.cpp \
 && grep -q 'GDAL_OF_VECTOR | GDAL_OF_RASTER' MapServer/src/mapogr.cpp \
 && cmake -S MapServer -B MapServer/build \
      -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local \
      -DWITH_CLIENT_WFS=ON -DWITH_CLIENT_WMS=ON -DWITH_CURL=ON \
      -DWITH_PROTOBUFC=ON -DWITH_HARFBUZZ=ON -DWITH_FRIBIDI=ON \
      -DWITH_GEOS=ON -DWITH_POSTGIS=ON -DWITH_GIF=ON -DWITH_GDAL=ON \
      -DWITH_PYTHON=OFF \
 && cmake --build MapServer/build -j${JOBS} && cmake --install MapServer/build \
 && rm -rf MapServer && ldconfig

# ---- Apache
RUN a2enmod cgi rewrite fcgid alias headers \
 && ln -s /usr/local/bin/mapserv /usr/lib/cgi-bin/mapserv \
 && a2dissite 000-default
COPY apache_mapserver.conf.template /etc/apache2/sites-available/mapserver.conf.template
RUN envsubst '${MAPSERVER_HOST}' < /etc/apache2/sites-available/mapserver.conf.template \
      > /etc/apache2/sites-available/mapserver.conf \
 && a2ensite mapserver \
 && mkdir -p /var/log/apache2 /opt/mapserver/maps /opt/mapserver/test \
 && touch /var/log/apache2/mapserver.log

COPY mapserver.conf /usr/local/etc/mapserver.conf

# Mars CRS definitions (spherical equirectangular, R = 3396190 m)
COPY proj/IAU_2015 /usr/local/share/proj/IAU_2015
COPY proj/mars2000 /usr/local/share/proj/mars2000

ENV PROJ_LIB=/usr/local/share/proj \
    PROJ_DATA=/usr/local/share/proj \
    PROJ_IGNORE_CELESTIAL_BODY=YES \
    GDAL_DATA=/usr/local/share/gdal \
    LD_LIBRARY_PATH=/usr/local/lib

EXPOSE 80
CMD ["apachectl", "-D", "FOREGROUND"]
