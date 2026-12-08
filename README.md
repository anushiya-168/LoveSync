# LoveSync

**Discover your connection.** LoveSync is a Streamlit app for exploring a name-based score alongside each participant's Vedic Janma Rasi (sidereal Moon sign), with local score history and downloadable PDF reports.

> **Entertainment and reflection only.** The name score is not scientific. Janma Rasi identifies a calculated Moon sign; it is not a relationship prediction. LoveSync does not calculate a traditional Vedic compatibility score.

## At a glance

| | |
|---|---|
| **Interface** | Streamlit, with responsive layouts and light/dark themes |
| **Compatibility perspectives** | Name score and unscored Janma Rasi |
| **Visualizations** | Plotly |
| **Reports** | In-memory PDF generation with ReportLab |
| **History** | Local SQLite database |

## Contents

- [Features](#features)
- [Technology stack](#technology-stack)
- [Screenshots](#screenshots)
- [Project structure](#project-structure)
- [Getting started on Windows](#getting-started-on-windows)
- [Run the application](#run-the-application)
- [Run the tests](#run-the-tests)
- [PDF reports](#pdf-reports)
- [Birth details and Janma Rasi](#birth-details-and-janma-rasi)
- [SQLite history and privacy](#sqlite-history-and-privacy)
- [Architecture](#architecture)
- [Disclaimer](#disclaimer)

## Features

- **Name connection:** A deterministic score based on normalized participant names.
- **Vedic Janma Rasi:** Each participant's birth date and birthplace are required. Exact birth time is optional; when unknown, LoveSync checks the Moon's sign throughout the local date and reports possible Rasis if it crosses a boundary. A known Rasi can also be selected manually.
- **Combined insights:** A summary of the available scores, shared strengths, different preferences, reflections, and suggestions.
- **Results dashboard:** A separate name score, Plotly charts, Vedic Moon-sign details, and relationship insights.
- **Match history:** Search and paginate saved score summaries, and delete individual entries.
- **PDF reports:** Download a styled report with the name score, participant names, Vedic Moon-sign details, insights, suggestions, generation date, and disclaimer.
- **Responsive appearance:** A romantic visual theme with configured light and dark palettes.

## Technology stack

- **Python**
- **Streamlit 1.68.0** for the web application
- **Plotly 7.2.0** for compatibility and personality charts
- **SQLite** via Python's standard-library `sqlite3` module
- **ReportLab 5.1.3** for PDF generation
- **pytest 9.2.0** for development and tests, installed from `requirements-dev.txt`
- **geopy 2.4.1**, **pyswisseph3 0.1.0**, and **timezonefinder 6.5.9** for
  birthplace lookup, astronomical calculations, and timezone resolution

Production dependencies are pinned in [`requirements.txt`](requirements.txt). Development and test dependencies are in [`requirements-dev.txt`](requirements-dev.txt), which also installs the production dependencies.

## Screenshots

Screenshots are not currently included in the repository. Add captures under `docs/screenshots/` and uncomment or update the image links when they are available:

<!--
![LoveSync home and participant form](docs/screenshots/home.png)
![LoveSync compatibility results](docs/screenshots/results.png)
![LoveSync PDF report](docs/screenshots/pdf-report.png)
-->

## Project structure

```text
LoveSync/
├── app.py                          # Streamlit entry point and workflow
├── requirements.txt                # Pinned Python dependencies
├── requirements-dev.txt            # Test dependencies plus production dependencies
├── .gitignore                      # Ignores local databases and generated files
├── .streamlit/
│   └── config.toml                 # Light and dark theme configuration
├── assets/
│   └── style.css                   # Branded hero and feature-card styles
├── components/
│   ├── charts.py                   # Plotly visualizations
│   └── dashboard.py                # Reusable UI, report orchestration, history
├── core/
│   ├── calculator.py               # Deterministic name-based score
│   ├── personality.py              # Standalone personality matching engine
│   ├── geocoding.py                # Birthplace coordinates and timezone lookup
│   ├── vedic_astrology.py           # Lahiri sidereal Moon and Janma Rasi
│   └── insights.py                 # Combined compatibility insights
├── database/
│   └── db_manager.py               # SQLite score-history operations
├── reports/
│   └── pdf_generator.py            # PDF report generation
└── tests/
    ├── test_calculator.py
    ├── test_charts.py
    ├── test_dashboard.py
    ├── test_db_manager.py
    ├── test_insights.py
    ├── test_pdf_generator.py
    ├── test_personality.py
    ├── test_geocoding.py
    └── test_vedic_astrology.py
```

The `lovesync.db` file is created locally when the application runs; it is not part of the source tree and is ignored by Git.

## Getting started on Windows

Open PowerShell in the project directory. Make sure Python and the Python Launcher (`py`) are installed.

### 1. Create a virtual environment

```powershell
py -3 -m venv .venv
```

### 2. Activate it

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell does not allow activation, use the virtual environment's Python executable directly in the commands below, for example `.\.venv\Scripts\python.exe`.

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

## Run the application

From the project directory with the virtual environment active:

```powershell
python -m streamlit run app.py
```

Open the local URL printed by Streamlit in your browser. Enter both participants' names, birth dates, birth cities, and birth countries. Enter exact local birth times if available, or select **I don't know my birth time**. Optionally select a Rasi if it is already known, then choose **Explore compatibility**.

## Deploy on Streamlit Community Cloud

Set the app's Python version to **3.12** before deploying:

1. Open the app's settings in Streamlit Community Cloud and select **Advanced settings**.
2. Set **Python version** to **3.12** and save.
3. Let Community Cloud rebuild the app.

LoveSync's pinned dependencies are verified for Python 3.12. In particular, `timezonefinder==6.5.9` and its `cffi==1.17.1` dependency provide Linux CPython 3.12 wheels. Python 3.14 does not have compatible wheels for these pinned versions, so pip attempts a source build; Community Cloud's image lacks the `ffi.h` header needed by that build.

## Run the tests

Run the complete test suite from the project directory:

```powershell
python -m pytest -q
```

The tests cover the compatibility engines, charts, dashboard workflow, SQLite manager, and PDF generator.

## PDF reports

After generating a report, use **Download PDF report** in the results dashboard. LoveSync generates the PDF in memory and sends it to the browser as a download; it does not save the PDF to the project folder or database. The report includes participant names and the available compatibility results, insights, and suggestions.

## Birth details and Janma Rasi

Birth dates must be between January 1, 1950 and December 31, 2026, and cannot be in the future. Only the birth city is required; state/province, country, coordinates, and IANA timezone are resolved through the Photon geocoder using OpenStreetMap data. If a city name matches multiple locations, choose the correct city, state/province, and country separately for each participant, then click **Confirm Birthplaces**. Choices persist while the app reruns and are cleared only when that participant's submitted city changes. Exact local birth time is optional. LoveSync uses the resolved timezone to convert a supplied birth time to UTC and rejects ambiguous or nonexistent daylight-saving times instead of guessing. Photon is queried only after form submission; successful lookups are cached in memory for the running process. The results panel credits OpenStreetMap contributors.

The Moon's geocentric longitude is calculated with Swiss Ephemeris using the Lahiri (Chitrapaksha) ayanamsa and mapped into one of the twelve Janma Rasis. With an exact time, the app calculates the Rasi at that instant. Without a time, it evaluates the full local calendar date: a single Rasi is labelled date-based, while a date spanning a Rasi boundary shows all possible signs and remains uncertain. Users can optionally select a known Rasi manually. When both participants have confirmed Rasis, the dashboard shows a basic unscored Rasi comparison; traditional porutham scores and full Kundali matching are not implemented. The name score is independent of astrology and is displayed separately.

`pyswisseph3` is distributed under the AGPL-3.0-or-later license, with a separate professional license available from Astrodienst. Users who distribute this application or provide it as a network service must review and comply with the applicable Swiss Ephemeris license terms. The repository does not otherwise declare a project-wide license.

## SQLite history and privacy

By default, the app creates `lovesync.db` in its current working directory. SQLite runs locally and does not require a separate database server.

To select another database file in PowerShell, set `LOVESYNC_DB_PATH` before starting the application:

```powershell
$env:LOVESYNC_DB_PATH = "C:\path\to\lovesync.db"
python -m streamlit run app.py
```

Saved history contains the name score, optional legacy component score fields, and a UTC creation timestamp. Participant names, dates of birth, birth times, birthplaces, personality answers, and free-text insights are not stored in the history database. The entered birth city is sent to Photon for the requested lookup; resolved coordinates and birth details are used in the current report.

## Architecture

The application separates the interface, compatibility engines, persistence, and report generation:

1. **`app.py`** manages the Streamlit workflow and session state, validates participant details, and handles analysis submission.
2. **`components/dashboard.py`** combines the engine results and renders the reusable home, results, PDF-download, and history sections.
3. **`core/`** contains the name calculator, standalone personality matcher, birthplace resolver, Lahiri Moon calculation, and relationship insights engine.
4. **`components/charts.py`** renders Plotly visualizations for available component scores and optional trait scores.
5. **`database/db_manager.py`** stores and retrieves score-only match history in SQLite.
6. **`reports/pdf_generator.py`** builds the downloadable PDF from the current report results.

```text
 Name + exact birth details
        │
        ▼
 Name score ── Janma Rasi
        │
        ▼
Relationship insights
          ┌──────┴──────┐
          ▼             ▼
   Streamlit results   PDF report
          │
          ▼
   SQLite score history
```

## Disclaimer

LoveSync is for entertainment and self-reflection only. The name score is not scientific or relationship advice. Janma Rasi is an astronomical calculation, but LoveSync does not implement a traditional Vedic compatibility score; no result should be treated as a prediction of relationship success.
