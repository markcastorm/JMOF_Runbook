# config.py
# JMOF - Japanese Government Bonds Auction Data Collection Configuration

import os
from datetime import datetime

# =============================================================================
# DATA SOURCE CONFIGURATION
# =============================================================================

# Base URL for auction calendar
BASE_CALENDAR_URL = 'https://www.mof.go.jp/english/policy/jgbs/auction/calendar/'

# Calendar index page
CALENDAR_INDEX_URL = BASE_CALENDAR_URL + 'index.htm'

# Month URL pattern: YYMM + 'e.htm' (e.g., 2601e.htm for January 2026)
def get_month_url(year, month):
    """Generate monthly calendar URL"""
    yy = str(year)[-2:]  # Last 2 digits of year
    mm = f"{month:02d}"  # Zero-padded month
    return f"{BASE_CALENDAR_URL}{yy}{mm}e.htm"

PROVIDER_NAME = 'Ministry of Finance Japan'
DATASET_NAME = 'JMOF'
COUNTRY = 'Japan'
CURRENCY = 'JPY'

# =============================================================================
# SCRAPING TARGET CONFIGURATION
# =============================================================================

# Set these to None for automatic date detection (scrape latest data based on master)
# Or set specific values to scrape specific year/month/date
TARGET_YEAR = 2026   # e.g., 2026 or None for current year
TARGET_MONTH = 1  # e.g., 1 for January or None for current month
TARGET_DATE = 9   # e.g., 28 or None for latest based on master

# =============================================================================
# TIMESTAMPED FOLDERS CONFIGURATION
# =============================================================================

# Generate timestamp for this run (format: YYYYMMDD_HHMMSS)
RUN_TIMESTAMP = datetime.now().strftime('%Y%m%d_%H%M%S')

# Use timestamped folders to avoid conflicts between runs
USE_TIMESTAMPED_FOLDERS = True

# =============================================================================
# CUMULATIVE DATA CONFIGURATION
# =============================================================================

# Master data file path (contains historical cumulative data)
MASTER_DATA_FILE = r'D:\Projects\SIMBA-RUNBOOKS\JMOF_Runbook\Master\Master_JGBH_JMOF DATA.csv'

# =============================================================================
# WEB SCRAPING SELECTORS
# =============================================================================

# Level 1: Calendar Index Page
SELECTORS_INDEX = {
    'year_header': 'h2.decoC2',  # Year headers (2026, 2025, etc.)
    'month_table': 'table.table5',  # Month tables
    'month_row': 'tr.month',  # Month row
    'month_links': 'a',  # Month links
}

# Level 2: Monthly Calendar Page
SELECTORS_MONTHLY = {
    'main_table': 'table.table2a',  # Main auction table
    'table_headers': 'thead th',  # Table headers
    'table_rows': 'tbody tr',  # Table rows
    'auction_date_cell': 'td:first-child',  # First column: Auction Date
    'issue_cell': 'td.sente',  # Issue column (has class "sente")
    'result_link': 'a',  # Link to auction result
}

# Level 3: Auction Result Detail Page
SELECTORS_DETAIL = {
    'result_table': 'table[border="1"]',  # Result table
    'table_headers': 'th',  # Table headers
    'table_rows': 'tr',  # Table rows (excluding header)
    'table_cells': 'td',  # Table cells
}

# =============================================================================
# FILTERING RULES
# =============================================================================

# Skip entries containing these keywords in the "Issue" column
SKIP_KEYWORDS = [
    'Liquidity',
    'liquidity',
]

# =============================================================================
# SECURITY EXTRACTION PATTERNS
# =============================================================================

# Patterns to extract Security from Issue
# Look for: X-month, X-year, etc.
import re

def extract_security(issue_text):
    """
    Extract security type from Issue text.

    Examples:
        "Treasury Discount Bills (3-month)(1353)" -> "3-month"
        "10-year(381)" -> "10-year"
        "5-year Japan Climate Transition Bonds(4)" -> "5-year"
        "40-year(18)" -> "40-year"
    """
    if not issue_text:
        return None

    # Pattern: digits followed by -month or -year (case insensitive)
    pattern = r'(\d+-(?:month|year))'
    match = re.search(pattern, issue_text, re.IGNORECASE)

    if match:
        return match.group(1)

    return None

