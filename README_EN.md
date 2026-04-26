# ICU Bed Demand Constraint Inversion Optimizer

[![Python Version](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Test Status](https://img.shields.io/badge/tests-170%20passed-brightgreen.svg)](tests/)
[![Code Coverage](https://img.shields.io/badge/coverage-59%25-yellow.svg)](.coveragerc)

Uses OR-Tools CP-SAT constraint solver to model ICU bed turnover problems. Input historical data, output the "beds-turnover rate" relationship curve and critical points, answering the strategic question: "To achieve X turnover rate, what is the minimum number of ICU beds required?"

## Core Features

- **Constraint Inversion Modeling**: Based on OR-Tools CP-SAT, input historical ICU admission/discharge data, invert the minimum bed configuration that meets target turnover rate
- **Multi-Scenario Analysis**: Supports normal/high-load/emergency three preset scenarios, with flexible custom parameter configuration
- **Pareto Frontier Analysis**: Displays the trade-off relationship between bed count and turnover rate
- **Sensitivity Analysis**: Incrementally increase bed count to find optimal solutions, identifying critical threshold points
- **Visualized Output**: HTML interactive report + ECharts graphs + CSV lists
- **CLI Interactive Tool**: Supports both command-line arguments and interactive guided usage modes

## Tech Stack

- **Python 3.11+**: Primary development language
- **OR-Tools (Google)**: CP-SAT constraint solver
- **PuLP**: Linear programming fallback solver
- **Pandas**: Data processing and analysis
- **ECharts**: Visualization charts (Python wrapper)
- **Jinja2**: HTML report template engine
- **Matplotlib**: Backup visualization

## Directory Structure

```
icu-bed-inverter/
├── .gitignore
├── README.md
├── requirements.txt
├── setup.py                        # Package installation config
├── buymeacoffee.png
├── __init__.py                     # Package initialization
├── __main__.py                     # Supports python -m icu-bed-inverter invocation
├── data/
│   ├── README.md
│   ├── icu_admissions_2024.csv      # Sample data (CSV format)
│   ├── icu_admissions_2024.xlsx     # Sample data (Excel format)
│   ├── icu_admissions_2024.json      # Sample data (JSON format)
│   └── data_stats.json              # Data statistics summary
├── src/
│   ├── __init__.py
│   ├── data_loader.py               # Multi-format data loader (CSV/Excel/JSON)
│   ├── synthetic_data.py            # Synthetic data generator
│   ├── stats.py                     # Bed turnover statistics module
│   ├── constraint_model.py          # OR-Tools CP-SAT constraint modeling engine
│   ├── scenario_generator.py         # Parameterized scenario generator (4 presets + custom)
│   ├── solver.py                    # Solver wrapper (CP-SAT + PuLP fallback)
│   ├── result_processor.py           # Result post-processor (metrics extraction, critical point detection)
│   ├── visualizer.py                # ECharts visualization module (4 chart types)
│   ├── html_report.py               # HTML report generator (Jinja2 template)
│   ├── csv_exporter.py              # CSV exporter (4 list types)
│   ├── cli.py                       # CLI main program (complete argument parsing)
│   ├── terminal_output.py           # Terminal color output (ANSI support)
│   └── main.py                      # Package entry point (python -m invocation)
├── templates/
│   └── report.html                  # HTML report Jinja2 template
├── tests/
│   ├── __init__.py
│   ├── conftest.py                  # pytest shared fixtures
│   ├── test_data_loader.py
│   ├── test_stats.py
│   ├── test_constraint_model.py
│   ├── test_solver.py
│   ├── test_result_processor.py
│   └── test_integration.py          # Full pipeline integration test
├── pytest.ini                       # pytest configuration
├── .coveragerc                      # Code coverage configuration
└── output/                         # Analysis results output directory (generated at runtime)
```

## Quick Start

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Prepare Data

Place ICU admission/discharge data into the `data/` directory. Supports CSV/Excel/JSON three formats. Refer to `data/README.md` for data format requirements.

### Run Analysis

**Command-line mode:**

```bash
python -m icu-bed-inverter --data data/icu_admissions_2024.csv --scenario normal
```

**Interactive mode:**

```bash
python -m icu-bed-inverter
```

### Complete CLI Parameter Reference

| Parameter | Short | Description | Default |
|------|------|------|--------|
| `--data` | `-d` | ICU admission/discharge data file path (required, supports CSV/Excel/JSON) | - |
| `--scenario` | `-s` | Analysis scenario: `normal`/`high`/`emergency`/`relaxed`/`custom` | `normal` |
| `--beds` | `-b` | Total ICU bed count | `30` |
| `--target-turnover` | `-t` | Target turnover rate (discharges / average occupied beds) | Scenario preset |
| `--avg-los` | - | Average length of stay upper limit (days) | Scenario preset |
| `--max-los` | - | Maximum length of stay upper limit (days) | Scenario preset |
| `--max-utilization` | `-u` | Bed utilization upper limit (0-1, e.g. 0.85 = 85%) | Scenario preset |
| `--emergency-capacity` | `-e` | Emergency admission capacity (persons/day) | - |
| `--nurse-ratio` | `-n` | Nurse-to-patient ratio (e.g. 0.4 = 4 nurses per 10 beds) | - |
| `--format` | `-f` | Output format: `html`/`csv`/`both` | `html` |
| `--output` | `-o` | Output directory path | `output` |
| `--timeout` | - | Solver timeout (seconds) | `60` |
| `--beds-range` | - | Bed search range (min max) | `5 200` |
| `--solve-mode` | `-m` | Solve mode: `standard`/`sensitivity`/`pareto` | `standard` |
| `--no-pulp-fallback` | - | Disable PuLP fallback solver | `False` |
| `--quiet` | `-q` | Quiet mode, reduce output | `False` |
| `--version` | `-v` | Display version info | - |

**Solve mode descriptions:**
- `standard`: Standard mode, solve for minimum bed count meeting constraints
- `sensitivity`: Sensitivity analysis mode, incrementally increase bed count to find optimal solutions, identify critical threshold points
- `pareto`: Pareto frontier analysis, display trade-off relationship between bed count and turnover rate

### Interactive Mode Usage

When started without arguments, enters interactive guided mode with the following steps:

```
$ python -m icu-bed-inverter

============================================================
  ICU Bed Demand Constraint Inversion Optimizer
  OR-Tools CP-SAT Constraint Solver
============================================================

[1/4] Configure Data Source
----------------------------------------
Please provide the path to ICU admission/discharge data file
  Supported formats: CSV (.csv), Excel (.xlsx), JSON (.json)
  Press Enter to use sample data: data/icu_admissions_2024.csv

Data file path:                              # Enter path or press Enter for sample data

[2/4] Select Analysis Scenario
----------------------------------------
Please select an analysis scenario:
  [1] normal    - Standard operations (turnover ≥2.5, LOS ≤7 days)
  [2] high      - High load (turnover ≥3.0, LOS ≤5 days)
  [3] emergency - Emergency (turnover ≥3.5, LOS ≤4 days)
  [4] relaxed   - Relaxed (turnover ≥2.0, LOS ≤10 days)
  [5] custom    - Custom parameters
Enter option [1-5, default 1]:               # Select 1-5

[3/4] Set Target Parameters
----------------------------------------
  (custom scenario prompts for target turnover, max LOS, bed utilization upper limit)

[4/4] Configure Output
----------------------------------------
Please select output format:
  [1] html - Interactive HTML analysis report (recommended)
  [2] csv  - CSV list export
  [3] both - Generate both HTML report and CSV list
Output directory [default: output]:          # Enter directory or press Enter for default
```

After confirmation, analysis runs and results are displayed in the terminal and saved to the specified output directory.

### Output Description

**HTML Report (`output/icu_report_{scenario}_{timestamp}.html`)**:
- Report header: project name, data time range, analysis scenario
- Key findings summary: minimum required beds, recommended bed count, turnover target
- Bed-turnover curve: ECharts interactive chart, supports zoom and export
- Historical trend charts: bed utilization time series, average LOS histogram, admission/discharge comparison, seasonal fluctuation radar chart
- Scenario comparison table: key metrics comparison for normal/high-load/emergency scenarios
- Recommendations section: improvement suggestions, next steps

**CSV Lists (`output/` directory)**:
- `statistics_summary_{timestamp}.csv`: Historical statistics summary (total admissions/discharges, average LOS, bed utilization, turnover rate)
- `scenario_{scenario}_{timestamp}.csv`: Scenario analysis results (solver status, minimum beds, recommended beds, constraint satisfaction)
- `recommendation_{scenario}_{timestamp}.csv`: Recommended solutions (metrics, assumptions, potential risks)

**Terminal Output**:
- Analysis progress (5-step flow: [1/5] Load data → [2/5] Initialize engine → [3/5] Execute solve → [4/5] Generate output → [5/5] Complete)
- Color-highlighted key metrics
- Warning messages (data anomalies, constraint conflicts, infeasibility suggestions)

## Scenario Reference

| Scenario | Turnover Target | Max LOS | Max Utilization |
|------|-----------|-----------|---------------|
| Normal | ≥2.5 | ≤7 days | ≤85% |
| High Load | ≥3.0 | ≤5 days | ≤90% |
| Emergency | ≥3.5 | ≤4 days | ≤95% |
| Relaxed | ≥2.0 | ≤10 days | ≤75% |

## Target Users

- Hospital administrators: Strategic bed capacity planning
- ICU directors: Optimize turnover rate and service quality
- IT department: Data-driven decision support
- Medical insurance office: Cost control and resource allocation

## Documentation

Detailed technical documentation in `docs/` directory:

- [Architecture Design](docs/ARCHITECTURE.md) - System architecture, core modules, data flow design
- [Algorithm Documentation](docs/ALGORITHM.md) - Mathematical model, CP-SAT solving algorithm, sensitivity analysis
- [Installation Guide](docs/INSTALLATION.md) - Environment configuration, dependency installation, common issues

Contribution guidelines in [CONTRIBUTING.md](CONTRIBUTING.md).

## FAQ

**Q1: What to do if the solver shows UNBOUNDED or infeasible?**
A1: This occurs when constraints are too strict (e.g., target turnover too high + LOS limit too short). Suggested actions:
- Lower target turnover rate (e.g., from 3.5 to 3.0)
- Relax max LOS (e.g., from 4 days to 7 days)
- Use `python -m icu-bed-inverter --scenario relaxed` to verify the base model first
- Check if historical data has too many extreme values (patients with abnormally long stays)

**Q2: What are the data file format requirements?**
A2: Supports CSV/Excel/JSON three formats. Required fields:
- `patient_id`: Unique patient identifier
- `admission_time`: Admission time (format: `YYYY-MM-DD HH:MM:SS`)
- `discharge_time`: Discharge time (same format, must be later than admission time)
Optional fields: `bed_id` (bed number), `department`, `discharge_destination`

**Q3: How to interpret the Pareto frontier chart?**
A3: The Pareto frontier shows the optimal trade-off between bed count and turnover rate:
- Above the curve (more beds + higher turnover): Cannot be simultaneously achieved by current model
- Points on the curve: Theoretical optimal turnover rate for a given bed count
- Critical point (curve bend): Small bed increase yields large turnover improvement — optimal investment node

**Q4: What is the difference between sensitivity analysis and Pareto analysis?**
A4:
- Sensitivity analysis: Starting from current bed configuration, incrementally add beds, observe marginal value changes of each constraint, identify bottleneck constraints
- Pareto analysis: Fix objective function, find optimal balance point set between multiple objectives (minimize bed count vs maximize turnover rate)

**Q5: What is the PuLP fallback solver? Why is it needed?**
A5: PuLP is a pure Python linear programming library. When OR-Tools CP-SAT cannot find feasible solutions under extreme parameters, PuLP can provide approximate reference solutions or degradation suggestions via LP Relaxation, improving overall robustness.

**Q6: How to use Docker deployment?**
A6: (Dockerfile is planned;届时可使用以下命令)
```bash
docker build -t icu-bed-inverter .
docker run -v $(pwd)/data:/app/data icu-bed-inverter --data /app/data/icu_admissions_2024.csv --scenario normal
```

## License

MIT License
