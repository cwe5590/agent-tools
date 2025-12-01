#!/usr/bin/env python3
"""Browser screenshot script."""

import sys
import tempfile
from datetime import datetime
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError


def main():
    """Take a screenshot of the current page."""
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            pages = browser.contexts[0].pages
            
            if not pages:
                print("✗ No active tab found", file=sys.stderr)
                sys.exit(1)
            
            page = pages[-1]
            
            # Generate filename with timestamp
            timestamp = datetime.now().isoformat().replace(":", "-").replace(".", "-")
            filename = f"screenshot-{timestamp}.png"
            filepath = Path(tempfile.gettempdir()) / filename
            
            # Take screenshot
            page.screenshot(path=str(filepath))
            
            print(filepath)
            
            browser.close()
    
    except TimeoutError:
        print("✗ Could not connect to browser: timeout", file=sys.stderr)
        print("  Run: browser-start", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"✗ Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
