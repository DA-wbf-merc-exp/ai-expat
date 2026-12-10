"""micro1: the public opportunities page loads its list from a JSON endpoint;
each role's full description lives on its own public job page."""
from __future__ import annotations

import re

from .. import geo
from .. import normalize as nz
from ..base import json_after, make_job, rsc_payload

LIST_URL = "https://prod-api.micro1.ai/api/v1/job/portal"
PAGE_SIZE = 100


def _description_from_page(page_html: str) -> dict:
    payload = rsc_payload(page_html)
    out = {"description_html": "", "location_name": "", "availability": ""}
    index = payload.find('"data":{"client_job_id"')
    data = json_after(payload[index:], '"data":') if index >= 0 else None
    if not isinstance(data, dict):
        return out
    out["location_name"] = nz.clean_text(data.get("location_name"))
    out["availability"] = nz.clean_text(data.get("required_availability"))
    description = data.get("job_description") or ""
    ref = re.fullmatch(r"\$([0-9a-f]+)", description)
    if ref:
        # Long text is stored as a separate row: "<id>:T<hex byte length>,<text>"
        raw = payload.encode("utf-8")
        m = re.search(rb"(?:^|\n)" + ref.group(1).encode() + rb":T([0-9a-f]+),", raw)
        description = ""
        if m:
            size = int(m.group(1), 16)
            description = raw[m.end():m.end() + size].decode("utf-8", errors="replace")
    out["description_html"] = nz.sanitize_html(description)
    return out


def fetch(http, cfg, ctx):
    rows, page, total = [], 1, None
    while True:
        data = http.post_json(
            f"{LIST_URL}?page={page}&limit={PAGE_SIZE}&keyword=",
            {"action": "get_all_jobs", "filters": {"type": ["EXPERT"]}},
            headers={"Origin": "https://www.micro1.ai", "Referer": "https://www.micro1.ai/"},
        )
        batch = data.get("data") or []
        total = data.get("total", total)
        rows.extend(batch)
        if not batch or (total is not None and len(rows) >= total) or page >= 30:
            break
        page += 1

    jobs, seen = [], set()
    for row in rows:
        job_id = row.get("job_id")
        if not job_id or job_id in seen:
            continue
        seen.add(job_id)
        url = f"https://jobs.micro1.ai/post/{job_id}"

        detail = ctx.detail("micro1", job_id, lambda u=url: _description_from_page(http.get(u)))
        rate = row.get("ideal_hourly_rate") or {}
        if rate.get("min") or rate.get("max"):
            pay = nz.make_pay(rate.get("min"), rate.get("max"), "hr")
        elif row.get("ideal_monthly_salary_min") or row.get("ideal_monthly_salary_max"):
            pay = nz.make_pay(row.get("ideal_monthly_salary_min"), row.get("ideal_monthly_salary_max"), "month")
        else:
            comp = row.get("ideal_yearly_compensation") or {}
            pay = nz.make_pay(comp.get("min"), comp.get("max"), "year") if isinstance(comp, dict) else nz.make_pay()

        title = row.get("job_name") or ""
        place = (detail or {}).get("location_name") or ""
        codes = geo.countries_in_text(place) or geo.countries_in_text(title)
        location = geo.location_from_values(codes, note=place or "Remote")
        skills = row.get("skills") or []
        description = (detail or {}).get("description_html") or ""
        jobs.append(make_job(
            platform="micro1",
            source_id=job_id,
            title=title,
            url=url,
            description_html=description,
            summary="" if description else ("Skills: " + ", ".join(skills) if skills else ""),
            pay=pay,
            category_hint=row.get("domain_slug") or "",
            tags=skills,
            location=location,
            commitment=(detail or {}).get("availability") or row.get("engagement_type") or "",
            posted_at=row.get("date_posted"),
            company=row.get("company_name") if not row.get("is_micro1_account") else "",
        ))
    return jobs
