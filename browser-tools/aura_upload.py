#!/usr/bin/env python3
"""
Complete end-to-end uploader for Aura Frames.
Manages browser session automatically and uploads photos.
"""

import sys
import os
import subprocess
import time
import requests
from pathlib import Path
from playwright.sync_api import sync_playwright


FRAME_ID = "51a8cbe9-5e3d-4762-9f1a-4612c5b4d2f3"
BASE_URL = f"https://app.auraframes.com/frame/{FRAME_ID}/upload/next/s3/multipart"


def check_browser_running():
    """Check if browser with remote debugging is running."""
    try:
        response = requests.get('http://localhost:9222/json/version', timeout=1)
        return response.status_code == 200
    except:
        return False


def get_session_cookie_from_browser():
    """Extract session cookie from running browser."""
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://localhost:9222")
        context = browser.contexts[0]
        cookies = context.cookies()
        session_cookie = next((c for c in cookies if c['name'] == '_pushd_web_session'), None)
        browser.close()
        
        if not session_cookie:
            return None
        return session_cookie['value']


def start_browser_if_needed():
    """Start headless browser if not already running."""
    if check_browser_running():
        print("✓ Browser already running")
        return True
    
    print("🚀 Starting headless browser...")
    
    email = os.environ.get('AURA_FRAME_USER_ID')
    password = os.environ.get('AURA_FRAME_PASSWORD')
    
    if not email or not password:
        print("❌ AURA_FRAME_USER_ID and AURA_FRAME_PASSWORD environment variables required")
        print("\nSet them in your shell or .env file:")
        print("  export AURA_FRAME_USER_ID='your-email@example.com'")
        print("  export AURA_FRAME_PASSWORD='your-password'")
        return False
    
    # Start browser in background
    script_dir = Path(__file__).parent
    browser_script = script_dir / 'aura_start_browser.py'
    
    proc = subprocess.Popen(
        ['python3', str(browser_script), email, password],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    
    # Wait for browser to be ready
    print("  Waiting for browser to start...", end='', flush=True)
    for i in range(30):
        time.sleep(1)
        print('.', end='', flush=True)
        if check_browser_running():
            print(" ✓")
            print("  Waiting for login to complete...", end='', flush=True)
            time.sleep(5)  # Give time for login to complete
            print(" ✓")
            return True
    
    print(" ✗")
    print("❌ Browser failed to start")
    return False


def upload_file(file_path, session_cookie):
    """Upload a file to Aura Frames using the S3 multipart API."""
    
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    filename = file_path.name
    file_size = file_path.stat().st_size
    
    print(f"\n📤 Uploading: {filename} ({file_size:,} bytes)")
    
    # Detect mime type
    ext = file_path.suffix.lower()
    mime_types = {
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
        '.gif': 'image/gif',
        '.tiff': 'image/tiff',
        '.tif': 'image/tiff'
    }
    content_type = mime_types.get(ext, 'image/jpeg')
    
    # Setup session
    session = requests.Session()
    session.cookies.set('_pushd_web_session', session_cookie, domain='app.auraframes.com')
    
    # Prepare headers
    headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'Referer': f'https://app.auraframes.com/frame/{FRAME_ID}/upload'
    }
    
    # Step 1: Initiate multipart upload
    print("  [1/4] Initiating upload...")
    init_data = {
        "filename": filename,
        "type": content_type,
        "metadata": {
            "name": filename,
            "type": content_type
        }
    }
    
    response = session.post(BASE_URL, json=init_data, headers=headers)
    
    if response.status_code != 200:
        print(f"  ✗ Failed to initiate upload: {response.status_code}")
        print(f"  Response: {response.text[:500]}")
        return False
    
    init_result = response.json()
    upload_id = init_result.get('uploadId')
    key = init_result.get('key')
    
    if not upload_id or not key:
        print(f"  ✗ Missing uploadId or key in response")
        return False
    
    print(f"  ✓ Upload initiated: {key}")
    
    # Step 2: Get signed URL
    print("  [2/4] Getting signed URL...")
    batch_url = f"{BASE_URL}/{upload_id}/batch"
    params = {'key': key, 'partNumbers': '1'}
    
    response = session.get(batch_url, params=params, headers=headers)
    
    if response.status_code != 200:
        print(f"  ✗ Failed to get signed URL: {response.status_code}")
        return False
    
    presigned_url = response.json().get('presignedUrls', {}).get('1')
    
    if not presigned_url:
        print(f"  ✗ No presigned URL in response")
        return False
    
    print(f"  ✓ Got signed URL")
    
    # Step 3: Upload to S3
    print("  [3/4] Uploading to S3...")
    
    with open(file_path, 'rb') as f:
        file_data = f.read()
    
    s3_response = requests.put(
        presigned_url,
        data=file_data,
        headers={'Content-Type': content_type}
    )
    
    if s3_response.status_code not in [200, 201]:
        print(f"  ✗ S3 upload failed: {s3_response.status_code}")
        return False
    
    etag = s3_response.headers.get('ETag', '').strip('"')
    print(f"  ✓ Uploaded to S3")
    
    # Step 4: Complete upload
    print("  [4/4] Completing upload...")
    complete_url = f"{BASE_URL}/{upload_id}/complete"
    complete_data = {
        "parts": [{"PartNumber": 1, "ETag": etag}]
    }
    
    response = session.post(complete_url, params={'key': key}, json=complete_data, headers=headers)
    
    if response.status_code != 200:
        print(f"  ✗ Failed to complete upload: {response.status_code}")
        return False
    
    print(f"  ✓ Upload completed!")
    return True


def main():
    if len(sys.argv) < 2:
        print("Usage: aura_upload.py <file_path> [file_path2 ...]")
        print("\nExample:")
        print("  aura_upload.py photo1.jpg photo2.jpg photo3.jpg")
        print("\nEnvironment variables required:")
        print("  AURA_FRAME_USER_ID - your Aura Frames email")
        print("  AURA_FRAME_PASSWORD - your Aura Frames password")
        sys.exit(1)
    
    file_paths = sys.argv[1:]
    
    print("=" * 80)
    print("AURA FRAMES UPLOADER (End-to-End)")
    print("=" * 80)
    
    try:
        # Ensure browser is running
        if not start_browser_if_needed():
            sys.exit(1)
        
        # Get session cookie
        print("🔑 Extracting session cookie...")
        session_cookie = get_session_cookie_from_browser()
        
        if not session_cookie:
            print("❌ Could not get session cookie from browser")
            sys.exit(1)
        
        print(f"✓ Session cookie: {session_cookie[:20]}...")
        
        # Upload all files
        success_count = 0
        fail_count = 0
        
        for file_path in file_paths:
            try:
                if upload_file(file_path, session_cookie):
                    success_count += 1
                else:
                    fail_count += 1
            except Exception as e:
                print(f"  ✗ Error uploading {file_path}: {e}")
                fail_count += 1
        
        # Summary
        print("\n" + "=" * 80)
        if fail_count == 0:
            print(f"✅ SUCCESS! Uploaded {success_count} file(s)")
        else:
            print(f"⚠️  PARTIAL SUCCESS: {success_count} succeeded, {fail_count} failed")
        print("=" * 80)
        
        sys.exit(0 if fail_count == 0 else 1)
    
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
