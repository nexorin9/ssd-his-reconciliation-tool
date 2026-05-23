# SSD-HIS Reconciliation Tool

SPD supply inbound and HIS billing cross-system batch number reconciliation tool, supporting fuzzy batch number matching, anomaly classification, and ledger export.

## Features

- **Dual-channel data parsing**: SPD inbound CSV + HIS billing CSV independently parsed
- **Fuzzy batch number matching**: Supports spec + time window dual inference fallback when batch number is missing
- **Anomaly classification DSL**: Four types — missing batch number / quantity mismatch / spec mismatch / time gap
- **Ledger persistence**: SQLite stores anomaly records, supports historical queries and export
- **CLI interaction**: Three main commands — reconcile / dashboard / ledger
- **Go API service**: RESTful interface for reconciliation trigger and dashboard queries

## Tech Stack

- Python 3.11+ (data parsing, rule engine, CLI)
- Go 1.21+ (fuzzy matching engine, REST API)
- SQLite (ledger persistence)
- Pydantic (data validation)
- rapidfuzz (string similarity)

## Installation

### Python Dependencies

```bash
pip install -r requirements.txt
```

### Go Dependencies

```bash
go mod download
```

### Build Go Service

```bash
go build -o ssd-reconciler ./src/api/
```

## Usage

### CLI Reconciliation

```bash
python -m src.cli reconcile --spd data/spd_sample.csv --his data/his_sample.csv
```

### Dashboard Query

```bash
python -m src.cli dashboard
```

### Ledger Export

```bash
python -m src.cli ledger --output anomalies.csv
```

### API Service

```bash
./ssd-reconciler
# POST http://127.0.0.1:8080/reconcile
# GET  http://127.0.0.1:8080/dashboard
# GET  http://127.0.0.1:8080/ledger
```

## Directory Structure

```
ssd-his-reconciliation-tool/
├── data/           # Sample CSV data
├── src/
│   ├── data/       # Data parsing module
│   ├── engine/     # Matching engine and anomaly classification
│   ├── output/     # Ledger generation and dashboard
│   └── api/        # Go REST API service
├── tests/          # Unit tests
├── .gitignore
├── requirements.txt
├── go.mod
└── README.md
```

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
