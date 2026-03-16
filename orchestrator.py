#!/usr/bin/env python3
# orchestrator.py
# Main orchestrator for JMOF - Japanese Government Bonds Auction Data Collection

import os
import sys
from datetime import datetime
import config
from logger_setup import setup_logging
from scraper import JMOFScraper
from parser import JMOFParser
from file_generator import JMOFFileGenerator
import logging

logger = logging.getLogger(__name__)


def print_banner():
    """Print a welcome banner"""
    print("\n" + "="*70)
    print(" JMOF - Japanese Government Bonds Auction Data Collection")
    print(" Ministry of Finance Japan - Cumulative Daily Data Tracking")
    print("="*70 + "\n")


def print_configuration():
    """Print current configuration"""
    print("Configuration:")
    print("-" * 70)
    print(f"  Target Year: {config.TARGET_YEAR if config.TARGET_YEAR else 'Current Year'}")
    print(f"  Target Month: {config.TARGET_MONTH if config.TARGET_MONTH else 'Current Month'}")
    print(f"  Target Date: {config.TARGET_DATE if config.TARGET_DATE else 'Latest from Master'}")
    print(f"  Output: {config.OUTPUT_DIR}")
    print(f"  Master Data: {config.MASTER_DATA_FILE}")
    print(f"  Timestamp: {config.RUN_TIMESTAMP}")
    print("-" * 70 + "\n")


def determine_scraping_target():
    """
    Determine what year/month/date to scrape based on config and master data.

    Returns:
        tuple: (year, month, date)
    """

    logger.info("Determining scraping target...")

    # Get current date
    today = datetime.now()

    # Year
    target_year = config.TARGET_YEAR if config.TARGET_YEAR else today.year

    # Month
    target_month = config.TARGET_MONTH if config.TARGET_MONTH else today.month

    # Date - more complex logic
    if config.TARGET_DATE:
        # Explicitly set in config
        target_date = config.TARGET_DATE
    else:
        # Auto-detect: Check latest date in master and scrape today
        parser = JMOFParser()
        master_df = parser.load_master_data()

        if master_df is not None and len(master_df) > 0:
            latest_date = parser.get_latest_auction_date_in_master(master_df)

            if latest_date:
                # If latest date is today or later, don't scrape
                if latest_date.date() >= today.date():
                    logger.info(f"Master is up to date (latest: {latest_date.strftime('%Y-%m-%d')})")
                    logger.info("No new data to scrape")
                    return None, None, None

        # Scrape today's date
        target_date = today.day

    logger.info(f"Target: {target_year}-{target_month:02d}-{target_date:02d}")

    return target_year, target_month, target_date


def main():
    """Main execution flow"""

    try:
        # Setup logging
        setup_logging()

        print_banner()
        print_configuration()

        # Step 1: Determine what to scrape
        print("STEP 1: Determining Scraping Target")
        print("="*70 + "\n")

        target_year, target_month, target_date = determine_scraping_target()

        if target_year is None:
            print("[INFO] No new data to scrape. Master is up to date.")
            logger.info("Execution complete - no scraping needed")
            return 0

        target_date_str = f"{target_date:02d}" if target_date else "ALL"
        print(f"[INFO] Target: {target_year}-{target_month:02d}-{target_date_str}\n")

        # Step 2: Scrape auction data
        print("\nSTEP 2: Scraping Auction Data from JMOF Website")
        print("="*70 + "\n")

        scraper = JMOFScraper()
        scraped_results = scraper.scrape_all(target_year, target_month, target_date)

        if not scraped_results:
            logger.error("Failed to scrape auction data")
            print("\n[ERROR] Failed to scrape auction data. Exiting.")
            sys.exit(1)

        print(f"\n[SUCCESS] Scraped data from {len(scraped_results)} auction(s)\n")

        # Display scraped data
        for result in scraped_results:
            print(f"  {result.get('Issue')}:")
            print(f"    Auction Date: {result.get('Auction Date')}")
            print(f"    Security: {result.get('Security_Extracted')}")

        logger.info(f"Successfully scraped {len(scraped_results)} auctions")

        # Step 3: Parse data and update master
        print("\nSTEP 3: Parsing Data and Updating Master (Append-Only)")
        print("="*70 + "\n")

        parser = JMOFParser()
        updated_master_df = parser.parse_and_append(scraped_results)

        if updated_master_df is None or len(updated_master_df) == 0:
            logger.error("No data was parsed or appended")
            print("\n[ERROR] No data was parsed or appended. Exiting.")
            sys.exit(1)

        print(f"[SUCCESS] Updated master data: {len(updated_master_df)} total rows")

        # Show last 3 rows
        print(f"\n  Latest 3 rows:")
        print(updated_master_df.tail(3)[['Issue', 'Security', 'Auction Date']].to_string(index=False))
        print()

        logger.info(f"Successfully updated master with {len(updated_master_df)} rows")

        # Step 4: Generate output files
        print("\nSTEP 4: Generating Output Files")
        print("="*70 + "\n")

        generator = JMOFFileGenerator()
        output_files = generator.generate_files(updated_master_df)

        if not output_files:
            logger.error("Failed to generate output files")
            print("\n[ERROR] Failed to generate output files. Exiting.")
            sys.exit(1)

        # Step 5: Summary
        print("\n" + "="*70)
        print(" EXECUTION COMPLETE")
        print("="*70 + "\n")

        print("Summary:")
        print(f"  Total records in master: {len(updated_master_df)}")
        print(f"  New auctions scraped: {len(scraped_results)}")
        print()

        print("Output files:")
        if output_files.get('data_file'):
            print(f"  DATA: {os.path.basename(output_files['data_file'])}")
        if output_files.get('zip_file'):
            print(f"  ZIP:  {os.path.basename(output_files['zip_file'])}")
        print()

        if output_files.get('data_file'):
            print(f"Output directory: {os.path.dirname(output_files['data_file'])}")
        print(f"Latest files: {config.LATEST_OUTPUT_DIR}")
        print(f"Master data: {config.MASTER_DATA_FILE}")
        print()

        print("="*70 + "\n")

        logger.info("Orchestrator completed successfully")

        return 0

    except KeyboardInterrupt:
        print("\n\n[INTERRUPTED] Process interrupted by user")
        logger.warning("Process interrupted by user")
        sys.exit(130)

    except Exception as e:
        print(f"\n[ERROR] An unexpected error occurred: {e}")
        logger.exception("Unexpected error in orchestrator")
        sys.exit(1)


if __name__ == '__main__':
    sys.exit(main())
