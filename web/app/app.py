# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2025-2026 Fabio Massimo Grasso and co-authors
# Part of the Martian Surface/Atmosphere Web Interface (see LICENSE).
"""Flask front-end of the Martian Surface/Atmosphere Web Interface.

Serves the HTML pages and, on request, runs the two analysis scripts
(``calcola_sand_flux.py`` and ``calcola_plot.py``) that compute the sand-flux
dataset and the bed-instability polar plot for a given grid point.
"""
import base64
import logging
import os
import re
import subprocess

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

LOG_DIR = os.environ.get("LOG_DIR", "/log")
DATA_DIR = os.environ.get("DATA_DIR", "/data")

logging.basicConfig(
    filename=os.path.join(LOG_DIR, "app.log"),
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(filename)s - Line %(lineno)d - %(message)s",
)

load_dotenv()

app = Flask(__name__)
# Public base URLs (scheme included) used by the browser, see .env.example
app.config["OPENDAP_URL"] = os.getenv("OPENDAP_URL", "")
app.config["MAPSERVER_URL"] = os.getenv("MAPSERVER_URL", "")

ALGORITHMS = {"kok_2010", "rubanenko_2023"}
SIMULATION_RE = re.compile(r"^[A-Za-z0-9_]+$")
SCRIPT_TIMEOUT_S = 1200


# ---------------------------------------------------------------- pages
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/analysis")
def analysis():
    return render_template("analysis.html")


@app.route("/simulations")
def simulations():
    return render_template("sims.html")


@app.route("/map", endpoint="map")
def map_page():
    return render_template("map.html")


@app.route("/map2", endpoint="map2")
def map2_page():
    return render_template("map2.html")


# ---------------------------------------------------------------- analysis
def _run(cmd, timeout=None):
    logging.debug("running %s", cmd)
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    logging.debug(result.stdout)
    if result.stderr:
        logging.debug(result.stderr)
    return result


def generate_sand_flux_datafile(simulation, th, lat, lon, algorithm):
    _run(
        ["python3", "./calcola_sand_flux.py", simulation, algorithm, str(th), str(lat), str(lon)],
        timeout=SCRIPT_TIMEOUT_S,
    )


def gen_plot(simulation, th, gamma, lat, lon, algorithm):
    _run(["python3", "./calcola_plot.py", simulation, algorithm, str(th), str(gamma), str(lat), str(lon)])


def _parse_request(data):
    """Validate user input: it ends up in file paths and in a subprocess call."""
    simulation = str(data.get("simulation", ""))
    flux = str(data.get("flux", ""))
    if not SIMULATION_RE.match(simulation):
        raise ValueError("invalid simulation")
    if flux not in ALGORITHMS:
        raise ValueError("invalid flux algorithm")
    th = float(data.get("th"))
    gamma = float(data.get("gamma"))
    lat = float(data.get("lat"))
    lon = float(data.get("lon"))
    if not (-90.0 <= lat <= 90.0 and -360.0 <= lon <= 360.0):
        raise ValueError("coordinates out of range")
    return simulation, flux, th, gamma, lat, lon


@app.route("/generate_plot", methods=["POST"])
def generate_plot():
    data = request.get_json(silent=True) or {}
    logging.debug(data)
    try:
        simulation, flux, th, gamma, lat, lon = _parse_request(data)
    except (TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400

    # th/gamma keep the formatting sent by the page (e.g. "0.01") because it is
    # part of the file names produced by the analysis scripts.
    th_s, gamma_s = str(data["th"]), str(data["gamma"])
    prefix = f"{DATA_DIR}/{simulation}"
    plot_filename = f"{prefix}/plots/{flux}__th_{th_s}__gamma_{gamma_s}__lat_{lat:.1f}__lon_{lon:.1f}_.svg"
    data_filename = f"{prefix}/sand_flux_data/{flux}__th_{th_s}.nc"

    if not os.path.isfile(data_filename):
        logging.debug("sand_flux_data %s not present, computing", data_filename)
        generate_sand_flux_datafile(simulation, th_s, lat, lon, flux)

    gen_plot(simulation, th_s, gamma_s, lat, lon, flux)

    if not os.path.isfile(plot_filename):
        return jsonify({"error": "plot not generated, see server log"}), 500
    with open(plot_filename, "rb") as plot_file:
        plot_data = base64.b64encode(plot_file.read()).decode("utf-8")
    return jsonify({"plot": plot_data})


if __name__ == "__main__":
    app.run(debug=False)
