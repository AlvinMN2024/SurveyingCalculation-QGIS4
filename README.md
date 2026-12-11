# Surveying Calculation for QGIS

An unofficial QGIS 4 compatibility port of the **SurveyingCalculation** plugin, originally created by Zoltan Siki and DigiKom Kft. The original project targeted QGIS 2.x; this copy updates it for QGIS 4.

The QGIS 4 port is maintained by [AlvinMN2024](https://github.com/AlvinMN2024/SurveyingCalculation-QGIS4). It is not an official release or endorsement by the original authors, DigiKom Kft., QGIS, or GNU Gama.

## Status

Version **0.3.5** has been exercised with the included tutorial data in **QGIS 4.4.0**. This confirms the tutorial workflow tried so far; it does not mean every tool or every QGIS 4 version has been fully validated.

## Features

The plugin adds tools to QGIS for:

- Creating coordinate lists and fieldbooks, and importing fieldbook files
- Single point and traverse calculations
- Network adjustment and free station calculations
- Coordinate transformations and polygon division
- Plotting from templates and batch plotting to PDF

The fieldbook importers include Leica GSI, Geodimeter JOB/ARE, Sokkia CRD, SurvCE RW5, and STONEX DAT formats.

## Requirements

- QGIS **4.4 or newer**. QGIS 4.4.0 is the version tested so far.
- [GNU Gama](https://www.gnu.org/software/gama/) for network adjustment and free station calculations. Install it separately and select the `gama-local` executable in the plugin settings.

## Install

For a direct QGIS install, download the plugin-install ZIP asset from the project's **Releases** page, then in QGIS open **Plugins → Manage and Install Plugins → Install from ZIP** and select the downloaded file. Enable SurveyingCalculation in the plugin manager if QGIS does not enable it automatically.

Use the release's plugin-install ZIP rather than GitHub's automatically generated “Source code” archive.

## Tutorial and sample data

Sample datasets are included in `sample/`, and plotting templates are in `template/`. The original [tutorial](https://www.digikom.hu/SurveyingCalculation/tutorial.html) and [user guide](https://www.digikom.hu/SurveyingCalculation/usersguide.html) explain the workflows, but were written for QGIS 2.x; screenshots and some steps may differ in QGIS 4.

## Report an issue

Report problems in the [GitHub Issues](https://github.com/AlvinMN2024/SurveyingCalculation-QGIS4/issues) page. Include your QGIS version, operating system, the steps that led to the problem, and the full error text or traceback. For calculation issues, include a small sample dataset when possible.

## Project history and license

This port is based on the original source at [zsiki/ls](https://github.com/zsiki/ls), created by Zoltan Siki and DigiKom Kft. Original copyright notices are retained in the source. This port is distributed under the **GNU General Public License, version 2 or (at your option) any later version**; see [LICENSE](LICENSE).
