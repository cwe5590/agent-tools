#!/usr/bin/env python3
"""Scrape version history from a Google Doc.

Connects to an existing Chrome with remote debugging on port 9222.
Start Chrome with: /Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome --remote-debugging-port=9222
Then navigate to the doc and login before running this script.
"""

import time
import json
import re
from playwright.sync_api import sync_playwright


def main():
    print("Connecting to Chrome on port 9222...")
    print("(Make sure Chrome is running with --remote-debugging-port=9222)")
    
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            context = browser.contexts[0]
            pages = context.pages
            
            # Find the Google Doc page (or Box page with Google editor)
            page = None
            docs_frame = None
            
            for pg in pages:
                # Direct Google Doc page
                if "docs.google.com/document" in pg.url and pg.url.startswith("https://docs.google.com"):
                    page = pg
                    break
                # Box page - look for the Google Docs iframe
                if "box.com" in pg.url:
                    page = pg
                    # Look through all frames for Google Docs
                    for frame in pg.frames:
                        if "docs.google.com/document" in frame.url:
                            docs_frame = frame
                            print(f"Found Google Docs iframe: {frame.url[:80]}...")
                            break
                    if docs_frame:
                        break
            
            if not page:
                print("\nNo Google Doc or Box page found. Available pages:")
                for i, pg in enumerate(pages):
                    print(f"  {i}: {pg.url[:80]}")
                print("\nPlease navigate to the Google Doc first.")
                return
            
            # Use the iframe if we found one, otherwise use the main page
            target = docs_frame if docs_frame else page
            print(f"Found page: {page.url[:60]}...")
            if docs_frame:
                print(f"Using Google Docs iframe")
            
            # Give the doc a moment to fully load
            time.sleep(2)
            
            # Open version history via File menu
            print("\nOpening version history...")
            
            try:
                # Click File menu in the target (iframe or page)
                target.click('div#docs-file-menu', timeout=5000)
                time.sleep(1)
                
                # Hover over Version history submenu
                target.hover('span:has-text("Version history")', timeout=3000)
                time.sleep(0.5)
                
                # Click "See version history"
                target.click('span:has-text("See version history")', timeout=3000)
                time.sleep(3)
                
                print("Version history panel should be open")
            except Exception as e:
                print(f"Menu navigation failed: {e}")
                print("Trying keyboard shortcut (Cmd+Alt+Shift+H)...")
                target.keyboard.press("Meta+Alt+Shift+KeyH")
                time.sleep(3)
            
            # Take screenshot of version history
            screenshot_path2 = "/tmp/gdoc_version_history.png"
            page.screenshot(path=screenshot_path2)
            print(f"Screenshot saved: {screenshot_path2}")
            
            print("\nExtracting version history entries...")
            
            # Extract version history from the right panel
            versions = target.evaluate('''() => {
                const results = [];
                
                // Look for the version history panel
                // It's typically in a right sidebar with version entries
                const allText = document.body.innerText;
                
                // Find version entries - they have dates and author names
                const versionPanel = document.querySelector('[class*="revision"], [class*="version-history"]');
                if (versionPanel) {
                    results.push({type: "panel", text: versionPanel.innerText});
                }
                
                // Try to find individual version items
                const items = document.querySelectorAll('[data-version-id], [class*="kix-revision"]');
                items.forEach((item, i) => {
                    if (i < 5) {
                        results.push({type: "item", index: i, text: item.innerText});
                    }
                });
                
                return results;
            }''')
            
            if versions and len(versions) > 0:
                print("\n=== Version History ===")
                for v in versions:
                    print(json.dumps(v, indent=2))
            else:
                # Fallback: extract all text and look for patterns
                print("\nLooking for version patterns in page text...")
                all_text = target.evaluate('() => document.body.innerText')
                lines = all_text.split('\n')
                
                # Find lines that look like version entries (dates, times, names)
                import re
                date_pattern = re.compile(r'(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d+')
                
                version_lines = []
                for i, line in enumerate(lines):
                    if date_pattern.search(line) or 'current version' in line.lower():
                        # Capture this line and a few surrounding lines
                        start = max(0, i-1)
                        end = min(len(lines), i+3)
                        version_lines.extend(lines[start:end])
                        version_lines.append("---")
                
                if version_lines:
                    print("\n=== Found Version Entries ===")
                    seen = set()
                    for line in version_lines:
                        if line.strip() and line not in seen:
                            print(line)
                            seen.add(line)
            
            # Keep the tab open for inspection
            print("\n✓ Done! Extracted version history.")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
