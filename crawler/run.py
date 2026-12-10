"""Daily crawl: collect open roles from every configured platform.

    python -m crawler.run                 crawl everything
    python -m crawler.run --only mercor   crawl one or more platforms (comma separated)

Output: data/jobs.json (read by build.py). If a platform cannot be reached,
yesterday's roles for that platform are kept so the board never goes empty.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib
import json
import re
import sys
import time
import traceback
from pathlib import Path

from . import geo
from . import normalize as nz
from .http import FetchError, Http

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
JOBS_FILE = DATA / "jobs.json"
STATE_FILE = DATA / "state.json"
CACHE_FILE = DATA / "cache" / "details.json"

# How many days a platform's roles are kept if it keeps failing.
STALE_DAYS = 5


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path: Path, value, compact: bool = False):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":") if compact else None,
                      indent=None if compact else 1)
    path.write_text(text + "\n", encoding="utf-8")


class Context:
    """Remembers job detail pages between runs so each one is fetched only once."""

    def __init__(self, cache: dict, budget: int, today: str):
        self.cache = cache
        self.budget = budget
        self.today = today
        self.used: set[str] = set()
        self.fetched = 0
        self.skipped = 0

    def detail(self, platform: str, key: str, loader):
        cache_key = f"{platform}:{key}"
        self.used.add(cache_key)
        entry = self.cache.get(cache_key)
        if entry is not None:
            return entry.get("data")
        if self.budget <= 0:
            self.skipped += 1
            return None
        self.budget -= 1
        try:
            data = loader()
        except FetchError as error:
            print(f"    detail failed for {cache_key}: {error}")
            return None
        except Exception as error:  # one odd page must not sink the whole platform
            print(f"    detail unreadable for {cache_key}: {type(error).__name__}: {error}")
            return None
        self.cache[cache_key] = {"fetched": self.today, "data": data}
        self.fetched += 1
        return data


# -- merging near-identical postings ------------------------------------------

_TRAILING_PAREN = re.compile(r"\s*\(([^()]{2,40})\)\s*$")


def _base_title(title: str, merge_all: bool) -> tuple[str, str]:
    """Split "Role (Dallas)" into ("Role", "Dallas") when the bracket is a place."""
    m = _TRAILING_PAREN.search(title)
    if not m:
        return title, ""
    inside = m.group(1).strip()
    is_place = bool(geo.lookup_country(inside) or geo.lookup_region(inside) or inside in ("EU", "UK", "US", "USA"))
    if is_place or merge_all:
        return title[:m.start()].strip(), inside
    return title, ""


def merge_variants(jobs: list[dict], merge_all: bool) -> list[dict]:
    """Collapse the same role posted once per city/country into a single job."""
    groups: dict[tuple, list[tuple[dict, str]]] = {}
    for job in jobs:
        base, place = _base_title(job["title"], merge_all)
        key = (base.lower(), job["pay"]["text"])
        groups.setdefault(key, []).append((job, place))
    merged = []
    for (_, _), members in groups.items():
        members.sort(key=lambda pair: pair[0]["id"])
        first, first_place = members[0]
        if len(members) == 1:
            merged.append(first)
            continue
        job = dict(first)
        job["title"] = _base_title(first["title"], merge_all)[0]
        location = first["location"]
        places = []
        for other, place in members:
            location = geo.merge_locations(location, other["location"])
            if place and place not in places and not geo.lookup_country(place):
                places.append(place)
        for _, place in members:
            code = geo.lookup_country(place) if place else None
            if code and code not in location["countries"]:
                location["countries"].append(code)
            region = geo.lookup_region(place) if place else None
            if region and region not in location["regions"]:
                location["regions"].append(region)
        location = geo.finish_location(location)
        if places:
            shown = ", ".join(places[:6]) + (f" +{len(places) - 6} more" if len(places) > 6 else "")
            location["note"] = f"Several versions of this role: {shown}"
        job["location"] = location
        job["variants"] = len(members)
        dates = [m[0]["posted_at"] for m in members if m[0].get("posted_at")]
        if dates:
            job["posted_at"] = max(dates)
        spots = [m[0]["spots"] for m in members if m[0].get("spots")]
        job["spots"] = sum(spots) if spots else None
        merged.append(job)
    return merged


def newest_first(jobs: list[dict]) -> list[dict]:
    """Newest first. Within one day platforms take turns, so a platform that
    posts a hundred roles at once does not fill the whole first screen."""
    days: dict[str, dict[str, list[dict]]] = {}
    for job in sorted(jobs, key=lambda j: j["id"]):
        days.setdefault(job["date"], {}).setdefault(job["platform"], []).append(job)
    ordered = []
    for day in sorted(days, reverse=True):
        queues = [days[day][platform] for platform in sorted(days[day])]
        while any(queues):
            for queue in queues:
                if queue:
                    ordered.append(queue.pop(0))
    return ordered


def assign_slugs(jobs: list[dict]):
    taken = set()
    for job in jobs:
        digest = hashlib.sha1(job["id"].encode("utf-8")).hexdigest()[:6]
        slug = f"{nz.slugify(job['title'], 60)}-{job['platform']}-{digest}"
        while slug in taken:
            digest = hashlib.sha1((slug + digest).encode("utf-8")).hexdigest()[:6]
            slug = f"{nz.slugify(job['title'], 60)}-{job['platform']}-{digest}"
        taken.add(slug)
        job["slug"] = slug


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Crawl AI training platforms for open roles.")
    parser.add_argument("--only", default="", help="comma-separated platform slugs to crawl")
    parser.add_argument("--max-details", type=int, default=900,
                        help="most job detail pages to fetch in one run (new jobs only)")
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between requests to one site")
    args = parser.parse_args(argv)

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    site = load_json(ROOT / "config" / "site.json", {})
    platforms = load_json(ROOT / "config" / "platforms.json", {}).get("platforms", [])
    previous = load_json(JOBS_FILE, {"jobs": [], "sources": {}})
    state = load_json(STATE_FILE, {"first_seen": {}})
    cache = load_json(CACHE_FILE, {})

    now = dt.datetime.now(dt.timezone.utc)
    today = now.date().isoformat()
    only = {s.strip() for s in args.only.split(",") if s.strip()}
    http = Http(site_url=site.get("site_url", ""), delay=args.delay)
    ctx = Context(cache, args.max_details, today)

    previous_by_platform: dict[str, list[dict]] = {}
    for job in previous.get("jobs", []):
        previous_by_platform.setdefault(job["platform"], []).append(job)

    all_jobs: list[dict] = []
    report: dict[str, dict] = {}
    for platform in platforms:
        slug, source = platform["slug"], platform.get("source")
        if not source:
            continue
        old_report = previous.get("sources", {}).get(slug, {})
        if only and slug not in only:
            all_jobs.extend(previous_by_platform.get(slug, []))
            if old_report:
                report[slug] = old_report
            continue
        started = time.monotonic()
        print(f"[{slug}] crawling ({source['type']}) ...", flush=True)
        try:
            module = importlib.import_module(f"crawler.sources.{source['type']}")
            cfg = dict(source, platform=slug)
            jobs = module.fetch(http, cfg, ctx)
            if not jobs:
                raise FetchError("no jobs returned")
            raw_count = len(jobs)
            jobs = merge_variants(jobs, bool(source.get("merge_variants")))
            report[slug] = {"ok": True, "count": len(jobs), "raw_count": raw_count, "updated": today, "error": ""}
            print(f"[{slug}] {len(jobs)} roles ({raw_count} postings) in {time.monotonic() - started:.0f}s", flush=True)
        except Exception as error:
            if not isinstance(error, FetchError):
                traceback.print_exc()
            last_good = old_report.get("updated") or ""
            age = (now.date() - dt.date.fromisoformat(last_good)).days if last_good else 999
            jobs = previous_by_platform.get(slug, []) if age <= STALE_DAYS else []
            report[slug] = {"ok": False, "count": len(jobs), "updated": last_good,
                            "error": f"{type(error).__name__}: {error}"[:300]}
            print(f"[{slug}] FAILED: {error} -> keeping {len(jobs)} roles from {last_good or 'nowhere'}", flush=True)
        all_jobs.extend(jobs)

    # Dates: use the platform's own posting date, else the day we first saw the role.
    first_seen = state.setdefault("first_seen", {})
    live_ids = set()
    for job in all_jobs:
        live_ids.add(job["id"])
        seen = first_seen.setdefault(job["id"], today)
        job["first_seen"] = seen
        job["date"] = job.get("posted_at") or seen
        job["location"]["text"] = geo.location_text(job["location"])
        job["location"]["names"] = [geo.country_name(c) for c in job["location"]["countries"]]
    state["first_seen"] = {k: v for k, v in first_seen.items() if k in live_ids}

    assign_slugs(all_jobs)
    all_jobs = newest_first(all_jobs)

    # Drop cached detail pages for roles that are gone (only for platforms crawled this run).
    crawled = {slug for slug, r in report.items() if r.get("ok") and (not only or slug in only)}
    for key in list(cache):
        if key.split(":", 1)[0] in crawled and key not in ctx.used:
            del cache[key]

    save_json(JOBS_FILE, {"generated_at": now.isoformat(timespec="seconds"), "sources": report, "jobs": all_jobs}, compact=True)
    save_json(STATE_FILE, state, compact=True)
    save_json(CACHE_FILE, cache, compact=True)

    ok = sum(1 for r in report.values() if r.get("ok"))
    print(f"\n{len(all_jobs)} roles from {ok}/{len(report)} platforms. "
          f"{http.requests} requests, {ctx.fetched} new detail pages"
          + (f", {ctx.skipped} detail pages left for the next run" if ctx.skipped else "") + ".")
    # Fail the run only if nothing at all could be collected.
    return 0 if all_jobs else 1


if __name__ == "__main__":
    raise SystemExit(main())