# =============================================================================
# OUTPUT COLUMN STRUCTURE (EXACT ORDER - DO NOT CHANGE)
# =============================================================================

# Based on Master_JGBH_JMOF DATA.csv
# Column order is ABSOLUTE and must match exactly

OUTPUT_COLUMNS = [
    'Issue',
    'Security',
    'Issue Number',
    'Auction Date',
    'Issue Date',
    'Maturity Date',
    'Nominal Coupon',
    'Amounts of Competitive Bids (billion yen)',
    'Amounts of Bids Accepted (billion yen)',
    'Lowest Accepted Price (per 100 yen)',
    'Yield at the Lowest Accepted Price',
    'Allotment for Bids at the Lowest Accepted Price',
    'Weighted Average Price (per 100 yen)',
    'Yield at the Average Price',
    'Amounts of Non-competitive Bids Tendered/Accepted (billion yen)',
    'Amounts of Bids Accepted at the Non-price -competitive Auction for JGB Market Special Participants (billion yen)'
]

# Dynamic column mapping function
def map_header_to_output_column(header):
    """
    Intelligently map scraped header to output column name.

    Handles variations in header text across different security types.

    Args:
        header: Header text from scraped table

    Returns:
        str: Output column name or None if no mapping found
    """
    # Normalize: strip whitespace, normalize spaces, remove line breaks
    header_normalized = ' '.join(header.replace('\n', ' ').split())

    # Direct exact matches (most common case)
    exact_mappings = {
        'Security': 'Security',
        'Issue Number': 'Issue Number',
        'Auction Date': 'Auction Date',
        'Issue Date': 'Issue Date',
        'Maturity Date': 'Maturity Date',
        'Nominal Coupon': 'Nominal Coupon',
        'Amounts of Competitive Bids (billion yen)': 'Amounts of Competitive Bids (billion yen)',
        'Amounts of Bids Accepted (billion yen)': 'Amounts of Bids Accepted (billion yen)',
        'Weighted Average Price (per 100 yen)': 'Weighted Average Price (per 100 yen)',
        'Yield at the Average Price': 'Yield at the Average Price',
        # Exact match for Non-competitive Bids Tendered/Accepted (appears in some tables)
        'Amounts of Non-competitive Bids Tendered/Accepted (billion yen)': 'Amounts of Non-competitive Bids Tendered/Accepted (billion yen)',
    }

    if header_normalized in exact_mappings:
        return exact_mappings[header_normalized]

    # Pattern-based matching for varying headers

    # Lowest Accepted Price (per 100 yen)
    # Variants: "Price at the Highest Accepted Yield (per 100 yen)" or "Lowest Accepted Price (per 100 yen)"
    if (('Price at the Highest Accepted Yield' in header_normalized or
         'Lowest Accepted Price' in header_normalized) and
        '100 yen' in header_normalized):
        return 'Lowest Accepted Price (per 100 yen)'

    # Yield at the Lowest Accepted Price
    # Variants: "Highest Accepted Yield" or "Yield at the Lowest Accepted Price"
    if (('Yield' in header_normalized) and
        ('Lowest Accepted Price' in header_normalized or
         header_normalized == 'Highest Accepted Yield')):
        return 'Yield at the Lowest Accepted Price'

    # Allotment for Bids at the Lowest Accepted Price
    # Variants: "Allotment for Bids at the Highest Accepted Yield" or "Allotment for Bids at the Lowest Accepted Price"
    if ('Allotment' in header_normalized and
        ('Lowest Accepted Price' in header_normalized or
         'Highest Accepted Yield' in header_normalized)):
        return 'Allotment for Bids at the Lowest Accepted Price'

    # Auction Ⅰ → Column 16 (Amounts of Bids Accepted at the Non-price -competitive Auction for JGB Market Special Participants)
    # Matches any variant with "Auction Ⅰ" or "Auction I"
    # Examples:
    #   "Amounts of Bids Accepted at the Non-price -competitive Auction Ⅰ for JGB Market Special Participants (billion yen)"
    #   "Amounts of Non- price -competitive Auction Ⅰ for JGB Market Special Participants (billion yen)"
    if (('Auction' in header_normalized and 'Ⅰ' in header) or
        ('Auction I for JGB' in header_normalized and 'Ⅰ' in header)):
        if 'Non-price' in header_normalized or 'Non- price' in header_normalized:
            return 'Amounts of Bids Accepted at the Non-price -competitive Auction for JGB Market Special Participants (billion yen)'

    # Auction Ⅱ → Column 15 (Amounts of Non-competitive Bids Tendered/Accepted)
    # Matches any variant with "Auction Ⅱ" or "Auction II"
    # Examples:
    #   "Amounts of Bids Accepted at the Non-price -competitive Auction Ⅱ for JGB Market Special Participants (billion yen)"
    #   "Amounts of Bids Accepted at the Non-price-competitive Auction Ⅱ for JGB Market Special Participants (billion yen)"
    if (('Auction' in header_normalized and 'Ⅱ' in header) or
        ('Auction II for JGB' in header_normalized and 'Ⅱ' in header)):
        if 'Non-price' in header_normalized or 'Non- price' in header_normalized:
            return 'Amounts of Non-competitive Bids Tendered/Accepted (billion yen)'

    # No mapping found
    return None

