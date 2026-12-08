#!/usr/bin/env python3
"""Extract and download the MP4 from an Instagram reel HTML response."""

import argparse
import json
import re
import sys
import urllib.request
from typing import Any, Optional

SCRIPT_RE = re.compile(r"<script[^>]*>(.*?)</script>", re.DOTALL)


def _find_video_node(obj: Any, shortcode: Optional[str]) -> Optional[dict[str, Any]]:
    """Recursively find a media node containing video_versions."""
    if isinstance(obj, dict):
        if "video_versions" in obj and isinstance(obj["video_versions"], list) and obj["video_versions"]:
            if shortcode is None or obj.get("code") == shortcode:
                return obj
        for value in obj.values():
            match = _find_video_node(value, shortcode)
            if match is not None:
                return match
    elif isinstance(obj, list):
        for item in obj:
            match = _find_video_node(item, shortcode)
            if match is not None:
                return match
    return None


def extract_reel_node(html: str, shortcode: Optional[str] = None) -> dict[str, Any]:
    """Return the matched reel media node dict from an Instagram reel HTML page."""
    for script_body in SCRIPT_RE.findall(html):
        if "video_versions" not in script_body:
            continue
        try:
            data = json.loads(script_body)
        except json.JSONDecodeError:
            continue

        node = _find_video_node(data, shortcode)
        if node is not None and node["video_versions"][0].get("url"):
            return node

    target = f" for shortcode '{shortcode}'" if shortcode else ""
    raise ValueError(f"Could not find video_versions{target} in the HTML response.")


def extract_mp4_url(html: str, shortcode: Optional[str] = None) -> tuple[str, Optional[str]]:
    """Return (mp4_url, detected_shortcode) from an Instagram reel HTML page."""
    node = extract_reel_node(html, shortcode)
    return node["video_versions"][0]["url"], node.get("code") or shortcode


def download_mp4(url: str, output_path: str) -> int:
    """Download the MP4 at url to output_path and return bytes written."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:161.0) Gecko/20100101 Firefox/161.0"
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp, open(output_path, "wb") as out:
        total = 0
        while chunk := resp.read(65536):
            out.write(chunk)
            total += len(chunk)
    return total


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract the MP4 URL (and optionally download it) from cl.bash HTML output."
    )
    parser.add_argument(
        "shortcode",
        nargs="?",
        help="Optional reel shortcode to match (e.g. DfN30PHRgVB).",
    )
    parser.add_argument(
        "-i",
        "--input",
        help="Read HTML from a file instead of stdin.",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Output MP4 path (defaults to <shortcode>.mp4).",
    )
    parser.add_argument(
        "--url-only",
        action="store_true",
        help="Print the extracted MP4 URL to stdout without downloading.",
    )
    parser.add_argument(
        "-m",
        "--metadata",
        help="Optional path to save the extracted reel metadata JSON.",
    )
    args = parser.parse_args()

    if args.input:
        with open(args.input, "r", encoding="utf-8", errors="replace") as f:
            html = f.read()
    else:
        if sys.stdin.isatty():
            parser.error("Provide HTML via stdin (e.g. ./cl.bash DfN30PHRgVB | python3 extract_mp4.py DfN30PHRgVB) or --input.")
        html = sys.stdin.read()

    try:
        node = extract_reel_node(html, args.shortcode)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.metadata:
        with open(args.metadata, "w", encoding="utf-8") as f:
            json.dump(node, f, ensure_ascii=False, indent=4)

    mp4_url = node["video_versions"][0]["url"]
    detected_code = node.get("code") or args.shortcode

    if args.url_only:
        print(mp4_url)
        return 0

    output_path = args.output or f"{detected_code or 'reel'}.mp4"
    size = download_mp4(mp4_url, output_path)
    print(f"Saved {output_path} ({size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
