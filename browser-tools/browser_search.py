#!/usr/bin/env python3
"""Browser search script - search Google and optionally fetch content."""

import sys
from playwright.sync_api import sync_playwright, TimeoutError
from readability import Document
import html2text


def extract_results(page):
    """Extract search results from Google page."""
    return page.evaluate("""
        () => {
            const items = [];
            const searchResults = document.querySelectorAll("div.MjjYud");
            
            for (const result of searchResults) {
                const titleEl = result.querySelector("h3");
                const linkEl = result.querySelector("a");
                const snippetEl = result.querySelector("div.VwiC3b, div[data-sncf]");
                
                if (titleEl && linkEl && linkEl.href && !linkEl.href.startsWith("https://www.google.com")) {
                    items.push({
                        title: titleEl.textContent?.trim() || "",
                        link: linkEl.href,
                        snippet: snippetEl?.textContent?.trim() || "",
                    });
                }
            }
            return items;
        }
    """)


def html_to_markdown(html_content):
    """Convert HTML to markdown."""
    h = html2text.HTML2Text()
    h.body_width = 0
    h.ignore_links = False
    h.ignore_images = False
    return h.handle(html_content).strip()


def main():
    """Search Google and optionally fetch content."""
    args = sys.argv[1:]
    
    # Parse flags
    fetch_content = "--content" in args
    if fetch_content:
        args.remove("--content")
    
    num_results = 5
    if "-n" in args:
        n_index = args.index("-n")
        if n_index + 1 < len(args):
            try:
                num_results = int(args[n_index + 1])
                args.pop(n_index)  # Remove -n
                args.pop(n_index)  # Remove number
            except ValueError:
                pass
    
    if not args:
        print("Usage: browser-search <query> [-n <num>] [--content]")
        print("\nOptions:")
        print("  -n <num>    Number of results (default: 5)")
        print("  --content   Fetch readable content as markdown")
        print("\nExamples:")
        print('  browser-search "javascript async await"')
        print('  browser-search "rust programming" -n 10')
        print('  browser-search "climate change" -n 3 --content')
        sys.exit(1)
    
    query = " ".join(args)
    
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            pages = browser.contexts[0].pages
            
            if not pages:
                print("✗ No active tab found", file=sys.stderr)
                sys.exit(1)
            
            page = pages[-1]
            
            # Collect results
            results = []
            start = 0
            
            while len(results) < num_results:
                search_url = f"https://www.google.com/search?q={query}&start={start}"
                page.goto(search_url, wait_until="domcontentloaded")
                
                try:
                    page.wait_for_selector("div.MjjYud", timeout=5000)
                except TimeoutError:
                    pass
                
                page_results = extract_results(page)
                
                if not page_results:
                    break
                
                for r in page_results:
                    if len(results) >= num_results:
                        break
                    # Avoid duplicates
                    if not any(existing["link"] == r["link"] for existing in results):
                        results.append(r)
                
                start += 10
                if start >= 100:
                    break
            
            if not results:
                print("No results found")
                sys.exit(0)
            
            # Optionally fetch content
            if fetch_content:
                for result in results:
                    try:
                        page.goto(result["link"], wait_until="networkidle", timeout=10000)
                    except Exception:
                        pass
                    
                    try:
                        html = page.content()
                        doc = Document(html)
                        content_html = doc.summary()
                        
                        if content_html:
                            result["content"] = html_to_markdown(content_html)[:5000]
                        else:
                            result["content"] = "(Could not extract content)"
                    except Exception as e:
                        result["content"] = f"(Error fetching: {e})"
            
            # Output results
            for i, r in enumerate(results, 1):
                print(f"--- Result {i} ---")
                print(f"Title: {r['title']}")
                print(f"Link: {r['link']}")
                print(f"Snippet: {r['snippet']}")
                if "content" in r:
                    print(f"Content:\n{r['content']}")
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
