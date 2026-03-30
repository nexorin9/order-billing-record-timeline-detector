# Order-Billing-Medical Record Timeline Breakpoint Detector

Automatically aligns timelines across order systems, billing systems, and medical records to detect suspicious breakpoints such as "billing without orders" and "orders without execution records," generating HTML visualization reports to help hospitals self-check for inflated service volume risks.

## Project Overview

This tool addresses data alignment issues across three hospital information system subsystems: orders, billing, and medical records. Through timeline reconstruction and breakpoint detection algorithms, it automatically identifies potential data inconsistencies. Suitable for:

- Hospital IT department daily data quality monitoring
- Pre-reconciliation self-inspection for medical insurance billing
- Data compliance self-check before level assessment / unannounced inspections
- Department director daily operational management data verification

## Features

- **Multi-source data loading**: Supports CSV, Excel, and JSON formats for order, billing, and medical record data
- **Timeline reconstruction**: Rebuilds complete event timelines per patient (order → billing → medical record)
- **Breakpoint detection**: Supports 4 types of breakpoint detection:
  - Billing without corresponding order
  - Order without billing execution record
  - Order executed without medical record
  - Time sequence contradictions (e.g., billing time earlier than order time)
- **Visualization report**: Generates standalone HTML report with statistics cards, breakpoint distribution charts, patient timelines, and breakpoint detail tables (sortable and highlightable by priority)
- **LLM-assisted attribution**: Supports API key configuration for intelligent breakpoint cause analysis (optional)
- **CLI interface**: Single command to complete full-process analysis
- **Flexible configuration**: YAML configuration file and command-line parameter customization

## Tech Stack

- Python 3.10+
- pandas: Data processing
- openpyxl: Excel file support
- python-dateutil: Date/time parsing
- Jinja2: HTML report templating
- pytest: Unit testing

## Installation

```bash
# Clone the project
git clone <repo_url>
cd order-billing-record-timeline-detector

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt

# Install as executable package (optional)
pip install -e .
```

## Quick Start

### Prepare Data

Ensure you have three data files:

1. **Order records** (`orders_sample.csv`)
   - Required fields: `patient_id`, `order_id`, `order_time`, `item_name`, `item_code`, `status`, `department`
2. **Billing records** (`billing_sample.csv`)
   - Required fields: `patient_id`, `billing_id`, `billing_time`, `item_name`, `item_code`, `quantity`, `unit_price`, `order_id_ref`, `total_price`
3. **Medical records** (`medical_records_sample.csv`)
   - Required fields: `patient_id`, `record_id`, `record_time`, `record_type`, `content`, `author_department`

For detailed field descriptions, refer to the sample files in the `data/` directory.

### Run Analysis

```bash
# Run with sample data
python main.py \
  --orders data/orders_sample.csv \
  --billing data/billing_sample.csv \
  --records data/medical_records_sample.csv \
  --output output/report.html

# Specify hospital name
python main.py \
  --orders data/orders_sample.csv \
  --billing data/billing_sample.csv \
  --records data/medical_records_sample.csv \
  --output output/report.html \
  --hospital-name "XX Provincial People's Hospital"

# Enable LLM attribution (requires API Key configuration)
python main.py \
  --orders data/orders_sample.csv \
  --billing data/billing_sample.csv \
  --records data/medical_records_sample.csv \
  --output output/report.html \
  --llm-enable
```

### View Report

The report file `output/report.html` can be opened directly in a browser, containing:

- **Statistics summary cards**: Total patients, total events, total breakpoints, breakpoint type distribution
- **Breakpoint distribution chart**: Chart.js pie chart showing proportion of each breakpoint type
- **Patient timeline**: Visualization timeline for each patient with breakpoints
- **Breakpoint detail table**: Sortable and filterable breakpoint list with priority annotations

## Priority Explanation

Each breakpoint is assigned a priority score (0-100, higher score = higher priority) based on:

| Factor | Description |
|--------|-------------|
| Breakpoint type | Billing without order (40pts) > Time contradiction (35pts) > Order without execution (25pts) > No medical record (20pts) |
| Confidence | Confidence × 30 points |
| Amount involved | High amount (≥5000) +30pts, medium amount (≥1000) +20pts, low amount (>0) +10pts |

**Priority levels**:
- **Urgent (≥80)**: Red flag, requires immediate attention
- **High (60-80)**: Red flag, recommended to handle first
- **Medium (40-60)**: Orange flag
- **Low (<40)**: Blue flag

### Multi-format Export

The tool supports exporting reports in multiple formats:

