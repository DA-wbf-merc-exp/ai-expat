"""Turing: the public jobs page loads roles from a JSON endpoint."""
from __future__ import annotations

import re

from .. import geo
from .. import normalize as nz
from ..base import make_job

API_URL = "https://work.turing.com/api/jobs/all"
PAGE_SIZE = 50


def fetch(http, cfg, ctx):
    rows, page, total = [], 1, None
    while page <= 25:
        data = http.post_json(API_URL, {
            "searchQuery": "", "expertise": [], "location": [], "engagement": [], "paymentModel": [],
            "place": [], "priorityOnly": False, "recentOnly": False, "payMin": None, "payMax": None,
            "pageNumber": page, "pageSize": PAGE_SIZE, "sortingCriteria": "priority",
        }, headers={"Origin": "https://work.turing.com", "Referer": "https://work.turing.com/jobs"})
        batch = data.get("jobs") or []
        total = data.get("totalCount", total)
        rows.extend(batch)
        if not batch or (total is not None and len(rows) >= total):
            break
        page += 1

    jobs, seen = [], set()
    for row in rows:
        job_id = row.get("id")
        if job_id is None or job_id in seen:
            continue
        seen.add(job_id)
        title = row.get("title") or ""
        in_title = nz.parse_pay_text(title, default_unit="hr") if re.search(r"\$\s*\d", title) else None
        if in_title and in_title["text"]:
            pay = in_title
        elif (row.get("paymentModel") or "") == "per_task":
            pay = nz.make_pay(None, row.get("maxTaskRate"), "task", upto=True)
        else:
            pay = nz.make_pay(None, row.get("maxHourlyRate"), "hr", upto=True)

        places = row.get("places") or []
        note = "Remote" if (row.get("locationType") or "").lower() == "remote" else nz.clean_text(row.get("locationType"))
        location = geo.location_from_values(places, note=note)
        if not places:
            location = geo.location_from_values(geo.countries_in_text(title), note=note)

        jobs.append(make_job(
            platform="turing",
            source_id=str(job_id),
            title=re.sub(r"\s*\(\$[^)]*\)\s*", " ", title).strip(),
            url=f"https://work.turing.com/jobs?jobId={job_id}",
            description_html=nz.sanitize_html(row.get("description")),
            summary=row.get("oneLinerDescription") or "",
            pay=pay,
            category_hint=row.get("roleGroup") or "",
            tags=[s.get("skillName") for s in (row.get("skills") or []) if isinstance(s, dict)],
            location=location,
            commitment=row.get("engagementType") or "",
            posted_at=row.get("createdDate"),
        ))
    return jobs
