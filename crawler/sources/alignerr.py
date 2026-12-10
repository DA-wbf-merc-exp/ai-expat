"""Alignerr (Labelbox): the public jobs page pages through a JSON endpoint and
each role has a public detail page. The same role is often posted once per
city, so one detail page is read per role and identical roles are merged later."""
from __future__ import annotations

import re

from .. import geo
from .. import normalize as nz
from ..base import make_job, next_data

API_URL = "https://www.alignerr.com/api/jobs"
PAGE_SIZE = 60
MAX_ROWS = 1500


def _base(title: str) -> str:
    return re.sub(r"\s*\([^()]{2,40}\)\s*$", "", title or "").strip().lower()


def _detail(http, url: str) -> dict:
    job = next_data(http.get(url))["props"]["pageProps"].get("job") or {}
    markdown = re.sub(r"^\s*#\s+[^\n]*\n", "", job.get("longDescription") or "", count=1)
    return {
        "description_html": nz.markdown_to_html(markdown),
        "country": job.get("countryCode") or "",
        "posted": job.get("firstPostDate") or job.get("createdAt") or "",
    }


def fetch(http, cfg, ctx):
    rows, offset, total = [], 0, None
    limit = int(cfg.get("max_rows", MAX_ROWS))
    while offset < limit:
        data = http.get_json(f"{API_URL}?offset={offset}&limit={PAGE_SIZE}")
        batch = data.get("jobs") or []
        total = data.get("total", total)
        rows.extend(batch)
        offset += PAGE_SIZE
        if len(batch) < PAGE_SIZE or (total is not None and offset >= total):
            break

    # One detail page per distinct role (keyed by the lowest id so it is stable day to day).
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        if row.get("id"):
            groups.setdefault((_base(row.get("title")), row.get("pay")), []).append(row)

    jobs, seen = [], set()
    for members in groups.values():
        members.sort(key=lambda r: r["id"])
        lead = members[0]
        detail = ctx.detail("alignerr", lead["id"],
                            lambda u=f"https://www.alignerr.com/jobs/{lead['id']}": _detail(http, u)) or {}
        for row in members:
            if row["id"] in seen:
                continue
            seen.add(row["id"])
            title = row.get("title") or ""
            place = nz.clean_text(row.get("location"))
            codes = geo.countries_in_text(place) or geo.countries_in_text(title)
            if not codes and detail.get("country"):
                codes = [detail["country"]]
            summary = (row.get("description") or "").rstrip(". …") + "."
            jobs.append(make_job(
                platform="alignerr",
                source_id=row["id"],
                title=title,
                url=f"https://www.alignerr.com/jobs/{row['id']}",
                description_html=detail.get("description_html") or nz.text_to_html(summary),
                summary=summary,
                pay=nz.parse_pay_text(row.get("pay"), default_unit="hr"),
                category_hint=row.get("category") if row.get("category") not in ("General", None) else "",
                location=geo.location_from_values(codes, note=place),
                posted_at=detail.get("posted"),
            ))
    return jobs