# =============================================================================
# METADATA CONFIGURATION (NO META FILE FOR THIS PROJECT)
# =============================================================================

# Note: Based on instructions, we don't generate a separate META file
# Data structure is defined by the master CSV headers
GENERATE_META_FILE = False

# =============================================================================
# DATE FORMATS
# =============================================================================

# Input date formats (from website)
INPUT_DATE_FORMATS = [
    '%m/%d/%Y',      # 1/28/2026
    '%m-%d-%Y',      # 1-28-2026
    '%Y-%m-%d',      # 2026-01-28
    '%B %d, %Y',     # January 28, 2026
    '%b %d, %Y',     # Jan 28, 2026
    '%b. %d, %Y',    # Jan. 28, 2026
]

# Output date format (for master data file - matches existing format)
DATE_FORMAT_OUTPUT = '%m/%d/%Y'  # 1/28/2026

# Filename date format
FILENAME_DATE_FORMAT = '%Y%m%d'

# Log date format
LOG_DATE_FORMAT = '%Y-%m-%d %H:%M:%S'

# =============================================================================
# BROWSER CONFIGURATION
# =============================================================================

HEADLESS_MODE = True
DEBUG_MODE = True
WAIT_TIMEOUT = 20
PAGE_LOAD_DELAY = 3
SCROLL_DELAY = 1

# =============================================================================
# OUTPUT CONFIGURATION
# =============================================================================

# Base directories
BASE_OUTPUT_DIR = './output'
BASE_LOG_DIR = './logs'

# Apply timestamping if enabled
if USE_TIMESTAMPED_FOLDERS:
    OUTPUT_DIR = os.path.join(BASE_OUTPUT_DIR, RUN_TIMESTAMP)
    LOG_DIR = os.path.join(BASE_LOG_DIR, RUN_TIMESTAMP)
else:
    OUTPUT_DIR = BASE_OUTPUT_DIR
    LOG_DIR = BASE_LOG_DIR

# Latest folder (always contains most recent extraction)
LATEST_OUTPUT_DIR = os.path.join(BASE_OUTPUT_DIR, 'latest')

# Master data directory (where cumulative master file is stored)
MASTER_DATA_DIR = './Master'

# File naming patterns
DATA_FILE_PATTERN = 'JMOF_DATA_{timestamp}.csv'
ZIP_FILE_PATTERN = 'JMOF_{timestamp}.zip'

# Master file naming
MASTER_FILE_NAME = 'Master_JGBH_JMOF DATA.csv'

# Log file naming
LOG_FILE_PATTERN = 'jmof_{timestamp}.log'

# =============================================================================
# LOGGING CONFIGURATION
# =============================================================================

# Log levels: DEBUG, INFO, WARNING, ERROR, CRITICAL
LOG_LEVEL = 'DEBUG' if DEBUG_MODE else 'INFO'

# Log format
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

# Console output
LOG_TO_CONSOLE = True
LOG_TO_FILE = True

# =============================================================================
# VALIDATION SETTINGS
# =============================================================================

# Validate auction dates
MIN_AUCTION_YEAR = 2020  # Reasonable minimum year
MAX_AUCTION_YEAR = 2030  # Reasonable maximum year

# =============================================================================
# ERROR HANDLING
# =============================================================================

# Continue processing even if some auctions fail
CONTINUE_ON_ERROR = True

# Maximum retries for page load failures
MAX_RETRIES = 3
RETRY_DELAY = 5.0  # Seconds between retries