```bash
# Export HTML report (default)
python main.py --orders data/orders_sample.csv --billing data/billing_sample.csv --records data/medical_records_sample.csv --output output/report.html --export-format html

# Export JSON format (structured data for subsequent processing)
python main.py --orders data/orders_sample.csv --billing data/billing_sample.csv --records data/medical_records_sample.csv --output output/report.html --export-format json

# Export Excel format (multiple sheets, including summary, breakpoint details, patient timelines)
python main.py --orders data/orders_sample.csv --billing data/billing_sample.csv --records data/medical_records_sample.csv --output output/report.html --export-format xlsx

# Export all formats (HTML + JSON + Excel)
python main.py --orders data/orders_sample.csv --billing data/billing_sample.csv --records data/medical_records_sample.csv --output output/report.html --export-format all
```

**Export format description**:

| Format | Description | Use case |
|--------|-------------|----------|
| `html` | Visualization report with statistics cards, pie charts, timelines, detail table | Manual review, presentation |
| `json` | Structured JSON data with complete report information | Data integration, programmatic processing, secondary analysis |
| `xlsx` | Multi-sheet Excel file with summary, breakpoint details, patient timelines | Data analysis, print archive |
| `all` | Exports all three formats above | Full backup, multi-party use |

## Configuration

### Configuration File

Copy `config.example.yaml` to `config.yaml` and modify the settings:

```yaml
# Column mapping (adjust based on actual data)
column_mapping:
  orders:
    patient_id: patient_id
    order_time: order_time
    # ...
  billing:
    # ...
  medical_records:
    # ...

# Breakpoint detection parameters
detection:
  confidence_threshold: 0.8

# Time formats
time_formats:
  - "%Y-%m-%d %H:%M:%S"
  - "%Y/%m/%d %H:%M"
  - "%Y-%m-%d"
```

### Command-line Arguments

| Argument | Description | Default |
|----------|-------------|---------|
| `--orders` | Order data file path | Required |
| `--billing` | Billing data file path | Required |
| `--records` | Medical record data file path | Required |
| `--output` | Output report path | Required |
| `--format` | Data file format | `csv` |
| `--hospital-name` | Hospital name (displayed in report) | `Default Hospital` |
| `--llm-enable` | Enable LLM attribution | `False` |
| `--config` | Configuration file path | `config.yaml` |
| `--verbose` | Output detailed logs | `False` |
| `--quiet` | Quiet mode (disable progress output) | `False` |

## Data Format

### CSV Format Example

**Order records (orders_sample.csv)**:
```csv
patient_id,order_id,order_time,item_name,item_code,status,department
P001,ORD001,2024-01-15 09:00:00,Complete Blood Count,85025,Executed,Laboratory
P001,ORD002,2024-01-15 10:00:00,CT Head Plain Scan,210300001,Executed,Radiology
```

**Billing records (billing_sample.csv)**:
```csv
patient_id,billing_id,billing_time,item_name,item_code,quantity,unit_price,order_id_ref,total_price
P001,BIL001,2024-01-15 09:15:00,Complete Blood Count,85025,1,25.00,ORD001,25.00
```

### JSON Format

Three JSON structures are supported:

**1. Combined format (recommended)**: All data in one JSON file

```json
{
  "orders": [
    {
      "patient_id": "P001",
      "order_id": "ORD001",
      "order_time": "2024-01-15 08:30:00",
      "order_type": "Examination",
      "item_name": "Complete Blood Count",
      "item_code": "LAB001",
      "status": "Executed",
      "department": "Laboratory",
      "doctor_id": "D001",
      "department_code": "DEPT_LAB"
    }
  ],
  "billing": [
    {
      "patient_id": "P001",
      "billing_id": "BIL001",
      "billing_time": "2024-01-15 08:45:00",
      "item_name": "Complete Blood Count",
      "item_code": "LAB001",
      "quantity": 1,
      "unit_price": 25.00,
      "total_price": 25.00,
      "order_id_ref": "ORD001",
      "department": "Laboratory",
      "operator_id": "OP001",
      "billing_type": "Examination"
    }
  ],
  "medical_records": [
    {
      "patient_id": "P001",
      "record_id": "REC001",
      "record_time": "2024-01-15 08:25:00",
      "record_type": "Admission Record",
      "content": "Patient admitted due to fever and cough for 3 days.",
      "author_department": "Internal Medicine",
      "author_id": "D001",
      "record_status": "Completed",
      "diagnosis": "Acute Upper Respiratory Infection"
    }
  ]
}
```

**2. List format**: Direct record list

```json
[
  {"patient_id": "P001", "order_id": "ORD001", "order_time": "2024-01-15 08:30:00", ...},
  {"patient_id": "P001", "order_id": "ORD002", "order_time": "2024-01-15 09:00:00", ...}
]
```

**3. Separate file format**: Independent JSON files for orders, billing, and medical records

```bash
# Using JSON files
python main.py \
  --orders data/orders.json \
  --billing data/billing.json \
  --records data/medical_records.json \
  --output output/report.html
```

For complete examples, refer to `data/example_input.json`.

## Disclaimer

This tool is for auxiliary reference only. Detection results require manual review and confirmation. Data quality issues in hospital information systems may involve various causes. This tool cannot replace professional data auditing services. Users bear their own risks and responsibilities when using this tool.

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
