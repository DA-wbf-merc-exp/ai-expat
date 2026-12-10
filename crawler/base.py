"""Shared helpers for source adapters."""
from __future__ import annotations

import json
import re

from . import geo
from . import normalize as nz


def make_job(*, platform: str, source_id: str, title: str, url: str,
             description_html: str = "", summary: str = "", pay: dict | None = None,
             category_hint: str = "", tags: list[str] | None = None,
             location: dict | None = None, duration: dict | None = None,
             hours: dict | None = None, posted_at: str | None = None,
             company: str = "", spots: int | None = None, commitment: str = "") -> dict:
    """Build the one record shape every job on the site uses."""
    title = nz.clean_text(title)
    tags = [nz.clean_text(t) for t in (tags or []) if t and nz.clean_text(t)][:8]
    plain = nz.html_to_text(description_html)
    category = nz.categorize(title, category_hint, tags)
    if duration is None or not duration.get("text"):
        duration = nz.extract_duration(plain)
    if hours is None or not hours.get("text"):
        hours = nz.extract_hours(plain)
        if not hours.get("text") and commitment:
            hours = nz.extract_hours(commitment)
    pay = pay or nz.make_pay()
    if pay.get("unit") in ("task", "fixed") and not duration.get("text") and category == "data-collection":
        duration = nz.make_duration("One-time task", "lt1")
    return {
        "id": f"{platform}:{source_id}",
        "platform": platform,
        "title": title,
        "company": nz.clean_text(company),
        "url": url,
        "pay": pay,
        "category": category,
        "level": nz.level_for(title, category),
        "tags": tags,
        "location": geo.finish_location(location or geo.empty_location()),
        "duration": duration,
        "hours": hours,
        "summary": nz.summarize(summary or plain),
        "description_html": description_html,
        "posted_at": nz.iso_date(posted_at),
        "spots": spots if isinstance(spots, int) and spots > 0 else None,
    }


def next_data(page_html: str) -> dict:
    """The JSON blob Next.js (pages router) embeds in a page."""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page_html, re.S)
    if not m:
        raise ValueError("No __NEXT_DATA__ block found")
    return json.loads(m.group(1))


def rsc_payload(page_html: str) -> str:
    """The streamed data Next.js (app router) embeds in a page, joined into one string."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', page_html, re.S)
    out = []
    for chunk in chunks:
        try:
            out.append(json.loads('"' + chunk + '"'))
        except json.JSONDecodeError:
            continue
    return "".join(out)


def json_after(text: str, marker: str):
    """Decode the JSON value that follows `marker` in `text` (or None)."""
    index = text.find(marker)
    if index < 0:
        return None
    start = index + len(marker)
    try:
        value, _ = json.JSONDecoder().raw_decode(text[start:].lstrip())
        return value
    except json.JSONDecodeError:
        return None


def job_posting_ld(page_html: str) -> dict | None:
    """The schema.org JobPosting block many job pages embed for search engines."""
    for block in re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', page_html, re.S):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []
        for item in items:
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                return item
    return None
