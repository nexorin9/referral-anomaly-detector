# Medical Alliance Referral Anomaly Graph Detector

Models real referral directed graphs within medical alliances using graph theory to automatically detect four types of anomalies:

- **Bypass Anomaly**: Patients bypass contracted institutions and refer directly to non-neighboring institutions
- **Blockage Anomaly**: An institution should refer patients downward but fails to do so; in-degree is normal but out-degree is zero or significantly low
- **Blackhole Anomaly**: Patient transfers out from Institution A and disappears; Institution B does not continue the downward referral
- **Pingpong Anomaly**: Same patient repeatedly transfers between two institutions (≥3 times within 30 days)

Core implementation uses NetworkX for graph analysis. Target departments: Medical Alliance Management Office, Medical Affairs Department.

## Features

- Four types of anomaly detection: bypass, blockage, blackhole, pingpong
- Referral directed graph construction and statistics (degree distribution, PageRank, referral density)
- Interactive HTML visualization (graph, anomaly reports, institution details)
- CLI command-line tool with CSV batch export support
- YAML configuration file support for flexible detection threshold configuration

## Installation

```bash
pip install -r requirements.txt
```

## Quick Start

1. Prepare CSV data (institutions.csv and referrals.csv)
2. Import data: `python -m referral_anomaly_detector import -i data/institutions.csv -r data/referrals.csv`
3. Build graph: `python -m referral_anomaly_detector build-graph`
4. Detect anomalies: `python -m referral_anomaly_detector detect`
5. Generate report: `python -m referral_anomaly_detector report`

## Command Reference

### Global Options

```bash
-v, --verbose          # Verbose output mode
-c, --config <path>    # Specify YAML configuration file path
```

### import — Import and Standardize Data

```bash
python -m referral_anomaly_detector import \
    --institutions data/institutions.csv \
    --referrals data/referrals.csv \
    [--output-dir data] \
    [-v]
```

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--institutions` | Yes | - | Institution info CSV file path |
| `--referrals` | Yes | - | Referral record CSV file path |
| `--output-dir` | No | `data` | Standardized output directory |
| `-v` | No | false | Verbose output |

**Output Files**:
- `data/normalized_institutions.json` — Standardized institution information
- `data/normalized_referrals.json` — Standardized referral records

---

### build-graph — Build Referral Directed Graph

```bash
python -m referral_anomaly_detector build-graph \
    [--data-dir data] \
    [--graph-file data/referral_graph.gpickle] \
    [-v]
```

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--data-dir` | No | `data` | Standardized data directory (reads normalized_*.json) |
| `--graph-file` | No | `data/referral_graph.gpickle` | Graph file output path |
| `-v` | No | false | Verbose output |

**Output File**:
- `data/referral_graph.gpickle` — NetworkX directed graph serialized file

---

### detect — Execute Anomaly Detection

```bash
python -m referral_anomaly_detector detect \
    [--data-dir data] \
    [--graph-file data/referral_graph.gpickle] \
    [--type all|bypass|blockage|blackhole|pingpong] \
    [--output anomalies.csv] \
    [-v]
```

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--data-dir` | No | `data` | Standardized data directory |
| `--graph-file` | No | `data/referral_graph.gpickle` | Graph file path |
| `--type` | No | `all` | Anomaly type filter (`all` or one of the four types) |
| `--output` | No | - | CSV export path (optional) |
| `-v` | No | false | Verbose output |

**Output**: Prints anomaly count statistics by type in terminal, supports `--output` for CSV export.

---

### analyze-institution — Single Institution Deep Analysis

```bash
python -m referral_anomaly_detector analyze-institution \
    --institution-id <ID> \
    [--data-dir data] \
    [--graph-file data/referral_graph.gpickle] \
    [-v]
```

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--institution-id` | Yes | - | Institution ID to analyze |
| `--data-dir` | No | `data` | Standardized data directory |
| `--graph-file` | No | `data/referral_graph.gpickle` | Graph file path |
| `-v` | No | false | Verbose output |

**Output**: Transfer-in/transfer-out statistics for the institution, TOP transfer-in/transfer-out institutions, anomaly record summary.

---

### stats — Full Network Statistics Report

```bash
python -m referral_anomaly_detector stats \
    [--data-dir data] \
    [--graph-file data/referral_graph.gpickle] \
    [-v]
```

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--data-dir` | No | `data` | Standardized data directory |
| `--graph-file` | No | `data/referral_graph.gpickle` | Graph file path |
| `-v` | No | false | Verbose output |

**Output**: Total institution count, edge count, total referral count, network density, degree distribution, TOP10 transfer-out/transfer-in institutions, TOP10 PageRank institutions.

---

### report — Generate HTML Visualization Report

```bash
python -m referral_anomaly_detector report \
    [--data-dir data] \
    [--graph-file data/referral_graph.gpickle] \
    [--output-dir output] \
    [--institution <ID>] \
    [--open] \
    [-v]
```

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--data-dir` | No | `data` | Standardized data directory |
| `--graph-file` | No | `data/referral_graph.gpickle` | Graph file path |
| `--output-dir` | No | `output` | HTML report output directory |
| `--institution` | No | - | Generate detail page for specified institution only (optional) |
| `--open` | No | false | Auto-open in browser after generation |
| `-v` | No | false | Verbose output |

