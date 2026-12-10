"""Builds the static website into dist/ from data/jobs.json and the config files.

    python build.py

Open dist/index.html through any web server (for example
`python -m http.server --directory dist`) to preview it.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import statistics
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from crawler import geo
from crawler.normalize import CATEGORIES, CATEGORY_NAMES

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
SITE = ROOT / "site"

LEVEL_NAMES = {"generalist": "Generalist", "expert": "Expert (SME)"}
GETTING_IN = {
    "open": ("Open", "Most people who complete the sign-up and a basic test get access."),
    "moderate": ("Moderate", "Expect a test or screening step; a good match usually gets through."),
    "selective": ("Selective", "Expect an interview or assessment; many applicants are not onboarded."),
    "very-selective": ("Very selective", "Only a small share of applicants are onboarded."),
}
DURATION_BUCKETS = [("lt1", "Less than 1 month"), ("1to3", "1 to 3 months"), ("3to6", "3 to 6 months"), ("6plus", "6+ months or ongoing")]
HOURS_BUCKETS = [("lt20", "Under 20 hrs/week"), ("20plus", "20+ hrs/week"), ("flexible", "Flexible")]
PAY_TYPES = [("hr", "Hourly"), ("task", "Per task"), ("fixed", "One-time payment")]
STATIC_FIRST_PAGE = 24


def load(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def add_query(url: str, suffix: str) -> str:
    """Append a referral parameter to a job link, keeping any existing query string."""
    suffix = suffix.strip().lstrip("?&")
    if not suffix:
        return url
    parts = urlsplit(url)
    query = f"{parts.query}&{suffix}" if parts.query else suffix
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))


def nice_date(iso: str | None) -> str:
    if not iso:
        return ""
    try:
        d = dt.date.fromisoformat(iso[:10])
    except ValueError:
        return ""
    return f"{d.day} {d.strftime('%b %Y')}"


def money(value: float) -> str:
    return f"${value:,.0f}" if value >= 10 or float(value).is_integer() else f"${value:,.2f}"


def hourly_value(job: dict) -> float | None:
    pay = job["pay"]
    if pay.get("unit") != "hr":
        return None
    low, high = pay.get("min"), pay.get("max")
    if low and high:
        return (low + high) / 2
    return high or low


def asset_version(generated: str) -> str:
    """Cache-buster for the CSS, JS and board data: changes whenever any of them does."""
    digest = hashlib.sha1(generated.encode("utf-8"))
    for path in sorted((SITE / "static").rglob("*")):
        if path.suffix in (".css", ".js"):
            digest.update(path.read_bytes())
    return digest.hexdigest()[:10]


def pay_stats(jobs: list[dict]) -> dict | None:
    values = [v for v in (hourly_value(j) for j in jobs) if v]
    if len(values) < 3:
        return None
    lows = [j["pay"]["min"] or j["pay"]["max"] for j in jobs if hourly_value(j)]
    highs = [j["pay"]["max"] or j["pay"]["min"] for j in jobs if hourly_value(j)]
    return {
        "count": len(values),
        "median": money(statistics.median(values)),
        "low": money(min(lows)),
        "high": money(max(highs)),
        "q1": money(statistics.quantiles(values, n=4)[0]),
        "q3": money(statistics.quantiles(values, n=4)[2]),
    }


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    site = load(ROOT / "config" / "site.json", {})
    platforms_cfg = load(ROOT / "config" / "platforms.json", {})
    referrals = load(ROOT / "config" / "referrals.json", {})
    data = load(ROOT / "data" / "jobs.json")
    if not data:
        print("data/jobs.json not found. Run:  python -m crawler.run")
        return 1

    base = (os.environ.get("BASE_PATH") or site.get("base_path") or "").rstrip("/")
    site_url = (os.environ.get("SITE_URL") or site.get("site_url") or "").rstrip("/")
    jobs = data["jobs"]
    generated = data.get("generated_at", "")
    updated = nice_date(generated)

    def url(path: str = "/") -> str:
        return f"{base}{path}"

    def referral(slug: str) -> dict:
        entry = referrals.get(slug) or {}
        return entry if isinstance(entry, dict) else {}

    # -- platforms ----------------------------------------------------------
    platforms = []
    by_platform: dict[str, list[dict]] = {}
    for job in jobs:
        by_platform.setdefault(job["platform"], []).append(job)
    for cfg in platforms_cfg.get("platforms", []):
        slug = cfg["slug"]
        own = by_platform.get(slug, [])
        ref = referral(slug)
        signup = (ref.get("signup_link") or "").strip()
        counts: dict[str, int] = {}
        for job in own:
            counts[job["category"]] = counts.get(job["category"], 0) + 1
        focus = [CATEGORY_NAMES[c] for c, _ in sorted(counts.items(), key=lambda kv: -kv[1])[:3]]
        label, meaning = GETTING_IN.get(cfg.get("getting_in", ""), ("Not rated", ""))
        platforms.append({
            **cfg,
            "jobs": own,
            "count": len(own),
            "focus": focus,
            "stats": pay_stats(own),
            "join_url": signup or cfg["url"],
            "join_is_referral": bool(signup),
            "getting_in_label": label,
            "getting_in_meaning": meaning,
            "has_feed": bool(cfg.get("source")),
            "status": data.get("sources", {}).get(slug, {}),
        })
    platform_by_slug = {p["slug"]: p for p in platforms}
    platforms.sort(key=lambda p: (-p["count"], p["name"].lower()))

    # -- jobs ---------------------------------------------------------------
    for job in jobs:
        platform = platform_by_slug.get(job["platform"], {"name": job["platform"], "slug": job["platform"]})
        ref = referral(job["platform"])
        suffix = (ref.get("job_link_suffix") or "").strip()
        signup = (ref.get("signup_link") or "").strip()
        if suffix:
            job["apply_url"], job["apply_is_referral"] = add_query(job["url"], suffix), True
        elif signup:
            job["apply_url"], job["apply_is_referral"] = signup, True
        else:
            job["apply_url"], job["apply_is_referral"] = job["url"], False
        job["platform_name"] = platform["name"]
        job["category_name"] = CATEGORY_NAMES.get(job["category"], "Other")
        job["level_name"] = LEVEL_NAMES.get(job["level"], "Generalist")
        job["date_text"] = nice_date(job.get("date"))
        location = job["location"]
        names = [geo.country_name(c) for c in location.get("countries", [])] + location.get("regions", [])
        job["open_to_full"] = "Worldwide" if location.get("worldwide") else ", ".join(names)
        job["page_url"] = url(f"/jobs/{job['slug']}/")

    def card(job: dict) -> dict:
        loc = job["location"]
        return {
            "i": job["slug"], "t": job["title"], "p": job["platform"], "c": job["category"], "l": job["level"],
            "pt": job["pay"]["text"], "pu": job["pay"]["unit"], "pn": job["pay"]["min"], "px": job["pay"]["max"],
            "w": 1 if loc.get("worldwide") else 0, "cc": loc.get("countries", []), "rg": loc.get("regions", []),
            "lt": loc.get("text", ""), "ln": loc.get("note", ""), "d": job.get("date", ""),
            "fs": 0 if job.get("posted_at") else 1,
            "dt": job["duration"]["text"], "db": job["duration"]["bucket"],
            "ht": job["hours"]["text"], "hb": job["hours"]["bucket"],
            "s": job["summary"], "sp": job.get("spots"), "n": job.get("variants", 1),
        }

    used_countries = sorted({c for j in jobs for c in j["location"].get("countries", [])}, key=geo.country_name)
    board = {
        "updated": generated,
        "categories": [{"id": c, "name": n} for c, n in CATEGORIES],
        "platforms": [{"id": p["slug"], "name": p["name"]} for p in platforms if p["count"]],
        "levels": [{"id": k, "name": v} for k, v in LEVEL_NAMES.items()],
        # Every country, so anyone can pick where they live (roles may be open to their region or worldwide).
        "countries": [{"id": c, "name": info["name"], "region": info["region"]}
                      for c, info in sorted(geo.BY_ISO2.items(), key=lambda kv: kv[1]["name"])],
        "durations": [{"id": k, "name": v} for k, v in DURATION_BUCKETS],
        "hours": [{"id": k, "name": v} for k, v in HOURS_BUCKETS],
        "payTypes": [{"id": k, "name": v} for k, v in PAY_TYPES],
        "jobs": [card(j) for j in jobs],
    }

    # -- headline numbers ---------------------------------------------------
    live_platforms = [p for p in platforms if p["count"]]
    overall = pay_stats(jobs)
    stats = {
        "jobs": len(jobs),
        "jobs_text": f"{len(jobs):,}",
        "platforms": len(live_platforms),
        "updated": updated,
        "overall": overall,
        "generalist": pay_stats([j for j in jobs if j["level"] == "generalist"]),
        "expert": pay_stats([j for j in jobs if j["level"] == "expert"]),
        "worldwide": sum(1 for j in jobs if j["location"].get("worldwide")),
        "countries": len(used_countries),
        "by_category": [
            {"id": c, "name": n, "count": sum(1 for j in jobs if j["category"] == c),
             "stats": pay_stats([j for j in jobs if j["category"] == c])}
            for c, n in CATEGORIES
        ],
    }

    # -- render -------------------------------------------------------------
    env = Environment(loader=FileSystemLoader(str(SITE / "templates")),
                      autoescape=select_autoescape(["html", "xml"]), trim_blocks=True, lstrip_blocks=True)
    env.globals.update(site=site, url=url, stats=stats, platforms=platforms, base=base, site_url=site_url,
                       categories=CATEGORIES, year=dt.date.today().year,
                       asset_version=asset_version(generated))
    env.filters["tojson_safe"] = lambda value: Markup(
        json.dumps(value, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--"))

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    shutil.copytree(SITE / "static", DIST / "static")

    pages: list[str] = []

    def write(path: str, template: str, **context):
        target = DIST / path.strip("/") / "index.html" if not path.endswith(".html") else DIST / path.strip("/")
        target.parent.mkdir(parents=True, exist_ok=True)
        canonical = (site_url + base + (path if not path.endswith("404.html") else "/")) if site_url else ""
        target.write_text(env.get_template(template).render(page_path=path, canonical=canonical, **context),
                          encoding="utf-8")
        if not path.endswith(".html"):
            pages.append(path)

    write("/", "index.html", first_jobs=jobs[:STATIC_FIRST_PAGE], active="jobs")
    write("/platforms/", "platforms.html", active="platforms")
    write("/guide/", "guide.html", active="guide")
    write("/404.html", "404.html", active="")
    for platform in platforms:
        latest = sorted(platform["jobs"], key=lambda j: j.get("date", ""), reverse=True)[:30]
        write(f"/platforms/{platform['slug']}/", "platform.html", platform=platform, latest=latest, active="platforms")
    for job in jobs:
        platform = platform_by_slug.get(job["platform"])
        related = [j for j in by_platform.get(job["platform"], []) if j["category"] == job["category"] and j is not job][:4]
        write(f"/jobs/{job['slug']}/", "job.html", job=job, platform=platform, related=related, active="jobs")

    (DIST / "data").mkdir(exist_ok=True)
    (DIST / "data" / "board.json").write_text(json.dumps(board, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (DIST / ".nojekyll").write_text("", encoding="utf-8")
    robots = "User-agent: *\nAllow: /\n"
    if site_url:
        robots += f"Sitemap: {site_url}{base}/sitemap.xml\n"
        today = dt.date.today().isoformat()
        entries = "".join(f"<url><loc>{site_url}{base}{p}</loc><lastmod>{today}</lastmod></url>" for p in pages)
        (DIST / "sitemap.xml").write_text(
            f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>',
            encoding="utf-8")
    (DIST / "robots.txt").write_text(robots, encoding="utf-8")

    with_referral = [slug for slug in referrals if not slug.startswith("_") and
                     (referral(slug).get("signup_link") or referral(slug).get("job_link_suffix"))]
    print(f"Built {len(pages)} pages into {DIST} ({len(jobs)} jobs, {len(live_platforms)} platforms with roles).")
    print("Referral links active for: " + (", ".join(with_referral) if with_referral else "none yet (config/referrals.json)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
