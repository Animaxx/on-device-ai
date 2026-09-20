#!/usr/bin/env python3
"""Check live routing, content types, and soft-404 behavior after deployment."""

from __future__ import annotations

import argparse
import xml.etree.ElementTree as ET
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        return None


def fetch(url: str, follow_redirects: bool = True):
    request = Request(url, headers={"User-Agent": "OnDeviceAI-GEO-Verification/1.0"})
    try:
        opener = urlopen if follow_redirects else build_opener(NoRedirect()).open
        with opener(request, timeout=20) as response:
            return response.status, response.headers.get_content_type(), response.geturl(), response.read().decode("utf-8", "replace"), response.headers.get("Location")
    except HTTPError as error:
        return error.code, error.headers.get_content_type(), error.geturl(), error.read().decode("utf-8", "replace"), error.headers.get("Location")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="https://ondevice-ai.app")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    failures: list[str] = []
    status, content_type, _, body, _ = fetch(f"{base}/sitemap.xml")
    if status != 200 or content_type not in {"application/xml", "text/xml"}:
        failures.append(f"sitemap.xml returned {status} {content_type}")
    sitemap_urls = [node.text for node in ET.fromstring(body).iter() if node.tag.endswith("loc") and node.text]
    for url in sitemap_urls:
        status, _, _, _, _ = fetch(url)
        if status != 200:
            failures.append(f"sitemap URL returned {status}: {url}")
    for path, expected_type in (("/feed.xml", {"application/xml", "text/xml"}), ("/llms.txt", {"text/plain"}), ("/.well-known/brand-facts.json", {"application/json", "text/json"})):
        status, content_type, _, _, _ = fetch(f"{base}{path}")
        if status != 200 or content_type not in expected_type:
            failures.append(f"{path} returned {status} {content_type}")
    for path in ("/__geo-missing-page", "/.well-known/ai.txt", "/ai/summary.json"):
        status, _, _, body, _ = fetch(f"{base}{path}")
        if status != 404 or "On Device AI" in body and "<title>On Device AI" in body:
            failures.append(f"{path} must be a real 404, received {status}")
    for path, expected in (("/privacy-policy.html", "/pages/privacy-policy.html"), ("/terms-of-use.html", "/pages/terms-of-use.html")):
        status, _, _, _, location = fetch(f"{base}{path}", follow_redirects=False)
        if status != 301 or location != expected:
            failures.append(f"{path} must return 301 to {expected}, received {status} {location}")
    if failures:
        print("Live website verification failed:")
        print("\n".join(f"- {failure}" for failure in failures))
        return 1
    print(f"Live website verification passed for {base}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
