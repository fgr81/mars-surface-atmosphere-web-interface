# SPDX-License-Identifier: GPL-3.0-or-later
# Flask front-end + analysis scripts.

FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg \
    MPLCONFIGDIR=/tmp/matplotlib \
    LOG_DIR=/log \
    DATA_DIR=/data

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ /app/
COPY templates/ /app/templates/
COPY static/ /app/static/

RUN mkdir -p /log /data

EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=5s --start-period=15s \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/', timeout=4)"

# the analysis scripts can run for several minutes on a cold cache
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:8000", "--timeout", "1200", "app:app"]
