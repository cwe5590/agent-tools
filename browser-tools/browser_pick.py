#!/usr/bin/env python3
"""Browser pick script - interactive element selector."""

import sys
from playwright.sync_api import sync_playwright, TimeoutError


PICK_SCRIPT = """
if (!window.pick) {
    window.pick = async (message) => {
        if (!message) {
            throw new Error("pick() requires a message parameter");
        }
        return new Promise((resolve) => {
            const selections = [];
            const selectedElements = new Set();

            const overlay = document.createElement("div");
            overlay.style.cssText =
                "position:fixed;top:0;left:0;width:100%;height:100%;z-index:2147483647;pointer-events:none";

            const highlight = document.createElement("div");
            highlight.style.cssText =
                "position:absolute;border:2px solid #3b82f6;background:rgba(59,130,246,0.1);transition:all 0.1s";
            overlay.appendChild(highlight);

            const banner = document.createElement("div");
            banner.style.cssText =
                "position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:#1f2937;color:white;padding:12px 24px;border-radius:8px;font:14px sans-serif;box-shadow:0 4px 12px rgba(0,0,0,0.3);pointer-events:auto;z-index:2147483647";

            const updateBanner = () => {
                banner.textContent = `${message} (${selections.length} selected, Cmd/Ctrl+click to add, Enter to finish, ESC to cancel)`;
            };
            updateBanner();

            document.body.append(banner, overlay);

            const cleanup = () => {
                document.removeEventListener("mousemove", onMove, true);
                document.removeEventListener("click", onClick, true);
                document.removeEventListener("keydown", onKey, true);
                overlay.remove();
                banner.remove();
                selectedElements.forEach((el) => {
                    el.style.outline = "";
                });
            };

            const onMove = (e) => {
                const el = document.elementFromPoint(e.clientX, e.clientY);
                if (!el || overlay.contains(el) || banner.contains(el)) return;
                const r = el.getBoundingClientRect();
                highlight.style.cssText = `position:absolute;border:2px solid #3b82f6;background:rgba(59,130,246,0.1);top:${r.top}px;left:${r.left}px;width:${r.width}px;height:${r.height}px`;
            };

            const buildElementInfo = (el) => {
                const parents = [];
                let current = el.parentElement;
                while (current && current !== document.body) {
                    const parentInfo = current.tagName.toLowerCase();
                    const id = current.id ? `#${current.id}` : "";
                    const cls = current.className
                        ? `.${current.className.trim().split(/\\s+/).join(".")}`
                        : "";
                    parents.push(parentInfo + id + cls);
                    current = current.parentElement;
                }

                return {
                    tag: el.tagName.toLowerCase(),
                    id: el.id || null,
                    class: el.className || null,
                    text: el.textContent?.trim().slice(0, 200) || null,
                    html: el.outerHTML.slice(0, 500),
                    parents: parents.join(" > "),
                };
            };

            const onClick = (e) => {
                if (banner.contains(e.target)) return;
                e.preventDefault();
                e.stopPropagation();
                const el = document.elementFromPoint(e.clientX, e.clientY);
                if (!el || overlay.contains(el) || banner.contains(el)) return;

                if (e.metaKey || e.ctrlKey) {
                    if (!selectedElements.has(el)) {
                        selectedElements.add(el);
                        el.style.outline = "3px solid #10b981";
                        selections.push(buildElementInfo(el));
                        updateBanner();
                    }
                } else {
                    cleanup();
                    const info = buildElementInfo(el);
                    resolve(selections.length > 0 ? selections : info);
                }
            };

            const onKey = (e) => {
                if (e.key === "Escape") {
                    e.preventDefault();
                    cleanup();
                    resolve(null);
                } else if (e.key === "Enter" && selections.length > 0) {
                    e.preventDefault();
                    cleanup();
                    resolve(selections);
                }
            };

            document.addEventListener("mousemove", onMove, true);
            document.addEventListener("click", onClick, true);
            document.addEventListener("keydown", onKey, true);
        });
    };
}
"""


def main():
    """Interactive element picker."""
    if len(sys.argv) < 2:
        print("Usage: browser-pick 'message'")
        print("\nExample:")
        print('  browser-pick "Click the submit button"')
        sys.exit(1)
    
    message = " ".join(sys.argv[1:])
    
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            pages = browser.contexts[0].pages
            
            if not pages:
                print("✗ No active tab found", file=sys.stderr)
                sys.exit(1)
            
            page = pages[-1]
            
            # Inject pick helper
            page.evaluate(PICK_SCRIPT)
            
            # Execute pick
            result = page.evaluate(f"window.pick({repr(message)})")
            
            # Format output
            if isinstance(result, list):
                for i, item in enumerate(result):
                    if i > 0:
                        print()
                    for key, value in item.items():
                        print(f"{key}: {value}")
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
