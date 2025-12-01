#!/usr/bin/env python3
"""Browser eval script - execute JavaScript in the browser."""

import sys
import json
from playwright.sync_api import sync_playwright, TimeoutError


def main():
    """Evaluate JavaScript code in the browser."""
    if len(sys.argv) < 2:
        print("Usage: browser-eval 'code'")
        print("\nExamples:")
        print('  browser-eval "document.title"')
        print('  browser-eval "document.querySelectorAll(\'a\').length"')
        sys.exit(1)
    
    code = " ".join(sys.argv[1:])
    
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            pages = browser.contexts[0].pages
            
            if not pages:
                print("✗ No active tab found", file=sys.stderr)
                sys.exit(1)
            
            page = pages[-1]
            
            # Wrap code in async function to support await
            wrapped_code = f"""
            (async () => {{
                return ({code})
            }})()
            """
            
            result = page.evaluate(wrapped_code)
            
            # Format output
            if isinstance(result, list):
                for i, item in enumerate(result):
                    if i > 0:
                        print()
                    if isinstance(item, dict):
                        for key, value in item.items():
                            print(f"{key}: {value}")
                    else:
                        print(item)
            elif isinstance(result, dict):
                for key, value in result.items():
                    print(f"{key}: {value}")
            else:
                print(result)
            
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
