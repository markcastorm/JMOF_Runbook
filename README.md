# JMOF Runbook - Japanese Government Bonds Auction Data Collection

Automated data collection system for Japanese Government Bonds (JGBs) auction data from the Ministry of Finance Japan website.

## Overview

This runbook collects daily cumulative auction data for Japanese Government Bonds, including:
- Treasury Discount Bills (3-month, 6-month, 1-year)
- Government Bonds (2-year, 5-year, 10-year, 20-year, 30-year, 40-year)
- Climate Transition Bonds
- Inflation-Indexed Bonds

**Data Type**: Daily cumulative (append-only to master file)

## Architecture

The system uses the Vanguard runbook architecture with adaptations for 3-level web scraping:

```
orchestrator.py          # Main execution coordinator
├── config.py            # Configuration settings
├── logger_setup.py      # Logging configuration
├── scraper.py           # 3-level web scraper (Index → Monthly → Detail)
├── parser.py            # Data parser and master updater (append-only)
└── file_generator.py    # Output file generator
```

## 3-Level Scraping Process

### Level 1: Calendar Index
- URL: `https://www.mof.go.jp/english/policy/jgbs/auction/calendar/`
- Finds the year and month links
- Returns monthly calendar URL

### Level 2: Monthly Calendar
- URL: `https://www.mof.go.jp/english/policy/jgbs/auction/calendar/2601e.htm` (example)
- Finds auctions for target date
- **Filters out "Liquidity" entries**
- Returns auction result URLs

### Level 3: Auction Result Detail
- URL: `https://www.mof.go.jp/english/policy/jgbs/auction/calendar/eresul/eresul20260128.htm` (example)
- Extracts detailed auction data from table
- Returns structured data

## Key Features

- **Cumulative Data Tracking**: Appends new rows to master file without modifying existing data
- **Smart Duplicate Detection**: Checks master file to avoid duplicate entries
- **Security Extraction**: Automatically extracts security type (e.g., "3-month", "10-year") from Issue text
- **Timestamped Outputs**: Each run creates timestamped folder + latest folder
- **Flexible Targeting**: Scrape specific year/month/date or auto-detect latest

## Configuration

Edit `config.py` to customize:

```python
# Scraping target (None = auto-detect from master)
TARGET_YEAR = None   # e.g., 2026
TARGET_MONTH = None  # e.g., 1 for January
TARGET_DATE = None   # e.g., 28

# Browser settings
HEADLESS_MODE = True
DEBUG_MODE = True

# Output settings
USE_TIMESTAMPED_FOLDERS = True
```

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Ensure Chrome WebDriver is installed and in PATH

## Usage

### Basic Usage (Auto-detect latest data)
```bash
python orchestrator.py
```

### Manual Configuration
Edit `config.py` to set specific year/month/date, then run:
```bash
python orchestrator.py
```

## Output Structure

```
output/
├── 20260129_143022/                    # Timestamped run
│   ├── JMOF_DATA_20260129_143022.csv
│   └── JMOF_20260129_143022.zip
└── latest/                              # Always contains most recent
    ├── JMOF_DATA_20260129_143022.csv
    └── JMOF_20260129_143022.zip

Master/
└── Master_JGBH_JMOF DATA.csv           # Cumulative master file (updated)

logs/
└── 20260129_143022/
    └── jmof_20260129_143022.log
```

## Data Columns

The output CSV contains 16 columns matching the master file structure:

1. Issue
2. Security
3. Issue Number
4. Auction Date
5. Issue Date
6. Maturity Date
7. Nominal Coupon
8. Amounts of Competitive Bids (billion yen)
9. Amounts of Bids Accepted (billion yen)
10. Lowest Accepted Price (per 100 yen)
11. Yield at the Lowest Accepted Price
12. Allotment for Bids at the Lowest Accepted Price
13. Weighted Average Price (per 100 yen)
14. Yield at the Average Price
15. Amounts of Non-competitive Bids Tendered/Accepted (billion yen)
16. Amounts of Bids Accepted at the Non-price-competitive Auction for JGB Market Special Participants (billion yen)

## Important Notes

1. **Liquidity Auctions are SKIPPED** - Any auction with "Liquidity" in the Issue column is automatically filtered out
2. **Append-Only Design** - New data is only appended; existing master data is never modified
3. **Duplicate Detection** - Script checks for duplicates based on Issue + Auction Date
4. **Date Formats** - Output uses M/D/YYYY format to match master file

## Testing Individual Components

Test each component separately:

```bash
# Test scraper
python scraper.py

# Test parser
python parser.py

# Test file generator
python file_generator.py
```

## Troubleshooting

1. **No data scraped**: Check if auction results are published for target date
2. **Duplicate detection**: Verify master file contains correct dates
3. **Chrome driver issues**: Ensure ChromeDriver version matches Chrome browser
4. **Encoding issues**: All files use UTF-8 encoding

## Data Source

Ministry of Finance Japan - Auction Calendar
https://www.mof.go.jp/english/policy/jgbs/auction/calendar/
