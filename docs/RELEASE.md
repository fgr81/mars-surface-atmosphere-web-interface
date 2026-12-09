<!--
SPDX-License-Identifier: GPL-3.0-or-later
Copyright (C) 2025-2026 Fabio Massimo Grasso and co-authors
Part of the Martian Surface/Atmosphere Web Interface (see LICENSE).
-->
# Publishing and archiving

Two Zenodo records are used: the **software** (this repository, automatic) and the
**data** behind the paper figures (uploaded by hand). The large GCM output is not
archived on Zenodo (228 GiB for simulation 00, above the 50 GB record limit); it is
served by the project's OPeNDAP server, <https://opendap.mars.le.isac.cnr.it/opendap/>.

## 1. Software record (GitHub -> Zenodo)

1. Create the public GitHub repository and push this tree.
2. On <https://zenodo.org/account/settings/github/> enable the repository.
3. Fill in `repository-code` in `CITATION.cff`, commit.
4. On GitHub create a release (tag `v1.0.0`). Zenodo archives it and reads
   `.zenodo.json` (creators, licence, description).
5. Copy the **concept DOI** (always resolves to the latest version) into
   `CITATION.cff` (`doi:`) and into the README badge line; set `date-released`
   to the release date; commit. The DOI of the paper's sentence is the concept DOI.

## 2. Data record (manual upload)

Suggested content (all small, well below the 50 GB / 100 files limits):

| File | Content |
|------|---------|
| `MARS_SHAPES_00.zip` | point shapefiles and CF NetCDF maps for simulation 00 (about 24 MB), as read by MapServer |
| `DustScenario_Background.nc` | dust scenario used by the GCM run |
| `figures_data/` | the data plotted in each paper figure (Kok 2010 threshold 0.01; Rubanenko et al. 2023 thresholds 0.01 and 0.005) |
| `README.txt` | file list, variables, units, CRS, link to the software DOI and to the OPeNDAP server |

Metadata: type *Dataset*, licence CC-BY-4.0 (data) or the licence chosen by the
authors, same creators and order as `CITATION.cff`, *related identifier*
"is supplemented by" the software DOI and the paper.

## 3. Sentence for the paper (Computer Code and Data Availability)

> The source code of the Martian Surface/Atmosphere Web Interface is released under
> the GNU General Public License v3.0 and archived on Zenodo (DOI: 10.5281/zenodo.XXXXXXX;
> repository: https://github.com/<owner>/mars-surface-atmosphere-web-interface).
> The Docker configuration to deploy the full service is included. The maps and the
> data underlying the figures are available on Zenodo (DOI: 10.5281/zenodo.YYYYYYY).
> The Mars GCM output used in this work is publicly accessible through the OPeNDAP
> server of the project (https://opendap.mars.le.isac.cnr.it/opendap/), and the web
> interface is available at https://mars.le.isac.cnr.it. The base DEM is the USGS
> HRSC/MOLA blended product (Fergason et al., 2018).
