# parser.py
# Parser for JMOF auction data - Append-only to master CSV

import logging
import os
from datetime import datetime
import pandas as pd
import config

# Setup logging
logger = logging.getLogger(__name__)


class JMOFParser:
    """Parses JMOF auction data and appends to master CSV (cumulative)"""

    def __init__(self):
        self.debug = config.DEBUG_MODE
        self.logger = logger

    def parse_date(self, date_str):
        """
        Parse date string from various formats to datetime object.

        Returns datetime object or None if parsing fails.
        """

        if not date_str:
            return None

        date_str = date_str.strip()

        for date_format in config.INPUT_DATE_FORMATS:
            try:
                dt = datetime.strptime(date_str, date_format)
                return dt
            except ValueError:
                continue

        self.logger.warning(f"Could not parse date: {date_str}")
        return None

    def format_date_for_output(self, date_obj):
        """Format datetime object to output format without leading zeros"""
        if not date_obj:
            return ''
        # Format as M/D/YYYY without leading zeros
        month = date_obj.month
        day = date_obj.day
        year = date_obj.year
        return f"{month}/{day}/{year}"

    def load_master_data(self):
        """
        Load master data file.

        Returns:
            pandas DataFrame or None if error
        """

        if not os.path.exists(config.MASTER_DATA_FILE):
            self.logger.error(f"Master data file not found: {config.MASTER_DATA_FILE}")
            return None

        try:
            # Read CSV file
            df = pd.read_csv(config.MASTER_DATA_FILE)

            # Remove any completely empty rows
            df = df.dropna(how='all')

            self.logger.info(f"Loaded master data: {len(df)} rows")
            return df

        except Exception as e:
            self.logger.error(f"Error loading master data: {e}")
            return None

    def save_master_data(self, df):
        """
        Save updated master data file.

        Args:
            df: pandas DataFrame to save
        """

        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(config.MASTER_DATA_FILE), exist_ok=True)

            # Remove any completely empty rows before saving
            df = df.dropna(how='all')

            # Save to CSV
            df.to_csv(config.MASTER_DATA_FILE, index=False)

            self.logger.info(f"Saved master data: {len(df)} rows")

        except Exception as e:
            self.logger.error(f"Error saving master data: {e}")

    def get_latest_auction_date_in_master(self, master_df):
        """
        Get the latest auction date from master data.

        Args:
            master_df: Master DataFrame

        Returns:
            datetime object or None
        """

        if master_df is None or len(master_df) == 0:
            return None

        try:
            # Parse all auction dates
            dates = []
            for date_str in master_df['Auction Date']:
                date_obj = self.parse_date(str(date_str))
                if date_obj:
                    dates.append(date_obj)

            if dates:
                latest_date = max(dates)
                self.logger.info(f"Latest auction date in master: {latest_date.strftime(config.DATE_FORMAT_OUTPUT)}")
                return latest_date
            else:
                return None

        except Exception as e:
            self.logger.error(f"Error getting latest auction date: {e}")
            return None

    def check_if_auction_exists(self, master_df, issue, auction_date):
        """
        Check if an auction already exists in master data.

        Args:
            master_df: Master DataFrame
            issue: Issue string
            auction_date: Auction date string

        Returns:
            bool: True if exists, False otherwise
        """

        if master_df is None or len(master_df) == 0:
            return False

        try:
            # Check for matching Issue and Auction Date
            matches = master_df[
                (master_df['Issue'] == issue) &
                (master_df['Auction Date'] == auction_date)
            ]

            return len(matches) > 0

        except Exception as e:
            self.logger.warning(f"Error checking auction existence: {e}")
            return False

    def clean_value(self, value):
        """
        Clean scraped values - remove % signs, trim whitespace.

        Args:
            value: Value to clean

        Returns:
            Cleaned value
        """
        if not value or value == '-':
            return ''

        # Convert to string
        value = str(value).strip()

        # Remove percentage signs
        value = value.replace('%', '')

        return value

    def map_scraped_data_to_output(self, scraped_data):
        """
        Map scraped data to output column structure using dynamic header mapping.

        Args:
            scraped_data: Dict with scraped auction data

        Returns:
            dict: Mapped data ready for DataFrame
        """

        mapped = {}

        # Column 1: Issue (from scraper)
        mapped['Issue'] = scraped_data.get('Issue', '')

        # Column 2: Security (extracted from Issue)
        mapped['Security'] = scraped_data.get('Security_Extracted', '')

        # Map rest of columns from detail table using dynamic mapping
        for output_col in config.OUTPUT_COLUMNS[2:]:  # Skip first 2 (Issue, Security)
            # Find corresponding scraped field by checking all scraped headers
            scraped_value = None

            # Try to find a matching header in scraped data
            for scraped_header, scraped_val in scraped_data.items():
                # Use dynamic mapping function
                mapped_output_col = config.map_header_to_output_column(scraped_header)

                if mapped_output_col == output_col:
                    scraped_value = scraped_val
                    self.logger.info(f"✓ Mapped '{scraped_header}' -> '{output_col}': {scraped_value}")
                    break

            # Clean the value (remove %, trim, etc.)
            scraped_value = self.clean_value(scraped_value)

            # Special handling for dates - format them
            if 'Date' in output_col and scraped_value:
                date_obj = self.parse_date(scraped_value)
                if date_obj:
                    scraped_value = self.format_date_for_output(date_obj)

            # Special handling for Issue Number - convert to int if possible
            if output_col == 'Issue Number' and scraped_value:
                try:
                    scraped_value = int(float(scraped_value))
                except (ValueError, TypeError):
                    pass

            mapped[output_col] = scraped_value if scraped_value is not None else ''

        return mapped

    def parse_and_append(self, scraped_results):
        """
        Main method: Parse scraped data and append new rows to master.

        Args:
            scraped_results: List of dicts with scraped auction data

        Returns:
            Updated DataFrame or None
        """

        if not scraped_results:
            self.logger.warning("No scraped results to parse")
            return None

        self.logger.info(f"\n{'='*70}")
        self.logger.info(f"PARSING AND APPENDING DATA")
        self.logger.info(f"{'='*70}")

        # Load master data
        master_df = self.load_master_data()

        if master_df is None:
            return None

        # Track new rows
        new_rows = []
        skipped_count = 0

        for scraped_data in scraped_results:
            issue = scraped_data.get('Issue', '')
            auction_date_raw = scraped_data.get('Auction Date', '')

            # Parse and format auction date
            auction_date_obj = self.parse_date(auction_date_raw)
            if auction_date_obj:
                auction_date_formatted = self.format_date_for_output(auction_date_obj)
            else:
                auction_date_formatted = auction_date_raw

            # Check if this auction already exists in master
            if self.check_if_auction_exists(master_df, issue, auction_date_formatted):
                self.logger.info(f"Skipping duplicate: {issue} on {auction_date_formatted}")
                skipped_count += 1
                continue

            # Map scraped data to output structure
            mapped_data = self.map_scraped_data_to_output(scraped_data)

            new_rows.append(mapped_data)
            self.logger.info(f"Adding new row: {issue} on {auction_date_formatted}")

        if not new_rows:
            self.logger.info("No new rows to add (all duplicates)")
            self.logger.info(f"Skipped {skipped_count} duplicate entries")
            return master_df

        # Convert new rows to DataFrame
        new_df = pd.DataFrame(new_rows, columns=config.OUTPUT_COLUMNS)

        # Convert Issue Number to Int64 (nullable integer) to avoid .0 in output
        if 'Issue Number' in new_df.columns:
            new_df['Issue Number'] = pd.to_numeric(new_df['Issue Number'], errors='coerce').astype('Int64')

        # Append to master
        updated_df = pd.concat([master_df, new_df], ignore_index=True)

        # Ensure Issue Number column is Int64 in final dataframe
        if 'Issue Number' in updated_df.columns:
            updated_df['Issue Number'] = pd.to_numeric(updated_df['Issue Number'], errors='coerce').astype('Int64')

        self.logger.info(f"\n{'='*70}")
        self.logger.info(f"SUMMARY")
        self.logger.info(f"{'='*70}")
        self.logger.info(f"Previous rows: {len(master_df)}")
        self.logger.info(f"New rows added: {len(new_rows)}")
        self.logger.info(f"Skipped duplicates: {skipped_count}")
        self.logger.info(f"Total rows: {len(updated_df)}")
        self.logger.info(f"{'='*70}\n")

        # Save updated master
        self.save_master_data(updated_df)

        return updated_df


