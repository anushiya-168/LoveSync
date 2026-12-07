# LoveSync

**Discover your connection.** LoveSync is a Streamlit app for exploring compatibility through name-based scoring, personality preferences, and zodiac-inspired reflection. It brings the three perspectives together in one results dashboard, with local score history and downloadable PDF reports.

> **Entertainment and reflection only.** LoveSync scores and zodiac interpretations are not scientific and do not predict relationship outcomes.

## At a glance

| | |
|---|---|
| **Interface** | Streamlit, with responsive layouts and light/dark themes |
| **Compatibility perspectives** | Name, personality, and zodiac |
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
- [SQLite history and privacy](#sqlite-history-and-privacy)
- [Architecture](#architecture)
- [Disclaimer](#disclaimer)

## Features

- **Name connection:** A deterministic score based on normalized participant names.
- **Personality questionnaire:** Each participant answers 12 structured questions covering communication, emotional intelligence, trust, romantic expression, conflict resolution, social preferences, lifestyle, and future goals.
- **Zodiac perspective:** Birth dates are used to identify signs and compare their elements and modalities, with an entertainment-oriented score, explanation, strengths, and potential challenges.
- **Combined insights:** A summary of the available scores, shared strengths, different preferences, reflections, and suggestions.
- **Results dashboard:** Overall and component scores, Plotly charts, personality alignment, zodiac details, and relationship insights.
- **Match history:** Search and paginate saved score summaries, and delete individual entries.
- **PDF reports:** Download a styled report with scores, participant names, personality and zodiac details, insights, suggestions, generation date, and disclaimer.
- **Responsive appearance:** A romantic visual theme with configured light and dark palettes.

## Technology stack

- **Python**
- **Streamlit 1.68.0** for the web application
- **Plotly 7.2.0** for compatibility and personality charts
- **SQLite** via Python's standard-library `sqlite3` module
- **ReportLab 5.1.3** for PDF generation
- **pytest 9.2.0** for the test suite

The project pins its dependencies in [`requirements.txt`](requirements.txt). Install them into a virtual environment as described below.

## Screenshots

Screenshots are not currently included in the repository. Add captures under `docs/screenshots/` and uncomment or update the image links when they are available:

<!--
![LoveSync home and questionnaire](docs/screenshots/home.png)
![LoveSync compatibility results](docs/screenshots/results.png)
![LoveSync PDF report](docs/screenshots/pdf-report.png)
-->

## Project structure

```text
LoveSync/
├── app.py                          # Streamlit entry point and workflow
├── requirements.txt                # Pinned Python dependencies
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
│   ├── personality.py              # Questions and personality matching
│   ├── zodiac.py                   # Sign, element, modality, and score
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
    └── test_zodiac.py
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
python -m pip install -r requirements.txt
```

## Run the application

From the project directory with the virtual environment active:

```powershell
python -m streamlit run app.py
```

Open the local URL printed by Streamlit in your browser. Enter both participants' names and birth dates, complete the questionnaire for each person, then choose **Explore our compatibility** to view the report.

## Run the tests

Run the complete test suite from the project directory:

```powershell
python -m pytest -q
```

The tests cover the compatibility engines, charts, dashboard workflow, SQLite manager, and PDF generator.

## PDF reports

After generating a report, use **Download PDF report** in the results dashboard. LoveSync generates the PDF in memory and sends it to the browser as a download; it does not save the PDF to the project folder or database. The report includes participant names and the available compatibility results, insights, and suggestions.

## SQLite history and privacy

By default, the app creates `lovesync.db` in its current working directory. SQLite runs locally and does not require a separate database server.

To select another database file in PowerShell, set `LOVESYNC_DB_PATH` before starting the application:

```powershell
$env:LOVESYNC_DB_PATH = "C:\path\to\lovesync.db"
python -m streamlit run app.py
```

Saved history contains aggregate compatibility scores and a UTC creation timestamp. Participant names, dates of birth, questionnaire answers, and free-text insights are not stored in the history database. The dashboard supports searching, pagination, and deleting individual saved matches.

## Architecture

The application separates the interface, compatibility engines, persistence, and report generation:

1. **`app.py`** manages the Streamlit workflow and session state, validates participant details, collects questionnaire responses, and handles analysis submission.
2. **`components/dashboard.py`** combines the engine results and renders the reusable home, results, PDF-download, and history sections.
3. **`core/`** contains the name calculator, personality matcher, zodiac matcher, and relationship insights engine.
4. **`components/charts.py`** renders Plotly visualizations for component scores and personality traits.
5. **`database/db_manager.py`** stores and retrieves score-only match history in SQLite.
6. **`reports/pdf_generator.py`** builds the downloadable PDF from the current report results.

```text
Participant details + questionnaire
                 │
                 ▼
 Name ── Personality ── Zodiac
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

LoveSync is for entertainment and self-reflection only. Compatibility scores and zodiac interpretations are not scientific, are not relationship advice, and should not be treated as predictions of relationship success.
