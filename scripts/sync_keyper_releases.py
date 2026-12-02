#!/usr/bin/env python3
"""Validate the retained Sparkle history and register it with Keyper."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET


SPARKLE_NAMESPACE = "http://www.andymatuschak.org/xml-namespaces/sparkle"
DEFAULT_ENDPOINT = "https://keyper.appitstudio.com/api/releases"
DOWNLOAD_ROOT = "https://github.com/AppitStudio/kapoof-updates/releases/download"
DISPLAY_VERSION = re.compile(r"\d+\.\d+\.\d+(?P<beta>-beta\.[1-9]\d*)?")


@dataclass(frozen=True)
class Release:
    version: str
    build: str
    released_at: datetime
    download_url: str
    is_prerelease: bool


def required_text(item: ET.Element, path: str, label: str) -> str:
    value = item.findtext(path)
    if value is None or not value.strip():
        raise ValueError(f"Appcast item is missing {label}")
    return value.strip()


def load_releases(appcast_path: Path) -> list[Release]:
    root = ET.parse(appcast_path).getroot()
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise ValueError("Appcast must contain an RSS channel")

    releases: list[Release] = []
    versions: set[str] = set()
    builds: set[str] = set()
    previous_date: datetime | None = None

    for item in channel.findall("item"):
        version = required_text(
            item,
            f"{{{SPARKLE_NAMESPACE}}}shortVersionString",
            "sparkle:shortVersionString",
        )
        build = required_text(
            item,
            f"{{{SPARKLE_NAMESPACE}}}version",
            "sparkle:version",
        )
        version_match = DISPLAY_VERSION.fullmatch(version)
        if version_match is None:
            raise ValueError(f"Invalid Kapoof version: {version}")
        is_prerelease = version_match["beta"] is not None
        release_channel = item.findtext(f"{{{SPARKLE_NAMESPACE}}}channel")
        if release_channel != ("beta" if is_prerelease else None):
            raise ValueError(f"{version} has an unexpected Sparkle channel")
        if not re.fullmatch(r"[1-9]\d*", build):
            raise ValueError(f"{version} must use a positive integer Sparkle build")
        published_text = required_text(item, "pubDate", "pubDate")
        try:
            released_at = parsedate_to_datetime(published_text)
        except (TypeError, ValueError) as error:
            raise ValueError(f"{version} has an invalid RFC 2822 pubDate") from error
        if released_at.tzinfo is None:
            raise ValueError(f"{version} pubDate must include a timezone")
        stated_weekday = published_text.split(",", maxsplit=1)[0]
        if stated_weekday != released_at.strftime("%a"):
            raise ValueError(f"{version} pubDate weekday does not match its calendar date")
        if previous_date is not None and released_at >= previous_date:
            raise ValueError("Appcast items must be ordered newest to oldest by pubDate")
        previous_date = released_at

        if version in versions:
            raise ValueError(f"Duplicate release version: {version}")
        if build in builds:
            raise ValueError(f"Duplicate Sparkle build: {build}")
        versions.add(version)
        builds.add(build)

        enclosure = item.find("enclosure")
        if enclosure is None:
            raise ValueError(f"{version} is missing its enclosure")
        download_url = enclosure.get("url", "").strip()
        if download_url != f"{DOWNLOAD_ROOT}/v{version}/Kapoof.dmg":
            raise ValueError(f"{version} enclosure must use its versioned Kapoof download URL")
        if not enclosure.get(f"{{{SPARKLE_NAMESPACE}}}edSignature", "").strip():
            raise ValueError(f"{version} is missing its EdDSA signature")

        releases.append(
            Release(
                version=version,
                build=build,
                released_at=released_at,
                download_url=download_url,
                is_prerelease=is_prerelease,
            )
        )

    return releases


# Keyper sits behind Cloudflare and Imunify360 on one Cloudways server. A short
# outage (2026-11-23: about 13 minutes of HTTP 502) must not fail a release, so
# transient errors are retried with backoff for about 16 minutes before giving up.
RETRYABLE_HTTP_CODES = frozenset({403, 408, 425, 429, 500, 502, 503, 504})
MAX_ATTEMPTS = max(1, int(os.environ.get("KEYPER_RETRY_ATTEMPTS", "12")))


def retry_delay(attempt: int) -> int:
    return min(10 * 2 ** attempt, 120)


def log_retry(label: str, reason: str, attempt: int) -> None:
    delay = retry_delay(attempt)
    print(
        f"Keyper {reason} for {label}; retrying in {delay}s ({attempt + 1}/{MAX_ATTEMPTS})",
        file=sys.stderr,
        flush=True,
    )
    time.sleep(delay)


def register_release(endpoint: str, token: str, release: Release) -> int:
    body = json.dumps(
        {
            "version": release.version,
            "released_at": release.released_at.isoformat(),
            "download_url": release.download_url,
            "is_prerelease": release.is_prerelease,
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        endpoint,
        data=body,
        method="POST",
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "appit-updates-release-sync/1",
        },
    )
    for attempt in range(MAX_ATTEMPTS):
        last_attempt = attempt == MAX_ATTEMPTS - 1
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.load(response)
                expected = {
                    "product": "window-effects",
                    "track": "stable",
                    "version": release.version,
                    "download_url": release.download_url,
                    "is_prerelease": release.is_prerelease,
                }
                if response.status not in (200, 201) or not isinstance(payload, dict) or any(
                    payload.get(key) != value for key, value in expected.items()
                ):
                    raise RuntimeError(f"Keyper did not confirm registration of {release.version}")
                return response.status
        except urllib.error.HTTPError as error:
            response_body = error.read().decode("utf-8", errors="replace")[:500]
            if last_attempt or error.code not in RETRYABLE_HTTP_CODES:
                raise RuntimeError(
                    f"Keyper rejected {release.version} with HTTP {error.code}: {response_body}"
                ) from error
            reason = f"HTTP {error.code}"
        except (urllib.error.URLError, TimeoutError) as error:
            if last_attempt:
                raise RuntimeError(f"Keyper unreachable for {release.version}: {error}") from error
            reason = f"unreachable ({error})"
        log_retry(release.version, reason, attempt)
    raise RuntimeError(f"Keyper registration failed for {release.version}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--appcast", type=Path, default=Path("appcast.xml"))
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()

    try:
        releases = load_releases(args.appcast)
        print(f"Validated {len(releases)} retained releases")
        if args.validate_only or not releases:
            return 0

        token = os.environ.get("KEYPER_RELEASE_TOKEN", "").strip()
        if not token:
            raise ValueError("KEYPER_RELEASE_TOKEN is required for release registration")
        endpoint = os.environ.get("KEYPER_RELEASE_ENDPOINT", "").strip() or DEFAULT_ENDPOINT
        if not endpoint.startswith("https://"):
            raise ValueError("KEYPER_RELEASE_ENDPOINT must use HTTPS")

        for release in reversed(releases):
            status = register_release(endpoint, token, release)
            print(f"Registered {release.version} (HTTP {status})")
    except (OSError, ET.ParseError, ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
