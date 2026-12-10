"""Terac: opportunities are embedded in the public listing page; each
opportunity page carries a schema.org JobPosting block with the full text."""
from __future__ import annotations

import json

from .. import geo
from .. import normalize as nz
from ..base import job_posting_ld, make_job, rsc_payload

LIST_URL = "https://terac.com/opportunities"
_UNITS = {"HOURLY": "hr", "PER_TASK": "task", "ONE_TIME": "fixed"}


def _state(page_html: str) -> list:
    payload = rsc_payload(page_html)
    index = payload.find('"state":{"mutations":[],"queries":')
    if index < 0:
        raise ValueError("Terac listing data not found")
    start = payload.rfind("{", 0, index)
    obj, _ = json.JSONDecoder().raw_decode(payload[start:])
    return obj["state"]["queries"]


def _detail(http, url: str) -> dict:
    posting = job_posting_ld(http.get(url)) or {}
    countries = []
    requirements = posting.get("applicantLocationRequirements") or []
    if isinstance(requirements, dict):
        requirements = [requirements]
    for item in requirements:
        if isinstance(item, dict) and item.get("name"):
            countries.append(item["name"])
    return {"description_html": nz.sanitize_html(posting.get("description") or ""), "countries": countries}


def fetch(http, cfg, ctx):
    items, rates = [], {}
    for query in _state(http.get(LIST_URL)):
        data = query.get("state", {}).get("data")
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            items = data["items"]
        elif isinstance(data, list) and data and isinstance(data[0], dict) and "rateUsd" in data[0]:
            rates = {row["studyId"]: row for row in data}

    jobs = []
    for item in items:
        if item.get("listingStatus") != "PUBLISHED":
            continue
        token = item["token"]
        url = f"{LIST_URL}/{token}"
        rate = rates.get(item.get("studyId"), {})
        unit = _UNITS.get(rate.get("payRateFrequency") or item.get("payRateFrequency") or "", "fixed")
        pay = nz.make_pay(rate.get("rateUsd"), rate.get("rateUsd"), unit)

        detail = ctx.detail("terac", token, lambda u=url: _detail(http, u)) or {}
        title = item.get("title") or ""
        place = nz.clean_text(item.get("location"))
        values = geo.countries_in_text(title) or geo.countries_in_text(place) or detail.get("countries")
        note = place or ("Remote" if item.get("workMode") == "REMOTE" else "")
        location = geo.location_from_values(values, note=note)

        duration = None
        minutes = item.get("estimatedDurationMins")
        if minutes:
            label = f"About {minutes} minutes" if minutes < 90 else f"About {minutes / 60:g} hours"
            duration = nz.make_duration(label + " (one-time)", "lt1")

        description = detail.get("description_html") or nz.text_to_html(item.get("shortDescription"))
        jobs.append(make_job(
            platform="terac",
            source_id=token,
            title=title,
            url=url,
            description_html=description,
            summary=item.get("shortDescription") or "",
            pay=pay,
            tags=item.get("tags") or [],
            location=location,
            duration=duration,
            posted_at=item.get("publishedAt") or item.get("createdAt"),
            spots=item.get("spotsRemaining"),
        ))
    return jobs
