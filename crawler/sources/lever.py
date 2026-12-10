"""Generic adapter for any company that hires through Lever.

Config: {"type": "lever", "board": "rws"}
Optional: "team" (keep one team only), "include" / "exclude" regular expressions.
"""
from __future__ import annotations

import datetime as dt
import re

from .. import geo
from .. import normalize as nz
from ..base import make_job


def fetch(http, cfg, ctx):
    board = cfg["board"]
    platform = cfg["platform"]
    rows = http.get_json(f"https://api.lever.co/v0/postings/{board}?mode=json")
    include = re.compile(cfg["include"], re.I) if cfg.get("include") else None
    exclude = re.compile(cfg["exclude"], re.I) if cfg.get("exclude") else None
    team = (cfg.get("team") or "").lower()

    jobs = []
    for row in rows or []:
        title = row.get("text") or ""
        categories = row.get("categories") or {}
        if team and (categories.get("team") or "").lower() != team:
            continue
        haystack = f"{title} | {categories.get('team') or ''} | {categories.get('department') or ''}"
        if include and not include.search(haystack):
            continue
        if exclude and exclude.search(haystack):
            continue
        parts = [row.get("descriptionBody") or row.get("description") or ""]
        for block in row.get("lists") or []:
            parts.append(f"<h3>{nz.clean_text(block.get('text'))}</h3><ul>{block.get('content') or ''}</ul>")
        description = nz.sanitize_html("\n".join(parts))
        plain = nz.html_to_text(description)
        pay = nz.find_pay_in_text(plain)
        posted = None
        if row.get("createdAt"):
            posted = dt.datetime.fromtimestamp(row["createdAt"] / 1000, dt.timezone.utc).date().isoformat()
        cities = categories.get("allLocations") or ([categories["location"]] if categories.get("location") else [])
        note = "Remote" if (row.get("workplaceType") or "") == "remote" else ", ".join(cities[:3])
        jobs.append(make_job(
            platform=platform,
            source_id=row.get("id") or title,
            title=re.sub(r"\s{2,}", " ", title),
            url=row.get("hostedUrl") or "",
            description_html=description,
            pay=pay,
            category_hint=categories.get("department") if categories.get("department") not in ("RWS", None) else "",
            location=geo.location_from_values([row.get("country")], note=note),
            commitment=categories.get("commitment") or "",
            posted_at=posted,
        ))
    return jobs
