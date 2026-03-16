# scraper.py
# Web scraper for JMOF - Japanese Government Bonds Auction Data
# 3-Level scraping: Index -> Monthly Calendar -> Auction Results

import time
import logging
import re
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from bs4 import BeautifulSoup
import config

# Setup logging
logger = logging.getLogger(__name__)


class JMOFScraper:
    """Scrapes auction data from JMOF website - 3-level navigation"""

    def __init__(self):
        self.driver = None
        self.logger = logger

    def setup_driver(self):
        """Initialize Chrome driver"""

        chrome_options = Options()

        if config.HEADLESS_MODE:
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--disable-gpu')

        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--window-size=1920,1080')
        chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')

        self.driver = webdriver.Chrome(options=chrome_options)
        self.driver.set_page_load_timeout(config.WAIT_TIMEOUT)

        self.logger.info("Chrome driver initialized")

    def navigate_to_page(self, url):
        """Navigate to a URL"""

        self.logger.info(f"Navigating to {url}")

        try:
            self.driver.get(url)
            time.sleep(config.PAGE_LOAD_DELAY)
            self.logger.info("Page loaded successfully")
            return True

        except Exception as e:
            self.logger.error(f"Error loading page: {e}")
            return False

    def get_page_html(self):
        """Get current page HTML"""
        return self.driver.page_source

    def scrape_calendar_index(self, target_year, target_month):
        """
        Level 1: Scrape calendar index to get monthly calendar URL.

        Args:
            target_year: Year to scrape (e.g., 2026)
            target_month: Month to scrape (1-12)

        Returns:
            str: URL to monthly calendar or None
        """

        self.logger.info(f"\n{'='*70}")
        self.logger.info(f"LEVEL 1: Calendar Index - Looking for {target_year}/{target_month:02d}")
        self.logger.info(f"{'='*70}")

        if not self.navigate_to_page(config.CALENDAR_INDEX_URL):
            return None

        try:
            html = self.get_page_html()
            soup = BeautifulSoup(html, 'html.parser')

            # Find year header matching target year
            year_headers = soup.find_all('h2', class_='decoC2')

            for year_header in year_headers:
                year_text = year_header.get_text(strip=True)

                if str(target_year) in year_text:
                    self.logger.info(f"Found year header: {year_text}")

                    # Find the table following this year header
                    year_table = year_header.find_next('table', class_='table5')

                    if not year_table:
                        self.logger.warning(f"No month table found for year {target_year}")
                        continue

                    # Find all month links in this table
                    month_row = year_table.find('tr', class_='month')

                    if not month_row:
                        self.logger.warning(f"No month row found for year {target_year}")
                        continue

                    # Get all td cells (months)
                    month_cells = month_row.find_all('td')

                    # Months are indexed 0-11 (Jan=0, Dec=11)
                    if target_month < 1 or target_month > 12:
                        self.logger.error(f"Invalid month: {target_month}")
                        return None

                    month_cell = month_cells[target_month - 1]  # -1 for 0-based indexing

                    # Find link in this cell
                    month_link = month_cell.find('a')

                    if month_link:
                        month_url = month_link.get('href')

                        # Handle relative URLs
                        if month_url.startswith('./'):
                            month_url = config.BASE_CALENDAR_URL + month_url[2:]
                        elif not month_url.startswith('http'):
                            month_url = config.BASE_CALENDAR_URL + month_url

                        self.logger.info(f"Found monthly calendar URL: {month_url}")
                        return month_url
                    else:
                        self.logger.warning(f"No link found for month {target_month} in year {target_year}")
                        self.logger.info(f"Month cell text: {month_cell.get_text(strip=True)}")
                        return None

            self.logger.error(f"Year {target_year} not found on calendar index")
            return None

        except Exception as e:
            self.logger.error(f"Error scraping calendar index: {e}")
            return None

    def scrape_monthly_calendar(self, month_url, target_date=None):
        """
        Level 2: Scrape monthly calendar to get auction result URLs.

        Args:
            month_url: URL to monthly calendar
            target_date: Specific date to scrape (e.g., 28 for Jan 28), or None for all

        Returns:
            list of dicts: [{'issue': '...', 'auction_date': '...', 'result_url': '...'}, ...]
        """

        self.logger.info(f"\n{'='*70}")
        self.logger.info(f"LEVEL 2: Monthly Calendar")
        self.logger.info(f"{'='*70}")

        if not self.navigate_to_page(month_url):
            return []

        try:
            html = self.get_page_html()
            soup = BeautifulSoup(html, 'html.parser')

            # Find main auction table
            main_table = soup.find('table', class_='table2a')

            if not main_table:
                self.logger.error("Main auction table not found")
                return []

            # Find all rows in tbody
            tbody = main_table.find('tbody')
            if not tbody:
                self.logger.error("Table tbody not found")
                return []

            rows = tbody.find_all('tr')
            self.logger.info(f"Found {len(rows)} rows in monthly calendar")

            auction_entries = []

            for row in rows:
                cells = row.find_all('td')

                if len(cells) < 4:
                    continue

                # Column 0: Auction Date
                auction_date_cell = cells[0]
                auction_date_text = auction_date_cell.get_text(strip=True)

                # Column 1: Issue
                issue_cell = cells[1]
                issue_text = issue_cell.get_text(strip=True)

                # Column 3: Auction Result (link)
                result_cell = cells[3]
                result_link = result_cell.find('a')

                # Filter: Skip if Issue contains "Liquidity"
                if any(keyword in issue_text for keyword in config.SKIP_KEYWORDS):
                    self.logger.debug(f"Skipping Liquidity entry: {issue_text}")
                    continue

                # Filter: Check if result link exists (skip if no results yet)
                if not result_link:
                    self.logger.debug(f"No result link yet for: {auction_date_text} - {issue_text}")
                    continue

                # Parse auction date
                # Format: "Jan. 28, 2026" or "Jan. 6, 2026"
                try:
                    # Extract date number from text (e.g., "Jan. 28, 2026" -> 28)
                    date_match = re.search(r'(\w+)\.\s+(\d+),\s+(\d+)', auction_date_text)
                    if date_match:
                        month_name = date_match.group(1)
                        day_num = int(date_match.group(2))
                        year_num = int(date_match.group(3))

                        # If target_date is specified, filter by day
                        if target_date is not None and day_num != target_date:
                            continue

                except Exception as e:
                    self.logger.warning(f"Could not parse auction date: {auction_date_text}")
                    continue

                # Get result URL
                result_url = result_link.get('href')

                # Handle relative URLs
                if result_url.startswith('../'):
                    result_url = config.BASE_CALENDAR_URL + result_url[3:]
                elif not result_url.startswith('http'):
                    result_url = config.BASE_CALENDAR_URL + result_url

                entry = {
                    'auction_date': auction_date_text,
                    'issue': issue_text,
                    'result_url': result_url
                }

                auction_entries.append(entry)
                self.logger.info(f"Found auction: {auction_date_text} - {issue_text}")

            self.logger.info(f"Total valid auction entries found: {len(auction_entries)}")
            return auction_entries

        except Exception as e:
            self.logger.error(f"Error scraping monthly calendar: {e}")
            return []

    def scrape_auction_result(self, result_url, issue_text):
        """
        Level 3: Scrape auction result detail page.

        Args:
            result_url: URL to auction result page
            issue_text: Issue text from calendar (to include in output)

        Returns:
            dict: Auction data or None
        """

        self.logger.info(f"\n{'='*70}")
        self.logger.info(f"LEVEL 3: Auction Result - {issue_text}")
        self.logger.info(f"{'='*70}")

        if not self.navigate_to_page(result_url):
            return None

        try:
            html = self.get_page_html()
            soup = BeautifulSoup(html, 'html.parser')

            # Find result table
            result_table = soup.find('table', border='1')

            if not result_table:
                self.logger.error("Result table not found")
                return None

            # Find headers
            headers = []
            header_row = result_table.find('tr')
            if header_row:
                header_cells = header_row.find_all('th')
                # Extract text and normalize spaces/newlines
                headers = [' '.join(cell.get_text().split()) for cell in header_cells]

            self.logger.debug(f"Table headers: {headers}")

            # Find data row (second row)
            data_rows = result_table.find_all('tr')
            if len(data_rows) < 2:
                self.logger.error("No data row found in result table")
                return None

            data_row = data_rows[1]  # Second row (first is headers)
            data_cells = data_row.find_all('td')

            if len(data_cells) != len(headers):
                self.logger.warning(f"Data cells ({len(data_cells)}) != headers ({len(headers)})")

            # Extract data into dict
            data = {}
            for i, header in enumerate(headers):
                if i < len(data_cells):
                    cell_value = data_cells[i].get_text(strip=True)
                    # Convert dash to empty string
                    if cell_value == '-' or cell_value == '—':
                        cell_value = ''
                    data[header] = cell_value
                else:
                    data[header] = ''

            # Add Issue from calendar
            data['Issue'] = issue_text

            # Extract Security from Issue
            security = config.extract_security(issue_text)
            data['Security_Extracted'] = security

            self.logger.info(f"Successfully scraped auction result")
            self.logger.debug(f"Data: {data}")

            return data

        except Exception as e:
            self.logger.error(f"Error scraping auction result: {e}")
            return None

    def scrape_all(self, target_year, target_month, target_date=None):
        """
        Main method to scrape all auction data.

        Args:
            target_year: Year to scrape
            target_month: Month to scrape (1-12)
            target_date: Specific date to scrape (or None for all in month)

        Returns:
            list of dicts: All scraped auction data
        """

        try:
            self.setup_driver()

            # Level 1: Get monthly calendar URL
            month_url = self.scrape_calendar_index(target_year, target_month)

            if not month_url:
                self.logger.error("Failed to get monthly calendar URL")
                return []

            # Level 2: Get auction entries from monthly calendar
            auction_entries = self.scrape_monthly_calendar(month_url, target_date)

            if not auction_entries:
                self.logger.warning("No auction entries found")
                return []

            # Level 3: Scrape each auction result
            results = []

            for entry in auction_entries:
                result_data = self.scrape_auction_result(
                    entry['result_url'],
                    entry['issue']
                )

                if result_data:
                    # Add auction date from calendar
                    result_data['Auction_Date_Calendar'] = entry['auction_date']
                    results.append(result_data)
                elif config.CONTINUE_ON_ERROR:
                    self.logger.warning(f"Skipping failed auction: {entry['issue']}")
                else:
                    self.logger.error(f"Failed to scrape auction: {entry['issue']}")
                    return []

            self.logger.info(f"\nSuccessfully scraped {len(results)} auction results")
            return results

        except Exception as e:
            self.logger.error(f"Error during scraping: {e}")
            return []

        finally:
            if self.driver:
                self.driver.quit()
                self.logger.info("Browser closed")


def main():
    """Test the scraper"""
    from logger_setup import setup_logging

    setup_logging()

    scraper = JMOFScraper()

    # Test: Scrape January 2026, date 28
    results = scraper.scrape_all(2026, 1, 28)

    if results:
        print("\n[SUCCESS] Data extracted")
        for result in results:
            print(f"\n{result.get('Issue')}:")
            print(f"  Security: {result.get('Security')}")
            print(f"  Issue Number: {result.get('Issue Number')}")
            print(f"  Auction Date: {result.get('Auction Date')}")
    else:
        print("\n[FAILED] Could not extract data")


if __name__ == '__main__':
    main()
