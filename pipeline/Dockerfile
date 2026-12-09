# SPDX-License-Identifier: GPL-3.0-or-later
# Offline processing: sand-flux datasets, maps/shapefiles, regional plots.
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg \
    MPLCONFIGDIR=/tmp/matplotlib \
    MARS_SIMS_DIR=/sims \
    MARS_PLOTS_DIR=/plots \
    MARS_SHAPES_DIR=/shapes \
    SHAPE_ZIPS_DIR=/shape_zips \
    MARS_MAPS_DIR=/maps \
    LOG_DIR=/logs

RUN apt-get update && apt-get install -y --no-install-recommends zip \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /pipeline
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./
COPY scripts/ ./scripts/
RUN chmod +x scripts/*.sh && mkdir -p /logs

CMD ["bash"]