def main():
    """Test the parser"""
    from logger_setup import setup_logging

    setup_logging()

    parser = JMOFParser()

    # Test with mock data
    mock_results = [
        {
            'Issue': '40-year(18)',
            'Security_Extracted': '40-year',
            'Security': '40-Year',
            'Issue Number': '18',
            'Auction Date': '1/28/2026',
            'Issue Date': '1/29/2026',
            'Maturity Date': '3/20/2065',
            'Nominal Coupon': '3.1%',
            'Amounts of Competitive Bids (billion yen)': '1,103.3',
            'Amounts of Bids Accepted (billion yen)': '399.8',
            'Price at the Highest Accepted Yield (per 100 yen)': '87.27',
            'Highest Accepted Yield': '3.720%',
            'Allotment for Bids at the Highest Accepted Yield': '65.2073%',
            'Weighted Average Price (per 100 yen)': '',
            'Yield at the Average Price': '',
            'Amounts of Bids Accepted at the Non-price-competitive Auction Ⅱ for JGB Market Special Participants 　(billion yen)': '',
        }
    ]

    df = parser.parse_and_append(mock_results)

    if df is not None:
        print("\n[SUCCESS] Master data updated")
        print(f"Total rows: {len(df)}")
        print("\nLast 3 rows:")
        print(df.tail(3).to_string(index=False))
    else:
        print("\n[FAILED] Could not update master data")


if __name__ == '__main__':
    main()
