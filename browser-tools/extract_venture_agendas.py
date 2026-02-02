#!/usr/bin/env python3
"""Download venture team agenda files from Box and rename them with version and timestamp."""

import os
import re
import time
import datetime as dt
import subprocess
import glob
import argparse
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from seleniumbase import Driver


# Default download directory
DEFAULT_DOWNLOAD_DIR = '/Users/chris/Downloads/venture_agendas'
# Chrome profile downloads to this staging directory
CHROME_DOWNLOAD_DIR = '/Users/chris/Repositories/agent-tools/browser-tools/downloaded_files'


def get_low_water_mark(download_directory: str) -> str | None:
    """
    Scan the download directory to find the highest version number already downloaded.
    Returns the version string (e.g., 'v1818') or None if no files found.
    """
    pattern = os.path.join(download_directory, "venture_agenda_v*.docx")
    files = glob.glob(pattern)
    
    if not files:
        return None
    
    # Extract version numbers from filenames
    version_pattern = re.compile(r'venture_agenda_v(\d+)_')
    versions = []
    
    for f in files:
        basename = os.path.basename(f)
        match = version_pattern.match(basename)
        if match:
            versions.append(int(match.group(1)))
    
    if not versions:
        return None
    
    highest = max(versions)
    return f"v{highest}"


def get_driver(proxy: str = None):
    """Initialize and return a Selenium WebDriver with user's Chrome profile."""
    # Copy Chrome profile to a temp location (Chrome can't share profiles)
    source_profile = os.path.expanduser("~/Library/Application Support/Google/Chrome")
    temp_profile = os.path.expanduser("~/.cache/scraping_profile")
    
    print(f"Copying Chrome profile from {source_profile} to {temp_profile}...")
    os.makedirs(temp_profile, exist_ok=True)
    
    # Use rsync to copy profile (preserves structure, faster for updates)
    result = subprocess.run(
        ["rsync", "-a", "--delete", f"{source_profile}/", f"{temp_profile}/"],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"Warning: rsync failed: {result.stderr}")
    
    print(f"Profile copied. Starting driver...")
    
    driver = Driver(
        uc=True,
        headless=False,
        proxy=proxy,
        user_data_dir=temp_profile,
        extension_dir=None,
    )
    
    # Validate driver is working
    print(f"Driver initialized. Current URL: {driver.current_url}")
    return driver


