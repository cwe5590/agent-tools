# Browser Tools

A collection of Python tools for browser automation and web scraping using Playwright and Chrome DevTools Protocol (CDP).

## Environment Setup

This project runs in **WSL2 on Windows** and uses:
- **Python 3.x** with `uv` package manager
- **Chrome browser** installed in WSL2
- **Playwright** for browser automation
- Chrome DevTools Protocol (CDP) for connecting to running Chrome instances

### Installation

```bash
# Install dependencies
uv sync

# Install Playwright browsers (if needed)
uv run playwright install chromium
```

### Environment Variables

Create a `.env` file in the browser-tools directory:

```bash
# For Aura Frames uploader
AURA_FRAME_USER_ID=your_email@example.com
AURA_FRAME_PASSWORD=your_password
AURA_FRAME_ID=your-frame-uuid
```

## Browser Tools (`browser_*.py`)

Generic browser automation utilities that connect to a running Chrome instance via CDP:

- **`browser_start.py`** - Start Chrome with remote debugging enabled
- **`browser_nav.py`** - Navigate to URLs
- **`browser_content.py`** - Extract page content (readable text, HTML, markdown)
- **`browser_cookies.py`** - Get/set cookies
- **`browser_screenshot.py`** - Take screenshots
- **`browser_search.py`** - Search page content
- **`browser_pick.py`** - Interactive element picker
- **`browser_eval.py`** - Execute JavaScript in the page

### Usage Pattern

All browser tools follow the same pattern:

1. **Start Chrome with remote debugging:**
   ```bash
   python browser_start.py
   # Or manually: google-chrome --remote-debugging-port=9222 --user-data-dir=/tmp/chrome-debug
   ```

2. **Connect and interact:**
   ```bash
   python browser_nav.py "https://example.com"
   python browser_content.py  # Extract readable content
   python browser_cookies.py  # Get all cookies
   ```

The tools connect to Chrome on `localhost:9222` using CDP, allowing them to control an existing browser session with all its authentication and state.

## Aura Frames Uploader (`aura_upload.py`)

End-to-end automation for uploading photos to Aura Frames digital photo frames.

### Features

- **Fully automated**: Starts headless browser, logs in, uploads files
- **Session management**: Automatically maintains authentication
- **Multi-file support**: Upload multiple images in one run
- **S3 multipart upload**: Uses AWS S3 with proper chunking for large files

### How It Works

1. Checks if headless Chrome is already running on port 9222
2. If not, starts Playwright browser in headless mode with:
   - Persistent context for session storage
   - Auto-login to Aura Frames
   - Navigation to upload page to warm up session
3. Extracts authenticated session cookie via CDP
4. Uses 4-step S3 multipart upload:
   - Initiate upload → Get signed URL → Upload to S3 → Complete upload
5. Keeps browser alive for future uploads (60s keepalive pings)

### Usage

```bash
# Upload single file
python aura_upload.py photo.jpg

# Upload multiple files
python aura_upload.py photo1.jpg photo2.png photo3.jpg

# Environment variables required (see .env file):
# - AURA_FRAME_USER_ID
# - AURA_FRAME_PASSWORD
# - AURA_FRAME_ID
```

### Technical Details

- **Backend**: Aura Frames uses pushd.com (Ruby on Rails)
- **Authentication**: Rails session cookie (`_pushd_web_session`)
- **Upload**: Uppy.js client with AWS S3 multipart upload
- **Session lifetime**: Session-based, no refresh token, lasts while browser is active
- **Image storage**: AWS S3 bucket `images.senseapp.co`

### API Documentation

See `aura_frames_api_notes.txt` and `aura_frames_api_summary.txt` for complete reverse-engineered API documentation including:
- Authentication mechanism
- Upload flow details
- Known endpoints
- Implementation notes

## Development Notes

### WSL2 Considerations

- Chrome runs natively in WSL2, not Windows
- Remote debugging port (9222) is accessible on localhost within WSL2
- Use absolute paths for file operations
- Chrome user data directory: `/tmp/chrome-debug`

### Debugging

To see what the browser is doing, start Chrome manually in non-headless mode:

```bash
google-chrome --remote-debugging-port=9222 --user-data-dir=/tmp/chrome-debug
```

Then run the tools - they'll connect to your visible browser instance.

## Project Structure

```
browser-tools/
├── browser_*.py              # Generic browser automation tools
├── aura_upload.py            # Aura Frames uploader (complete solution)
├── aura_frames_api_*.txt     # API documentation
├── download_zenfolio.py      # Zenfolio downloader
├── .env                      # Environment variables
├── pyproject.toml            # Dependencies (uv)
└── README.md                 # This file
```
