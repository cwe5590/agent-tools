#!/usr/bin/env python3
"""Browser content script - extract readable content from a URL."""

import sys
from playwright.sync_api import sync_playwright, TimeoutError
from readability import Document
import html2text


def main():
    """Extract readable content from a URL as markdown."""
    if len(sys.argv) < 2:
        print("Usage: browser-content <url>")
        print("\nExtracts readable content from a URL as markdown.")
        print("\nExamples:")
        print("  browser-content https://example.com")
        print("  browser-content https://en.wikipedia.org/wiki/Rust_(programming_language)")
        sys.exit(1)
    
    url = sys.argv[1]
    
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            pages = browser.contexts[0].pages
            
            if not pages:
                print("✗ No active tab found", file=sys.stderr)
                sys.exit(1)
            
            page = pages[-1]
            
            # Navigate to URL with timeout
            try:
                page.goto(url, wait_until="networkidle", timeout=10000)
            except TimeoutError:
                pass  # Continue anyway
            
            # Get HTML content
            html = page.content()
            final_url = page.url
            
            # Extract readable content using Readability
            doc = Document(html)
            title = doc.title()
            content_html = doc.summary()
            
            # Convert to markdown
            h = html2text.HTML2Text()
            h.body_width = 0  # Don't wrap lines
            h.ignore_links = False
            h.ignore_images = False
            h.ignore_emphasis = False
            
            if content_html:
                content = h.handle(content_html).strip()
            else:
                # Fallback
                content = "(Could not extract content)"
            
            # Output
            print(f"URL: {final_url}")
            if title:
                print(f"Title: {title}")
            print()
            print(content)
            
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