**Output Files**:
- `output/graph.html` — Interactive referral relationship network graph (PyVis)
- `output/anomaly_report.html` — Anomaly report (with ECharts charts)
- `output/institutions/` — Detail pages for each institution (batch)
- `output/index.html` — Overview page

## Configuration File

The `config.yaml` in the project root directory configures global parameters. Use the `--config` global option to specify the path:

```bash
python -m referral_anomaly_detector --config config.yaml detect
```

### Configuration Options

#### normalization — Institution Code Standardization

Handles inconsistency between HIS codes and health commission unified codes.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `chars_to_remove` | list | `[" ", "　", "-", "_"]` | Characters to remove (regex) |
| `char_replacements` | dict | `{"省":"", "市":"", "县":"", "区":""}` | Character replacement mapping |
| `case_insensitive` | bool | `true` | Whether to ignore case |

#### bypass — Bypass Anomaly Detection

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `max_level_gap` | int | `1` | Referrals crossing more than N levels are treated as bypass (1 = crossing 2 levels, e.g., Provincial → County) |

#### blockage — Blockage Anomaly Detection

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `expected_outdegree_ratio` | float | `0.3` | Expected ratio of out-degree to in-degree |
| `blockage_threshold` | float | `0.5` | Proportion below expected out-degree to consider as blockage (0.0~1.0) |

#### blackhole — Blackhole Anomaly Detection

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `time_window_days` | int | `30` | Days after patient transfer with no downstream record considered "missing" |
| `min_cycle_length` | int | `2` | Number of institutions in a cycle path to trigger warning |

#### pingpong — Pingpong Anomaly Detection

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `time_window_days` | int | `30` | Time window (days) |
| `frequency_threshold` | int | `3` | Number of times same patient bounces between two institutions to trigger alert |

#### graph — Graph Analysis Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `pagerank_damping_factor` | float | `0.85` | PageRank damping factor |
| `pagerank_max_iter` | int | `100` | PageRank maximum iterations |
| `pagerank_tol` | float | `1.0e-6` | PageRank convergence threshold |

## Data Format

### institutions.csv

| id | name | level | code |
|----|------|-------|------|
| 1 | Provincial People's Hospital | Provincial | PROV001 |

- `id`: Unique institution identifier
- `name`: Institution name
- `level`: Institution level (Provincial/Municipal/County/Primary)
- `code`: Institution code (supports mixed format, auto-standardized)

### referrals.csv

| patient_id | date | source_id | target_id | direction |
|------------|------|-----------|-----------|-----------|
| P001 | 2024-01-15 | 1 | 2 | Up-referral |

- `patient_id`: Patient ID
- `date`: Referral date
- `source_id`: Transfer-out institution ID
- `target_id`: Transfer-in institution ID
- `direction`: Referral direction (Up-referral/Down-referral)

## Four Anomaly Types Explained

### Bypass Anomaly

**Detection Logic**: When a patient transfers out from Institution A, they bypass intermediate levels and refer directly to institutions outside the agreed scope.

**Decision Rules**: Triggered when the level gap between transfer-out and transfer-in institutions exceeds `bypass.max_level_gap + 1`.
For example: With `max_level_gap=1` (default), Provincial → County direct referral is considered bypass (skipping Municipal).

**Typical Scenarios**:
- Patient should have visited a Municipal hospital first but jumps directly to Provincial
- Should go through County-level primary institution per agreement, but goes directly to Provincial

**Output Fields**: `patient_id`, `source_id`, `target_id`, `level_gap`

---

### Blockage Anomaly

**Detection Logic**: Institution's in-degree (number of transfer-ins received) is normal, but out-degree (number of downward transfers) is significantly low.

**Decision Rules**:
1. Calculate expected out-degree = `in-degree × expected_outdegree_ratio` (default 0.3)
2. If actual out-degree < `expected_out-degree × (1 - blockage_threshold)`, classify as blockage

**Typical Scenarios**:
- Tertiary hospitals receive many upward referrals from lower institutions but never refer downward
- County hospitals intercept patients, obstructing tiered diagnosis and treatment flow

**Output Fields**: `institution_id`, `in_degree`, `out_degree`, `expected_outdegree`, `blockage_score`

---

### Blackhole Anomaly

**Detection Logic**: Patient transfers out from Institution A, but within the time window neither continues downward referral nor returns to the original institution.

**Decision Rules**:
1. Use `networkx.simple_cycles` to detect cycle paths between institutions
2. Combine with patient-level granularity, filter non-real blackholes from normal return transfers using time window (default 30 days)
3. Exclude normal multi-institution transfer sequences within time window

**Typical Scenarios**:
- Patient's referral record breaks off at some institution (data loss)
- Institution receives patient but makes no subsequent referral records

**Output Fields**: `patient_id`, `institution_id`, `cycle_nodes`, `days_since_transfer`

---

### Pingpong Anomaly

**Detection Logic**: Same patient repeatedly transfers between two institutions within the time window.

**Decision Rules**:
1. Group referral records by `patient_id`
2. Detect A→B→A→B alternating pattern within time window (default 30 days)
3. Triggered when alternation count ≥ `frequency_threshold` (default 3)

**Typical Scenarios**:
- Patient来回折腾于两家医院，浪费医疗资源
- May involve medical brokers, medical insurance fraud, or other violations

**Output Fields**: `patient_id`, `institution_a_id`, `institution_b_id`, `alternation_count`, `time_window_days`