def download_venture_team_agendas(driver, download_directory: str, low_water_mark: str):
    """Download venture team agenda files and rename them with version and timestamp.
    
    Files are downloaded to Chrome's configured directory (CHROME_DOWNLOAD_DIR) and then
    moved to the target download_directory.
    """
    venture_team_agenda_url = 'https://norwest.app.box.com/file/1529320115501?sb=/activity/versions'
    print(f"Navigating to: {venture_team_agenda_url}")
    driver.get(venture_team_agenda_url)
    print(f"After navigation, current URL: {driver.current_url}")
    
    # Check if we got redirected to login
    time.sleep(3)
    current_url = driver.current_url
    if 'okta' in current_url.lower() or 'login' in current_url.lower():
        print("\n" + "="*60)
        print("LOGIN REQUIRED: Please complete the Okta/Box login in the browser.")
        print("Navigate to the version history page and wait for it to load.")
        print("Press Enter here once you can see the version history sidebar...")
        print("="*60)
        input()
        # Don't re-navigate - user has already loaded the page
    
    print(f"Current URL: {driver.current_url}")
    print(f"Page title: {driver.title}")
    print(f"Will download versions above: {low_water_mark}")

    try:
        version_items = WebDriverWait(driver, 15).until(
            EC.presence_of_all_elements_located((By.XPATH, ".//button[contains(@class, 'VersionsItemActions-toggle')]"))
        )
        metadatas = WebDriverWait(driver, 5).until(
            EC.presence_of_all_elements_located((By.XPATH, "//div[contains(@class, 'bcs-VersionsItem-details')]"))
        )
        versions = WebDriverWait(driver, 5).until(
            EC.presence_of_all_elements_located((By.XPATH, "//div[contains(@class, 'bcs-VersionsItem-badge')]"))
        )

        print(f"Found {len(versions)} versions loaded on page")
        
        # Build list of items and find the low water mark index
        all_items = list(zip(version_items, metadatas, versions))
        
        # Extract low water mark version number for comparison
        lwm_num = int(low_water_mark.replace('v', ''))
        
        # Find the index of the low water mark, or filter by version number
        lwm_index = None
        for i, (_, _, version) in enumerate(all_items):
            if version.text.lower() == low_water_mark:
                lwm_index = i
                break
        
        if lwm_index is not None:
            # Low water mark found on page - take everything above it
            items_to_download = all_items[:lwm_index]
            print(f"Found low water mark ({low_water_mark}) at index {lwm_index}")
        else:
            # Low water mark not on page - filter by version number
            # Only download versions higher than the low water mark
            items_to_download = []
            for item in all_items:
                version_text = item[2].text.lower()
                try:
                    version_num = int(version_text.replace('v', ''))
                    if version_num > lwm_num:
                        items_to_download.append(item)
                except ValueError:
                    continue
            print(f"Low water mark ({low_water_mark}) not found on page - filtering by version number")
        
        # Reverse to start from closest to low water mark, work up to newest
        items_to_download.reverse()
        
        print(f"Will download {len(items_to_download)} versions (from oldest to newest)")

        now = dt.datetime.now()
        current_year = now.year
        downloaded_count = 0
        
        for menu_button, metadata, version in items_to_download:
            version_text = version.text.lower()  # Normalize to lowercase
                
            date_str = metadata.text.split('\n')[-2]

            date_format = '%Y %b %d at %I:%M %p'
            if "Today" in date_str:
                full_date_str = f"{current_year} {date_str.replace('Today', now.strftime('%b %d'))}"
            elif "Yesterday" in date_str:
                full_date_str = f"{current_year} {date_str.replace('Yesterday', (now - dt.timedelta(days=1)).strftime('%b %d'))}"
            elif "," in date_str:
                # Year included
                date_format = '%b %d, %Y at %I:%M %p'
                full_date_str = date_str
            else:
                full_date_str = f"{current_year} {date_str}"

            date_time_obj = dt.datetime.strptime(full_date_str, date_format)

            menu_button.click()

            download_button = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, "//li[@role='menuitem' and contains(@class, 'bcs-VersionsItemAction')]//span[text()='Download']"))
            )
            download_button.click()

            # Wait for download with retries
            max_retries = 10
            retry_delay = 1  # seconds
            latest_file = None
            
            for attempt in range(max_retries):
                time.sleep(retry_delay)
                
                # Find the most recently downloaded file in Chrome's download dir
                pattern = os.path.join(CHROME_DOWNLOAD_DIR, "Norwest Venture Team Agenda_gdoc*.docx")
                matching_files = glob.glob(pattern)
                
                if matching_files:
                    candidate = max(matching_files, key=os.path.getmtime)
                    # Check if file was modified recently (within last 30 seconds)
                    if time.time() - os.path.getmtime(candidate) < 30:
                        latest_file = candidate
                        break
                
                if attempt < max_retries - 1:
                    print(f"  Waiting for download... ({attempt + 1}/{max_retries})")
            
            if latest_file:
                new_filename = f"venture_agenda_{version_text}_{date_time_obj.strftime('%Y%m%d_%H%M%S')}.docx"
                new_filepath = os.path.join(download_directory, new_filename)
                # Move from Chrome download dir to target directory
                os.rename(latest_file, new_filepath)
                downloaded_count += 1
                print(f"[{downloaded_count}] Downloaded: {new_filename}")
            else:
                print(f"Warning: Could not find downloaded file for {version_text} after {max_retries} retries")

        print(f"\nTotal downloaded: {downloaded_count} files")

    except Exception as e:
        import traceback
        print(f"An error occurred while downloading agendas: {e}")
        traceback.print_exc()


def main():
    parser = argparse.ArgumentParser(description='Download venture team agendas from Box')
    parser.add_argument('--low-water-mark', '-l', type=str, default=None,
                        help='Version to stop at (e.g., v1818). If not specified, auto-detects from existing files.')
    parser.add_argument('--download-dir', '-d', type=str, default=DEFAULT_DOWNLOAD_DIR,
                        help=f'Download directory (default: {DEFAULT_DOWNLOAD_DIR})')
    args = parser.parse_args()
    
    download_directory = args.download_dir
    os.makedirs(download_directory, exist_ok=True)
    
    # Determine low water mark
    if args.low_water_mark:
        low_water_mark = args.low_water_mark.lower()
        print(f"Using specified low water mark: {low_water_mark}")
    else:
        low_water_mark = get_low_water_mark(download_directory)
        if low_water_mark:
            print(f"Auto-detected low water mark from existing files: {low_water_mark}")
        else:
            print("No existing files found. Will download all available versions.")
            low_water_mark = "v0"  # Will never match, so download everything

    # Make sure Chrome is not already running (can't share profile)
    print("Closing any running Chrome instances...")
    subprocess.run(["killall", "Google Chrome"], capture_output=True)
    time.sleep(2)

    # Start the WebDriver
    print("Starting WebDriver...")
    driver = get_driver()

    try:
        # Download the agendas
        print(f"Downloading agendas (stopping at {low_water_mark})...")
        download_venture_team_agendas(driver, download_directory, low_water_mark)
        print("Done!")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        # Keep Chrome open for debugging
        print("\nChrome left open for inspection. Press Enter to close it...")
        input()
        driver.quit()


if __name__ == "__main__":
    main()
