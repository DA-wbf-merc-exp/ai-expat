"""Mercor: listings are embedded in the public Explore page."""
from __future__ import annotations

import time

from .. import geo
from .. import normalize as nz
from ..base import make_job, next_data
from ..http import FetchError

EXPLORE_URL = "https://work.mercor.com/explore"
_UNITS = {"hourly": "hr", "per-task": "task", "one-time": "fixed", "monthly": "month", "yearly": "year", "annual": "year"}


def _load(http) -> tuple[list, dict]:
    data = next_data(http.get(EXPLORE_URL))
    props = (data.get("props") or {}).get("pageProps") or {}
    listings = []
    for query in (props.get("dehydratedState") or {}).get("queries") or []:
        found = ((query.get("state") or {}).get("data") or {}).get("listings")
        if found:
            listings = found
            break
    urls = {}
    for item in ((props.get("structuredData") or {}).get("itemList") or {}).get("itemListElement") or []:
        url = item.get("url", "")
        if "/jobs/" in url:
            urls[url.split("/jobs/")[1].split("/")[0]] = url
    return listings, urls


def fetch(http, cfg, ctx):
    # The page occasionally renders without its listings; a second request fixes it.
    listings, urls = [], {}
    for attempt in range(3):
        listings, urls = _load(http)
        if listings:
            break
        time.sleep(3 * (attempt + 1))
    if not listings:
        raise FetchError("Mercor explore page came back without listings")

    jobs = []
    for row in listings:
        if row.get("status") != "active" or row.get("isPrivate") or row.get("deletedAt") or row.get("disableApplications"):
            continue
        listing_id = row["listingId"]
        unit = _UNITS.get((row.get("payRateFrequency") or "hourly").lower(), "hr")
        pay = nz.make_pay(row.get("rateMin"), row.get("rateMax"), unit)

        place = nz.clean_text(row.get("location"))
        eligible = row.get("eligibleLocation") or row.get("eligibleResidenceLocation") or []
        if eligible:
            location = geo.location_from_values(eligible, note=place)
        else:
            location = geo.location_from_values(geo.countries_in_text(place), note=place)
            if not location["countries"] and place.lower() in ("remote", "remote (worldwide)", "worldwide", "global", "anywhere"):
                location["worldwide"] = True

        description = nz.markdown_to_html(row.get("description"))
        hours = nz.extract_hours(nz.html_to_text(description))
        if not hours["text"]:
            hours = nz.hours_from_number(row.get("hoursPerWeek"))
        jobs.append(make_job(
            platform="mercor",
            source_id=listing_id,
            title=row.get("title") or "",
            url=urls.get(listing_id) or f"https://work.mercor.com/jobs/{listing_id}",
            description_html=description,
            pay=pay,
            category_hint=row.get("listingDomain") or "",
            location=location,
            hours=hours,
            commitment=row.get("commitment") or "",
            posted_at=row.get("postedAt") or row.get("createdAt"),
            company=row.get("companyName") if row.get("companyBrandVisible") else "",
        ))
    return jobs
