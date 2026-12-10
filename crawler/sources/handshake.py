"""Handshake AI: roles are listed on the public opportunities page, each with
its own public detail page."""
from __future__ import annotations

import html
import re

from .. import geo
from .. import normalize as nz
from ..base import make_job

LIST_URL = "https://joinhandshake.com/ai/opportunities"


def _texts(fragment: str) -> list[str]:
    return [t for t in (html.unescape(x).strip() for x in re.findall(r">([^<>]+)<", fragment)) if t]


def _between(text: str, start: str, end: str) -> str:
    a = text.find(start)
    if a < 0:
        return ""
    b = text.find(end, a)
    return text[a:b if b >= 0 else len(text)]


def _detail(http, url: str) -> dict:
    page = http.get(url)
    body = re.sub(r"(?is)<(script|style)\b.*?</\1>", "", page)
    heading = re.search(r">\s*(?:Opportunity\s+)?Overview\s*<", body)
    if not heading:
        return {"description_html": "", "facts": ""}
    start = body.rfind("<", 0, heading.start() + 1)
    end = len(body)
    for marker in ("The application process", "Work authorization information", "Frequently asked questions"):
        position = body.find(marker, heading.end())
        if position > 0:
            end = min(end, body.rfind("<", 0, position))
    description = nz.sanitize_html(body[start:end])
    description = re.sub(r"^\s*<(p|h3|h4)>\s*(?:<strong>)?\s*(?:Opportunity\s+)?Overview\s*(?:</strong>)?\s*</\1>\s*", "", description)
    header = nz.html_to_text(body[max(0, start - 6000):start])
    return {"description_html": description, "facts": header[-400:]}


def fetch(http, cfg, ctx):
    page = http.get(LIST_URL)
    cards = page.split('aria-label="cmsitem"')[1:]
    jobs, seen = [], set()
    for card in cards:
        link = re.search(r'data-framer-name="Link_Block"[^>]*href="\./opportunities/([^"]+)"', card) or \
            re.search(r'href="\./opportunities/([^"]+)"[^>]*data-framer-name="Link_Block"', card)
        if not link:
            continue
        slug = html.unescape(link.group(1))
        if slug in seen:
            continue
        seen.add(slug)
        head = _between(card, 'data-framer-name="Ai-Stack-Head"', 'data-framer-name="Ai-Stack-Lower"')
        head_texts = _texts(head)
        if not head_texts:
            continue
        title = head_texts[0]
        pay_text = next((t for t in head_texts[1:] if "$" in t), "")
        domain = " ".join(_texts(_between(card, 'data-framer-name="domain values"', 'aria-label="opportunity-salary"')))
        degrees = _texts(_between(card, 'data-framer-name="Degree_Filters_Opps"', 'data-framer-name="Buttons Stack"'))
        degrees = [d for d in degrees if d != "·"]

        url = f"{LIST_URL}/{slug}"
        detail = ctx.detail("handshake", slug, lambda u=url: _detail(http, u)) or {}
        description = detail.get("description_html") or ""
        # Drop the page's own "Overview" label and turn its bold lead-ins into headings.
        description = re.sub(r"^\s*<p>\s*<strong>\s*(?:Opportunity\s+)?Overview\s*</strong>\s*(?:</p>\s*)?(?=<p>|<ul>)", "", description)
        description = re.sub(r"<p>\s*<strong>([^<]{1,90})</strong>\s*(?:</p>\s*)?(?=<p>|<ul>|<ol>)", r"<h4>\1</h4>", description)
        plain = nz.html_to_text(description)

        codes = geo.countries_in_text(title)
        if not codes and re.search(r"\bUS work authorization\b|authorized to work in the (US|United States)", plain, re.I):
            codes = ["US"]
        regions = ["Europe"] if re.search(r"\((EU|Europe)\)", title) else []
        location = geo.location_from_values(codes + regions, note="Remote")

        hours = None
        facts = detail.get("facts") or ""
        if re.search(r"flexible hours", facts, re.I):
            hours = nz.make_hours(None, None, "Flexible", "flexible")

        jobs.append(make_job(
            platform="handshake",
            source_id=slug,
            title=title,
            url=url,
            description_html=description,
            summary="" if description else (("Open to " + ", ".join(degrees) + " holders. ") if degrees else ""),
            pay=nz.parse_pay_text(pay_text, default_unit="hr"),
            category_hint=domain,
            tags=degrees,
            location=location,
            hours=hours,
        ))
    return jobs
