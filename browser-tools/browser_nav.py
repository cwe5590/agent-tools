#!/usr/bin/env python3
"""Browser navigation script."""

import sys
from playwright.sync_api import sync_playwright, TimeoutError


def main():
    """Navigate to a URL in the browser."""
    if len(sys.argv) < 2:
        print("Usage: browser-nav <url> [--new]")
        print("\nExamples:")
        print("  browser-nav https://example.com       # Navigate current tab")
        print("  browser-nav https://example.com --new # Open in new tab")
        sys.exit(1)
    
    url = sys.argv[1]
    new_tab = len(sys.argv) > 2 and sys.argv[2] == "--new"
    
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            
            if new_tab:
                page = browser.contexts[0].new_page()
                page.goto(url, wait_until="domcontentloaded")
                print(f"✓ Opened: {url}")
            else:
                pages = browser.contexts[0].pages
                if not pages:
                    print("✗ No active tab found", file=sys.stderr)
                    sys.exit(1)
                page = pages[-1]
                page.goto(url, wait_until="domcontentloaded")
                print(f"✓ Navigated to: {url}")
            
            browser.close()
    
    except TimeoutError:
        print("✗ Could not connect to browser: timeout", file=sys.stderr)
        print("  Run: browser-start", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"✗ Could not connect to browser: {e}", file=sys.stderr)
        print("  Run: browser-start", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
