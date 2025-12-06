#!/usr/bin/env python3
"""Browser start script - launches Chrome with remote debugging."""

import os
import sys
import subprocess
import time
from pathlib import Path


def main():
    """Start Chrome with remote debugging enabled."""
    use_profile = len(sys.argv) > 1 and sys.argv[1] == "--profile"
    
    if len(sys.argv) > 1 and sys.argv[1] != "--profile":
        print("Usage: browser-start [--profile]")
        print("\nOptions:")
        print("  --profile  Copy your default Chrome profile (cookies, logins)")
        print("\nExamples:")
        print("  browser-start            # Start with fresh profile")
        print("  browser-start --profile  # Start with your Chrome profile")
        sys.exit(1)
    
    # Kill existing Chrome
    try:
        subprocess.run(
            ["killall", "-9", "chrome"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass
    
    # Wait a bit for processes to fully die
    time.sleep(1)
    
    # Setup profile directory - on WSL, use the default Chrome profile if --profile is set
    if use_profile:
        # Use the default Chrome profile location on Linux/WSL
        chrome_profile = Path.home() / ".config" / "google-chrome" / "Default"
        if not chrome_profile.exists():
            print(f"✗ Chrome profile not found at {chrome_profile}", file=sys.stderr)
            print("  Make sure Chrome is installed and you've logged in at least once", file=sys.stderr)
            sys.exit(1)
        # Use the parent directory (google-chrome) as the user data dir
        cache_dir = chrome_profile.parent
    else:
        cache_dir = Path.home() / ".cache" / "scraping"
        cache_dir.mkdir(parents=True, exist_ok=True)
    
    # Start Chrome in background - WSL uses google-chrome command
    chrome_path = "google-chrome"
    subprocess.Popen(
        [
            chrome_path,
            "--remote-debugging-port=9222",
            f"--user-data-dir={cache_dir}",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    
    # Wait for Chrome to be ready by checking if port is open
    import socket
    
    connected = False
    for _ in range(30):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(0.5)
            result = sock.connect_ex(('localhost', 9222))
            sock.close()
            if result == 0:
                connected = True
                break
        except Exception:
            pass
        time.sleep(0.5)
    
    if not connected:
        print("✗ Failed to connect to Chrome", file=sys.stderr)
        sys.exit(1)
    
    profile_msg = " with your profile" if use_profile else ""
    print(f"✓ Chrome started on :9222{profile_msg}")


if __name__ == "__main__":
    main()
