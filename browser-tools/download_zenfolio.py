#!/usr/bin/env python3
"""Download all images from a Zenfolio gallery at highest quality (size 6)."""

import json
import os
import re
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright
import requests


def main():
    if len(sys.argv) < 2:
        print("Usage: download_zenfolio.py <gallery_url> [output_dir]")
        sys.exit(1)
    
    gallery_url = sys.argv[1]
    output_dir = Path(sys.argv[2] if len(sys.argv) > 2 else "./downloaded_images")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"📂 Output directory: {output_dir}")
    print(f"🌐 Gallery URL: {gallery_url}")
    
    # Connect to existing Chrome with remote debugging
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://localhost:9222")
        page = browser.contexts[0].pages[-1]
        
        print("📄 Loading gallery page...")
        page.goto(gallery_url, wait_until="domcontentloaded")
        time.sleep(2)
        
        # Scroll to load all images
        print("⬇️  Scrolling to load all images...")
        last_count = 0
        retry_count = 0
        max_retries = 5
        
        while retry_count < max_retries:
            # Scroll to bottom
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(1.5)
            
            # Count images
            count = page.evaluate('document.querySelectorAll("[id^=\\"_aaa_i\\"][id$=\\"-img\\"]").length')
            print(f"   Found {count} images...")
            
            if count == last_count:
                retry_count += 1
            else:
                retry_count = 0
                last_count = count
        
        print(f"✓ Total images found: {last_count}")
        
        # Extract all image URLs
        print("🔍 Extracting image URLs...")
        urls_js = page.evaluate('''
            Array.from(document.querySelectorAll("[id^='_aaa_i'][id$='-img']"))
                .map(el => el.style.backgroundImage.match(/url\\("(.+?)"\\)/)?.[1])
                .filter(url => url)
        ''')
        
        browser.close()
    
    print(f"✓ Extracted {len(urls_js)} image URLs")
    
    # Convert URLs from size 3 to size 6 (highest quality)
    urls_size6 = []
    for url in urls_js:
        # Replace -3.jpg with -6.jpg for highest quality
        url_size6 = url.replace("-3.jpg", "-6.jpg")
        urls_size6.append(url_size6)
    
    # Download all images
    print(f"📥 Downloading {len(urls_size6)} images at size 6 (highest quality)...")
    
    for idx, url in enumerate(urls_size6, 1):
        # Extract photo ID from URL (e.g., p1007728222)
        match = re.search(r'/(p\d+)-\d+\.jpg', url)
        if not match:
            print(f"⚠️  Could not parse URL: {url}")
            continue
        
        photo_id = match.group(1)
        output_file = output_dir / f"{photo_id}_size6.jpg"
        
        # Skip if already downloaded
        if output_file.exists():
            print(f"[{idx}/{len(urls_size6)}] ⏭️  Skipping {photo_id} (already exists)")
            continue
        
        # Download
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            
            with open(output_file, 'wb') as f:
                f.write(response.content)
            
            size_mb = len(response.content) / 1024 / 1024
            print(f"[{idx}/{len(urls_size6)}] ✓ {photo_id} ({size_mb:.2f} MB)")
            
        except Exception as e:
            print(f"[{idx}/{len(urls_size6)}] ✗ {photo_id}: {e}")
        
        # Small delay to be polite
        time.sleep(0.3)
    
    print(f"\n✅ Download complete! Images saved to: {output_dir}")
    print(f"📊 Total files: {len(list(output_dir.glob('*.jpg')))}")


if __name__ == "__main__":
    main()
