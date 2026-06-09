#!/usr/bin/env python3
"""Download Norwest venture agenda versions from Box.

The script uses Safari only for the authenticated Box session. Once the Box
preview page is loaded, it reads a usable Box API token from the page or its
loaded preview resources and downloads version bytes directly from the Box API.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
import re
import subprocess
import time
import urllib.request


DEFAULT_BOX_URL = "https://norwest.app.box.com/file/1529320115501?sb=/activity/versions"
DEFAULT_BOX_FILE_ID = "1529320115501"
DEFAULT_DOWNLOAD_DIR = Path("~/Downloads/venture_agendas").expanduser()
DEFAULT_OKTA_USERNAME = "cevans"
DEFAULT_DUALSHIELD_USERNAME = "ce"

AGENDA_FILENAME_RE = re.compile(r"venture_agenda_v(?P<version>\d+)_")
BOX_FILE_ID_RE = re.compile(r"/file/(?P<file_id>\d+)")
VERSION_RE = re.compile(r"^v?(?P<version>\d+)$", re.IGNORECASE)


def parse_version(value: str) -> int | None:
    match = VERSION_RE.match(value.strip())
    return int(match.group("version")) if match else None


def existing_agenda_versions(download_dir: Path) -> set[int]:
    versions: set[int] = set()
    for path in download_dir.glob("venture_agenda_v*.docx"):
        match = AGENDA_FILENAME_RE.match(path.name)
        if match:
            versions.add(int(match.group("version")))
    return versions


def get_low_water_mark(download_dir: Path) -> int:
    versions = existing_agenda_versions(download_dir)
    return max(versions) if versions else 0


def box_file_id_from_url(box_url: str) -> str:
    match = BOX_FILE_ID_RE.search(box_url)
    return match.group("file_id") if match else DEFAULT_BOX_FILE_ID


def safari_javascript(script: str) -> str:
    osa = (
        'tell application "Safari"\n'
        "  tell document 1\n"
        f"    do JavaScript {json.dumps(script)}\n"
        "  end tell\n"
        "end tell\n"
    )
    result = subprocess.run(["osascript"], input=osa, text=True, capture_output=True, check=True)
    return result.stdout.strip()


def safari_open(url: str) -> None:
    subprocess.run(["open", "-a", "Safari", url], check=True)


def safari_current_url() -> str:
    return safari_javascript("document.URL")


def safari_title() -> str:
    return safari_javascript("document.title")


def safari_read_token_from_prefetch(file_id: str) -> str:
    return safari_javascript(
        f"""
        (() => {{
          const tokenMap = window.Box?.prefetchedData?.preview_prefetch_token_map;
          return tokenMap?.[{json.dumps(file_id)}]?.read || "";
        }})()
        """
    )


def safari_read_token_from_resource_urls(file_id: str) -> str:
    return safari_javascript(
        f"""
        (() => {{
          const needle = "/" + {json.dumps(file_id)} + "/";
          const entries = window.performance?.getEntriesByType?.("resource") || [];
          for (const entry of entries) {{
            const name = entry?.name || "";
            if (!name.includes("access_token=") || !name.includes(needle)) continue;
            try {{
              const token = new URL(name).searchParams.get("access_token") || "";
              if (token) return token;
            }} catch (error) {{
              continue;
            }}
          }}
          return "";
        }})()
        """
    )


def safari_read_token(file_id: str) -> str:
    token = safari_read_token_from_prefetch(file_id)
    if token:
        return token
    return safari_read_token_from_resource_urls(file_id)


def safari_click_button(text: str) -> bool:
    return (
        safari_javascript(
            f"""
            (() => {{
              const target = {json.dumps(text)}.trim().toLowerCase();
              const buttons = Array.from(document.querySelectorAll("button, input[type='button'], input[type='submit']"));
              const button = buttons.find((element) => {{
                const label = (element.innerText || element.value || "").trim().toLowerCase();
                return label === target;
              }});
              if (!button) return false;
              button.click();
              return true;
            }})()
            """
        ).lower()
        == "true"
    )


def safari_set_first_text_input(value: str) -> bool:
    return (
        safari_javascript(
            f"""
            (() => {{
              const input = Array.from(document.querySelectorAll("input")).find((candidate) => {{
                const type = (candidate.getAttribute("type") || "text").toLowerCase();
                return !candidate.disabled && !candidate.readOnly && ["", "text", "email"].includes(type);
              }});
              if (!input) return false;
              input.focus();
              input.value = {json.dumps(value)};
              input.dispatchEvent(new Event("input", {{ bubbles: true }}));
              input.dispatchEvent(new Event("change", {{ bubbles: true }}));
              return true;
            }})()
            """
        ).lower()
        == "true"
    )


def safari_submit_dualshield_fingerprint(username: str) -> bool:
    return (
        safari_javascript(
            f"""
            (() => {{
              const input = document.querySelector("#loginName");
              const button = document.querySelector("#btn-submit");
              if (!input || !button) return false;
              input.focus();
              input.value = {json.dumps(username)};
              input.dispatchEvent(new Event("input", {{ bubbles: true }}));
              input.dispatchEvent(new Event("change", {{ bubbles: true }}));
              button.click();
              return true;
            }})()
            """
        ).lower()
        == "true"
    )


def ensure_safari_box_session(
    *,
    box_url: str,
    file_id: str,
    okta_username: str | None,
    dualshield_username: str | None,
    timeout: int,
) -> str:
    safari_open(box_url)
    deadline = time.time() + timeout
    handled_okta = False
    handled_dualshield_name = False
    handled_dualshield_fingerprint = False

    while time.time() < deadline:
        token = safari_read_token(file_id)
        if token:
            return token

        current_url = safari_current_url().lower()
        if "account.box.com/login" in current_url:
            safari_click_button("Continue")
        elif "nvp.okta.com" in current_url and okta_username and not handled_okta:
            handled_okta = safari_set_first_text_input(okta_username)
            if handled_okta:
                time.sleep(0.5)
                safari_click_button("Next")
        elif "mfacolo.nvp.com" in current_url and dualshield_username:
            if not handled_dualshield_fingerprint:
                handled_dualshield_fingerprint = safari_submit_dualshield_fingerprint(dualshield_username)
            if not handled_dualshield_fingerprint and not handled_dualshield_name:
                handled_dualshield_name = safari_set_first_text_input(dualshield_username)
                if handled_dualshield_name:
                    time.sleep(0.5)
                    safari_click_button("Continue")

        time.sleep(2)

    print("\nLOGIN REQUIRED: complete the Safari/Box login, then press Enter here.")
    input()
    token = safari_read_token(file_id)
    if not token:
        raise RuntimeError("Could not read Box token from Safari after login.")
    return token


def box_api_json(url: str, token: str, timeout: int) -> dict:
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def box_api_bytes(url: str, token: str, timeout: int) -> bytes:
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def box_versions(file_id: str, token: str, timeout: int) -> list[dict]:
    fields = ",".join(
        [
            "id",
            "authenticated_download_url",
            "is_download_available",
            "modified_at",
            "size",
            "version_number",
        ]
    )

    current = box_api_json(
        f"https://api.box.com/2.0/files/{file_id}"
        "?fields=file_version,authenticated_download_url,is_download_available,modified_at,size,version_number",
        token,
        timeout,
    )
    versions: dict[int, dict] = {
        int(current["version_number"]): {
            "id": current["file_version"]["id"],
            "authenticated_download_url": current["authenticated_download_url"],
            "is_download_available": current.get("is_download_available", True),
            "modified_at": current["modified_at"],
            "size": current["size"],
            "version_number": current["version_number"],
        }
    }

    offset = 0
    limit = 1000
    while True:
        page = box_api_json(
            f"https://api.box.com/2.0/files/{file_id}/versions"
            f"?offset={offset}&limit={limit}&fields={fields}",
            token,
            timeout,
        )
        entries = page.get("entries", [])
        for entry in entries:
            versions[int(entry["version_number"])] = entry

        offset += len(entries)
        if not entries or offset >= int(page.get("total_count", offset)):
            break

    return [versions[version] for version in sorted(versions, reverse=True)]


def parse_box_datetime(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def agenda_filename(version: int, modified_at: str) -> str:
    timestamp = parse_box_datetime(modified_at)
    return f"venture_agenda_v{version}_{timestamp:%Y%m%d_%H%M%S}.docx"


def download_agendas(
    *,
    box_url: str,
    download_dir: Path,
    low_water_mark: int,
    max_downloads: int | None,
    dry_run: bool,
    okta_username: str | None,
    dualshield_username: str | None,
    timeout: int,
    download_timeout: int,
) -> int:
    download_dir.mkdir(parents=True, exist_ok=True)
    file_id = box_file_id_from_url(box_url)

    print(f"Opening Safari: {box_url}")
    token = ensure_safari_box_session(
        box_url=box_url,
        file_id=file_id,
        okta_username=okta_username,
        dualshield_username=dualshield_username,
        timeout=timeout,
    )
    print(f"Current URL: {safari_current_url()}")
    print(f"Page title: {safari_title()}")
    print(f"Loading Box versions for file {file_id}")

    versions = box_versions(file_id, token, timeout)
    seen_versions = existing_agenda_versions(download_dir)
    downloaded = 0

    print(f"Loaded {len(versions)} versions")
    print(f"Will download versions above: v{low_water_mark}")

    for version in versions:
        version_num = int(version["version_number"])
        if version_num <= low_water_mark:
            print(f"Reached low-water mark (v{low_water_mark}); stopping.")
            break
        if version_num in seen_versions:
            continue
        if not version.get("is_download_available", True):
            print(f"  Warning: download unavailable for v{version_num}")
            continue

        target = download_dir / agenda_filename(version_num, version["modified_at"])
        if dry_run:
            print(f"  v{version_num}: would download {target.name}")
        else:
            body = box_api_bytes(version["authenticated_download_url"], token, download_timeout)
            if not body.startswith(b"PK"):
                print(f"  Warning: unexpected content for v{version_num} ({len(body)} bytes)")
                continue
            target.write_bytes(body)
            print(f"  downloaded v{version_num}: {target.name}")

        seen_versions.add(version_num)
        downloaded += 1
        if max_downloads is not None and downloaded >= max_downloads:
            print(f"Reached --max-downloads={max_downloads}")
            break

    print(f"\nTotal downloaded: {downloaded} files")
    return downloaded


def main() -> None:
    parser = argparse.ArgumentParser(description="Download venture team agenda versions from Box")
    parser.add_argument("--box-url", default=DEFAULT_BOX_URL, help="Box preview/version-history URL")
    parser.add_argument(
        "--download-dir",
        "-d",
        type=Path,
        default=DEFAULT_DOWNLOAD_DIR,
        help=f"Final download directory (default: {DEFAULT_DOWNLOAD_DIR})",
    )
    parser.add_argument(
        "--low-water-mark",
        "-l",
        default=None,
        help="Version to stop at, e.g. v3493. Defaults to the highest existing local version.",
    )
    parser.add_argument("--max-downloads", type=int, default=None, help="Stop after this many downloads")
    parser.add_argument("--dry-run", action="store_true", help="Print work without downloading")
    parser.add_argument("--okta-username", default=DEFAULT_OKTA_USERNAME, help="Okta username")
    parser.add_argument("--dualshield-username", default=DEFAULT_DUALSHIELD_USERNAME, help="DualShield username")
    parser.add_argument("--timeout", type=int, default=90, help="Safari login/API metadata timeout in seconds")
    parser.add_argument("--download-timeout", type=int, default=20, help="Per-file download timeout in seconds")
    args = parser.parse_args()

    download_dir = args.download_dir.expanduser()
    if args.low_water_mark:
        low_water_mark = parse_version(args.low_water_mark)
        if low_water_mark is None:
            raise ValueError(f"Invalid --low-water-mark: {args.low_water_mark!r}")
        print(f"Using specified low-water mark: v{low_water_mark}")
    else:
        low_water_mark = get_low_water_mark(download_dir)
        print(f"Auto-detected low-water mark: v{low_water_mark}")

    download_agendas(
        box_url=args.box_url,
        download_dir=download_dir,
        low_water_mark=low_water_mark,
        max_downloads=args.max_downloads,
        dry_run=args.dry_run,
        okta_username=args.okta_username,
        dualshield_username=args.dualshield_username,
        timeout=args.timeout,
        download_timeout=args.download_timeout,
    )
    print("Done.")


if __name__ == "__main__":
    main()
