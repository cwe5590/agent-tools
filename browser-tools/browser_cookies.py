#!/usr/bin/env python3
"""Browser cookies script - display cookies from current page."""

import sys
from playwright.sync_api import sync_playwright, TimeoutError


def main():
    """Display cookies from the current page."""
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            pages = browser.contexts[0].pages
            
            if not pages:
                print("✗ No active tab found", file=sys.stderr)
                sys.exit(1)
            
            page = pages[-1]
            cookies = browser.contexts[0].cookies()
            
            for cookie in cookies:
                print(f"{cookie['name']}: {cookie['value']}")
                print(f"  domain: {cookie['domain']}")
                print(f"  path: {cookie['path']}")
                print(f"  httpOnly: {cookie.get('httpOnly', False)}")
                print(f"  secure: {cookie.get('secure', False)}")
                print()
            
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
