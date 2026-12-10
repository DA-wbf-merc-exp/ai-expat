"""Generic adapter for any company that hires through Workable.

Config: {"type": "workable", "account": "toloka-ai"}
Optional: "include" / "exclude" (regular expressions matched against the title
and department) to keep only AI-training gigs.
"""
from __future__ import annotations

import re

from .. import geo
from .. import normalize as nz
from ..base import make_job


def fetch(http, cfg, ctx):
    account = cfg["account"]
    platform = cfg["platform"]
    data = http.get_json(f"https://apply.workable.com/api/v1/widget/accounts/{account}?details=true")
    include = re.compile(cfg["include"], re.I) if cfg.get("include") else None
    exclude = re.compile(cfg["exclude"], re.I) if cfg.get("exclude") else None

    jobs = []
    for row in data.get("jobs") or []:
        title = row.get("title") or ""
        haystack = f"{title} | {row.get('department') or ''} | {row.get('function') or ''}"
        if include and not include.search(haystack):
            continue
        if exclude and exclude.search(haystack):
            continue
        places = row.get("locations") or [{"country": row.get("country"), "countryCode": row.get("countryCode"), "city": row.get("city")}]
        codes = [p.get("countryCode") or p.get("country") for p in places if p]
        cities = sorted({p.get("city") for p in places if p and p.get("city")})
        note = "Remote" if row.get("telecommuting") else ", ".join(cities[:3])
        description = nz.sanitize_html(row.get("description"))
        plain = nz.html_to_text(description)
        pay = nz.parse_pay_text(title) if "$" in title else nz.make_pay()
        if not pay["text"]:
                pay = nz.find_pay_in_text(plain)
        jobs.append(make_job(
            platform=platform,
            source_id=row.get("shortcode") or row.get("id") or title,
            title=title,
            url=row.get("url") or row.get("shortlink") or "",
            description_html=description,
            pay=pay,
            category_hint=row.get("department") or "",
            location=geo.location_from_values(codes, note=note),
            commitment=row.get("employment_type") or "",
            posted_at=row.get("published_on") or row.get("created_at"),
        ))
    return jobs
