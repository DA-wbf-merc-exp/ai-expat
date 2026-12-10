"""Turns whatever each platform publishes into one consistent job record.

Every job on the site has the same fields in the same order: pay, category,
who can apply, description, project length, hours per week and platform.
When a platform does not state something we say so rather than guess.
"""
from __future__ import annotations

import html
import re
from html.parser import HTMLParser

# --------------------------------------------------------------------------
# Categories
# --------------------------------------------------------------------------

CATEGORIES = [
    ("software", "Coding & Software"),
    ("data-ai", "Data Science & AI"),
    ("stem", "Science & Engineering"),
    ("medicine", "Medicine & Health"),
    ("legal", "Law & Legal"),
    ("finance", "Finance & Accounting"),
    ("business", "Business & Operations"),
    ("language", "Language & Translation"),
    ("writing", "Writing, Education & Humanities"),
    ("creative", "Design, Image & Video"),
    ("audio", "Audio & Voice"),
    ("data-collection", "Data Collection & Studies"),
    ("general", "Generalist & AI Evaluation"),
    ("other", "Trades & Other"),
]
CATEGORY_NAMES = dict(CATEGORIES)

_LANGUAGES = (
    "spanish|french|german|japanese|korean|arabic|hindi|portuguese|italian|mandarin|cantonese|chinese|dutch|"
    "polish|turkish|vietnamese|thai|indonesian|bahasa|bengali|urdu|tamil|telugu|marathi|gujarati|punjabi|"
    "kannada|malayalam|swedish|norwegian|danish|finnish|hebrew|russian|ukrainian|czech|slovak|greek|romanian|"
    "hungarian|bulgarian|serbian|croatian|bosnian|slovenian|tagalog|filipino|swahili|yoruba|hausa|igbo|"
    "amharic|zulu|afrikaans|malay|persian|farsi|catalan|assamese|nepali|sinhala|khmer|burmese|lao|"
    "kazakh|uzbek|azerbaijani|georgian|armenian|lithuanian|latvian|estonian|icelandic|welsh|irish|basque|galician"
)

# Format-driven categories are checked before anything else: a paid study aimed
# at accountants is still a study, not an accounting job.
_FORMAT_RULES = [
    ("data-collection", r"\b(paid (research )?stud(y|ies)|research stud(y|ies)|study participants?|paid survey|survey\b|"
                        r"interviews? on\b|video interviews?|ai-moderated interview|data collection|video recorder|"
                        r"photo (collection|submission)|recording contributor|participants?\b|homeowners?\b|"
                        r"per clip|your (arlo|ring|nest) camera|in-person (research|study|data))"),
    ("audio", r"\b(voice|audio|speech|transcri\w+|narrat\w+|voice[- ]?over|podcast|music|sound|singing|singer)\b"),
    ("general", r"\bgeneralists?\b"),
]

_TITLE_RULES = [
    ("medicine", r"\b(medic\w*|physician|doctor|nurs\w+|clinical|clinician|dermatolog\w+|cardiolog\w+|radiolog\w+|"
                 r"oncolog\w+|patholog\w+|neurolog\w+|pharmac\w+|dental|dentist|health\w*|sonograph\w+|surge\w+|"
                 r"psychiatr\w+|psycholog\w+|therap\w+|veterinar\w+|emergency medicine|pediatric\w*|ob-?gyn|"
                 r"anesthesi\w+|ophthalmolog\w+|biomedical|epidemiolog\w+|nutrition\w*|dietitian|inpatient|outpatient|"
                 r"hospital\w*|patient\w*|paramedic\w*|midwi\w+|radiograph\w+)\b"),
    ("legal", r"\b(legal|law|lawyer|attorney|paralegal|counsel|litigat\w+|patent|jurist|solicitor|barrister|"
              r"compliance|regulatory|customs)\b"),
    ("finance", r"\b(financ\w+|account\w+|audit\w*|tax|taxes|bank\w*|invest\w+|credit|actuar\w+|cfa|cpa|equity|"
                r"capital markets|trad(er|ing)|bookkeep\w+|insurance|underwrit\w+|econom\w+|wealth|treasury|"
                r"hedge fund|private equity|m&a|fp&a|billing|payroll|valuation|quant\w*)\b"),
    ("software", r"(\b(software|developer|programm\w+|coding|coder|code|swe|devops|backend|back-end|frontend|"
                 r"front-end|full[- ]?stack|python|java|javascript|typescript|rust|golang|sql|kotlin|swift|"
                 r"react|node\.?js|ruby|php|android|ios|cyber ?security|penetration|pentest\w*|web dev\w*|"
                 r"repos?|terminal|linux|kubernetes|cloud|embedded|firmware|qa engineer|sdet|git)\b|c\+\+|c#|\.net\b)"),
    ("data-ai", r"\b(data scien\w+|machine learning|ml|ai/ml|ml/ai|data analy\w+|statistic\w+|data engineer\w*|"
                r"llm|prompt engineer\w*|red[- ]?team\w*|ai research\w*|deep learning|nlp|computer vision|"
                r"analytics|data expert|benchmark\w*)\b"),
    ("stem", r"\b(math\w*|physic\w+|chemi\w+|biolog\w+|scien\w+|geolog\w+|astro\w+|bioinformatic\w*|genetic\w*|"
             r"genomic\w*|neurosci\w+|ecolog\w+|environmental|energy|drilling|reservoir|geophys\w+|"
             r"(mechanical|electrical|civil|aerospace|chemical|materials?|petroleum|structural|nuclear|"
             r"industrial|process|robotics|controls|rf|hardware|manufacturing|completions|subsurface) engineer\w*|"
             r"engineer\w*|robotic\w*|phd|ph\.d|stem|architect\w*|agronom\w+|metallurg\w+)\b"),
    ("language", r"\b(translat\w+|locali[sz]\w+|linguist\w*|language\w*|bilingual|multilingual|native speakers?|"
                 r"speakers?|" + _LANGUAGES + r")\b"),
    ("creative", r"\b(design\w*|illustrat\w+|photoshop|image\w*|video\w*|3d|2d|animat\w+|artist\w*|photograph\w+|"
                 r"visual\w*|ux|ui|graphic\w*|cad|bim|motion|cartoon\w*|film\w*|creative|fashion|"
                 r"cinematograph\w+|vfx|game|gaming|model(er|ler|ing))\b"),
    ("writing", r"\b(writ(er|ers|ing)|editor\w*|editing|copy\w*|journalis\w+|content|humanities|histor\w+|"
                r"philosoph\w+|literature|teach\w+|educat\w+|professor\w*|curriculum|instructional|sociolog\w+|"
                r"political science|poet\w*|librarian\w*|anthropolog\w+|communication\w*|proofread\w+|screenwrit\w+)\b"),
    ("business", r"\b(sales|sdr|bdr|marketing|recruit\w+|hr|human resources|operations|ops|supply chain|"
                 r"procurement|logistics|consult\w+|product manag\w+|project manag\w+|program manag\w+|"
                 r"customer|business|manage(r|ment)|strategy|real estate|retail|hospitality|executive\w*|"
                 r"analyst\w*|planner\w*|merchandis\w+|e-?commerce|pricing|category manager|store|"
                 r"entrepreneur\w*|founder\w*|administrat\w+|casino|travel|land)\b"),
    ("general", r"\b(generalist\w*|rater\w*|evaluat\w+|annotat\w+|label\w+|review\w*|ai trainer\w*|trainer\w*|"
                r"ai tutor\w*|tutor\w*|quality|moderat\w+|search|general|tasker\w*|contributor\w*|"
                r"smartphone|everyday|consumer\w*)\b"),
    ("other", r"\b(electrician\w*|plumb\w+|hvac|welder\w*|carpent\w+|mechanic\w*|technician\w*|construction|"
              r"trades?|chef|cook\w*|driver\w*|farmer\w*|pilot\w*|agricultur\w+)\b"),
]

# Category names used by the platforms themselves.
_HINT_RULES = [
    ("software", r"software|coding|cloud|infrastructure|devops|cyber"),
    ("data-ai", r"ml, data|data & ai|data-ai|data science|machine learning|\bai\b"),
    ("medicine", r"health|medic"),
    ("legal", r"legal|\blaw\b"),
    ("finance", r"financ|accounting"),
    ("language", r"linguist|language|translation|locali"),
    ("creative", r"design|\barts?\b|creative"),
    ("writing", r"education|humanities|writing"),
    ("stem", r"scien|engineering|\bstem\b"),
    ("business", r"business|sales|marketing|retail|hospitality|analyst|operations|product|management"),
    ("general", r"generalist"),
]

# A clear subject in the title outranks the platform's own (often broad) label.
_STRONG_TITLE = {"medicine", "legal", "finance", "software", "data-ai", "language", "creative"}

_FORMAT_RE = [(c, re.compile(p, re.I)) for c, p in _FORMAT_RULES]
_TITLE_RE = [(c, re.compile(p, re.I)) for c, p in _TITLE_RULES]
_HINT_RE = [(c, re.compile(p, re.I)) for c, p in _HINT_RULES]


def categorize(title: str, hint: str = "", tags: list[str] | None = None) -> str:
    """Pick one category from the title, the platform's own label and its tags."""
    title = title or ""
    for cat, rx in _FORMAT_RE:
        if rx.search(title):
            return cat
    from_title = next((cat for cat, rx in _TITLE_RE if rx.search(title)), None)
    if from_title in _STRONG_TITLE:
        return from_title
    for cat, rx in _HINT_RE:
        if hint and rx.search(hint):
            return cat
    if from_title:
        return from_title
    joined = " ".join(tags or [])
    if joined:
        for cat, rx in _TITLE_RE:
            if rx.search(joined):
                return cat
    return "other"


_GENERALIST_RE = re.compile(
    r"\b(generalist\w*|rater\w*|annotator\w*|no experience|native \w+ speakers?|native speakers?|participants?|"
    r"contributor\w*|survey|homeowners?|recorder|entry[- ]level|students?|everyday|consumers?|tasker\w*|"
    r"smartphone users?|beginner\w*|freshers?|anyone)\b", re.I)
_EXPERT_RE = re.compile(
    r"\b(expert\w*|specialist\w*|phd|ph\.d|md|senior|principal|staff|lead|engineer\w*|physician\w*|attorney\w*|"
    r"lawyer\w*|doctor\w*|professor\w*|scientist\w*|analyst\w*|cpa|cfa|licensed|professionals?|manager\w*|"
    r"director\w*|architect\w*|surgeon\w*|\w+ologist\w*|developer\w*|researcher\w*|postdoc\w*|sme|"
    r"electrician\w*|plumber\w*|technician\w*|mechanic\w*|welder\w*|pilot\w*|nurse\w*|chef\w*|"
    r"superintendent\w*|estimator\w*|auditor\w*|planner\w*|controller\w*|officer\w*)\b", re.I)
_STRONG_EXPERT_RE = re.compile(
    r"\b(experts?|sme|phd|ph\.d|md|senior|principal|licensed|certified|professionals?|engineers?|"
    r"physicians?|attorneys?|lawyers?|doctors?|professors?|scientists?)\b", re.I)
_OPEN_CATEGORIES = {"general", "data-collection", "audio"}
_EXPERT_CATEGORIES = {"software", "data-ai", "stem", "medicine", "legal", "finance"}


def level_for(title: str, category: str) -> str:
    """"generalist" (no specialist background needed) or "expert" (SME work)."""
    title = title or ""
    if _GENERALIST_RE.search(title):
        return "generalist"
    if category in _EXPERT_CATEGORIES:
        return "expert"
    if category in _OPEN_CATEGORIES:
        return "expert" if _STRONG_EXPERT_RE.search(title) else "generalist"
    return "expert" if _EXPERT_RE.search(title) else "generalist"


# --------------------------------------------------------------------------
# Pay
# --------------------------------------------------------------------------

PAY_UNITS = {"hr": "/hr", "task": "/task", "fixed": " one-time", "month": "/month", "year": "/year"}


def _money(value: float) -> str:
    if value is None:
        return ""
    if value >= 100 or float(value).is_integer():
        return f"${value:,.0f}"
    return f"${value:,.2f}"


def make_pay(low=None, high=None, unit: str = "hr", upto: bool = False) -> dict:
    """Build the pay record. `upto` marks a single figure as a ceiling ("Up to $80/hr")."""
    def num(v):
        try:
            v = float(v)
        except (TypeError, ValueError):
            return None
        return v if v > 0 else None

    low, high = num(low), num(high)
    if low is not None and high is not None and low > high:
        low, high = high, low
    if unit not in PAY_UNITS:
        unit = "hr"
    suffix = PAY_UNITS[unit]
    if low is None and high is None:
        return {"min": None, "max": None, "unit": None, "text": ""}
    if low is not None and high is not None and low != high:
        text = f"{_money(low)}–{_money(high)}{suffix}"
    elif upto or (low is None and high is not None):
        low = None if upto else low
        text = f"Up to {_money(high if high is not None else low)}{suffix}"
        if high is None:
            high = low
            low = None
    else:
        value = low if low is not None else high
        low = high = value
        text = f"{_money(value)}{suffix}"
    return {"min": low, "max": high, "unit": unit, "text": text}


_PAY_TEXT = re.compile(
    r"(?P<upto>up to\s*)?\$\s*(?P<a>\d[\d,]*(?:\.\d+)?)\s*(?P<k1>k)?"
    r"(?:\s*(?:-|–|—|to)\s*\$?\s*(?P<b>\d[\d,]*(?:\.\d+)?)\s*(?P<k2>k)?)?"
    r"\s*(?P<unit>/\s*(?:hr|hour|h)\b|per hour|an hour|hourly|/\s*task|per task|/\s*month|per month|"
    r"/\s*(?:yr|year)|per year|per clip|/\s*clip|per session|one-time)?", re.I)


def parse_pay_text(text: str | None, default_unit: str = "fixed") -> dict:
    """Read a pay figure out of free text such as "$15-20/hr" or "Up to $80/hr"."""
    if not text:
        return make_pay()
    m = _PAY_TEXT.search(text)
    if not m:
        return make_pay()

    def val(raw, k):
        if raw is None:
            return None
        v = float(raw.replace(",", ""))
        return v * 1000 if k else v

    a, b = val(m.group("a"), m.group("k1")), val(m.group("b"), m.group("k2"))
    unit_raw = (m.group("unit") or "").lower().replace(" ", "")
    if unit_raw in ("/hr", "/hour", "/h", "perhour", "anhour", "hourly"):
        unit = "hr"
    elif unit_raw in ("/task", "pertask", "perclip", "/clip", "persession"):
        unit = "task"
    elif unit_raw in ("/month", "permonth"):
        unit = "month"
    elif unit_raw in ("/yr", "/year", "peryear"):
        unit = "year"
    elif unit_raw == "one-time":
        unit = "fixed"
    else:
        unit = default_unit
    if b is None:
        return make_pay(None if m.group("upto") else a, a, unit, upto=bool(m.group("upto")))
    return make_pay(a, b, unit)


def find_pay_in_text(text: str | None) -> dict:
    """Pay quoted inside a description. Only figures with an explicit unit count,
    so a prize, bonus or example amount is never mistaken for the rate."""
    if not text:
        return make_pay()
    for m in _PAY_TEXT.finditer(text):
        if not m.group("unit"):
            continue
        pay = parse_pay_text(m.group(0))
        if pay["unit"] == "hr" and not (3 <= (pay["max"] or 0) <= 600):
            continue
        if pay["text"]:
            return pay
    return make_pay()


# --------------------------------------------------------------------------
# Project length and weekly hours (read from the description when not structured)
# --------------------------------------------------------------------------

_DUR_NUM = re.compile(
    r"(?<![\d$.])(\d{1,3})(?:\s*(?:-|–|—|to)\s*(\d{1,3}))?\s*\+?\s*[- ]?(day|week|month|year)s?\b", re.I)
_DUR_CTX = re.compile(
    r"duration|engagement|contract|project|initial|\bterm\b|timeline|commitment|expected to (?:run|last)|lasting|"
    r"\blasts?\b|length|period|extension|extend|ongoing for|runs? for|\bfor (?:the next|approximately|about|roughly|up to|at least)\b", re.I)
_DUR_BAD_AFTER = re.compile(
    r"^\W{0,3}(?:of\b|'?s? (?:of )?(?:experience|exp\b|professional|relevant|work|hands|industry|practice|post)|"
    r"experience|ago|old|per week|a week|each week|/ ?week|notice|trial)", re.I)
_DUR_BAD_BEFORE = re.compile(
    r"(?:within|every|past|last|previous|minimum of|at least|over|more than|\+)\s*$", re.I)


def _months(n: float, unit: str) -> float:
    return {"day": n / 30.0, "week": n / 4.345, "month": n, "year": n * 12.0}[unit]


def _bucket_for_months(months: float) -> str:
    if months < 1:
        return "lt1"
    if months <= 3:
        return "1to3"
    if months <= 6:
        return "3to6"
    return "6plus"


def make_duration(text: str = "", bucket: str | None = None) -> dict:
    return {"text": text, "bucket": bucket}


def duration_from_weeks(low, high=None) -> dict:
    high = high or low
    unit = "week" if low == 1 and high == 1 else "weeks"
    text = f"{low:g} {unit}" if low == high else f"{low:g}–{high:g} weeks"
    return make_duration(text, _bucket_for_months(_months(float(high), "week")))


def extract_duration(text: str | None) -> dict:
    """Find how long the project runs, e.g. "12 weeks" or "3–6 months"."""
    if not text:
        return make_duration()
    for m in _DUR_NUM.finditer(text):
        low = float(m.group(1))
        high = float(m.group(2)) if m.group(2) else low
        unit = m.group(3).lower()
        before = text[max(0, m.start() - 90):m.start()]
        after = text[m.end():m.end() + 45]
        if _DUR_BAD_AFTER.search(after) or _DUR_BAD_BEFORE.search(before):
            continue
        if not (_DUR_CTX.search(before) or _DUR_CTX.search(after[:30])):
            continue
        if unit == "year" and (high > 3 or "+" in text[m.start():m.end()]):
            continue  # almost always an experience requirement, not a contract length
        if high < low:
            low, high = high, low
        label_unit = unit if (low == high == 1) else unit + "s"
        label = f"{low:g} {label_unit}" if low == high else f"{low:g}–{high:g} {unit}s"
        if "+" in text[m.start():m.end()]:
            label = label.replace(" ", "+ ", 1) if low == high else label
        return make_duration(label, _bucket_for_months(_months(high, unit)))
    low_text = text.lower()
    nouns = r"(?:project|engagement|work|contract|collaboration|role|position|opportunity|assignment)"
    if re.search(r"\b(?:ongoing|long[- ]term),?\s+(?:[\w-]+,?\s+){0,2}" + nouns + r"\b|\bopen[- ]ended\b|"
                 r"\bno (?:fixed |set )?end date\b|\bindefinite\b", low_text) \
            and not re.search(r"no (?:minimum or )?ongoing commitment", low_text):
        return make_duration("Ongoing", "6plus")
    if re.search(r"\b(one[- ]time|single session|one[- ]off)\b", low_text):
        return make_duration("One-time task", "lt1")
    if re.search(r"\bshort[- ]term\b", low_text):
        return make_duration("Short-term", "1to3")
    return make_duration()


_HRS = r"(?:hours?|hrs?)"
_PER_WEEK = r"\s*(?:/|per|a|each|every)\s*(?:week|wk)"
_HOURS_RANGE = re.compile(r"(\d{1,2})\s*(?:-|–|—|to)\s*(\d{1,3})\+?\s*" + _HRS + _PER_WEEK, re.I)
_HOURS_MIN = re.compile(r"(?:at least|minimum(?: of)?|min\.?|a minimum of)\s*(\d{1,2})\+?\s*" + _HRS + _PER_WEEK, re.I)
_HOURS_MAX = re.compile(r"(?:up to|maximum(?: of)?|max\.?|no more than)\s*(\d{1,2})\s*" + _HRS + _PER_WEEK, re.I)
_HOURS_ONE = re.compile(r"(\d{1,2})(\+)?\s*" + _HRS + _PER_WEEK, re.I)
_HOURS_WEEKLY = re.compile(r"(\d{1,2})\s*(?:-|–|—|to)\s*(\d{1,3})\s*" + _HRS + r"\s*weekly", re.I)


def make_hours(low=None, high=None, text: str = "", bucket: str | None = None) -> dict:
    return {"min": low, "max": high, "text": text, "bucket": bucket}


def hours_from_number(value, commitment: str = "") -> dict:
    """Structured weekly hours, e.g. Mercor's hoursPerWeek."""
    try:
        value = int(value)
    except (TypeError, ValueError):
        return make_hours()
    if value <= 0:
        return make_hours()
    bucket = "20plus" if value >= 20 else "lt20"
    return make_hours(value, value, f"About {value} hrs/week", bucket)


def extract_hours(text: str | None) -> dict:
    """Find the weekly time commitment in a description."""
    if not text:
        return make_hours()
    m = _HOURS_RANGE.search(text) or _HOURS_WEEKLY.search(text)
    if m:
        low, high = int(m.group(1)), int(m.group(2))
        if 0 < low < high <= 80:
            bucket = "lt20" if high < 20 else ("20plus" if low >= 20 else "flexible")
            return make_hours(low, high, f"{low}–{high} hrs/week", bucket)
    m = _HOURS_MIN.search(text)
    if m and 0 < int(m.group(1)) <= 60:
        low = int(m.group(1))
        return make_hours(low, None, f"{low}+ hrs/week", "20plus" if low >= 20 else "flexible")
    m = _HOURS_MAX.search(text)
    if m and 0 < int(m.group(1)) <= 80:
        high = int(m.group(1))
        return make_hours(None, high, f"Up to {high} hrs/week", "lt20" if high < 20 else "flexible")
    m = _HOURS_ONE.search(text)
    if m and 0 < int(m.group(1)) <= 80:
        value = int(m.group(1))
        if m.group(2):
            return make_hours(value, None, f"{value}+ hrs/week", "20plus" if value >= 20 else "flexible")
        return make_hours(value, value, f"About {value} hrs/week", "20plus" if value >= 20 else "lt20")
    low_text = text.lower()
    if re.search(r"\bfull[- ]time\b", low_text) and not re.search(r"\bpart[- ]time\b", low_text):
        return make_hours(40, 40, "Full-time (about 40 hrs/week)", "20plus")
    if re.search(r"(flexible (?:hours|schedule|weekly hours|working hours)|set your own (?:hours|schedule)|"
                 r"work at your own pace|your own schedule|asynchronous|make your own hours)", low_text):
        return make_hours(None, None, "Flexible", "flexible")
    if re.search(r"\bpart[- ]time\b", low_text):
        return make_hours(None, None, "Part-time", "flexible")
    return make_hours()


# --------------------------------------------------------------------------
# Text and HTML
# --------------------------------------------------------------------------

_ALLOWED = {"p", "br", "ul", "ol", "li", "strong", "em", "h3", "h4", "a", "blockquote"}
_RENAME = {"b": "strong", "i": "em", "h1": "h3", "h2": "h3", "h5": "h4", "h6": "h4"}
_BLOCK_AS_P = {"div", "section", "article", "td", "tr", "table"}
_DROP_CONTENT = {"script", "style", "noscript", "iframe", "svg", "form", "button", "head", "template"}
_VOID = {"br"}
_BLOCKS = {"p", "ul", "ol", "h3", "h4", "blockquote"}
_INLINE_OR_TEXT = {"a", "strong", "em", "p", "h3", "h4"}
_BLOCK_START = re.compile(r"<(?:p|ul|ol|h3|h4|blockquote)\b")


class _Sanitizer(HTMLParser):
    """Allow-list HTML cleaner. Anything not on the list is reduced to its text."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip = 0
        self.stack: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in _DROP_CONTENT:
            self.skip += 1
            return
        if self.skip:
            return
        tag = _RENAME.get(tag, tag)
        if tag in _BLOCK_AS_P:
            self._break()
            return
        if tag not in _ALLOWED:
            return
        if tag in _BLOCKS and "p" in self.stack:
            # A paragraph cannot contain another block: close it first.
            while self.stack:
                top = self.stack.pop()
                self.out.append(f"</{top}>")
                if top == "p":
                    break
        if tag == "br":
            self.out.append("<br>")
            return
        if tag == "a":
            href = dict(attrs).get("href") or ""
            if not re.match(r"https?://", href, re.I):
                return
            self.out.append(f'<a href="{html.escape(href, quote=True)}" rel="nofollow noopener" target="_blank">')
            self.stack.append("a")
            return
        self.out.append(f"<{tag}>")
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in _DROP_CONTENT:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        tag = _RENAME.get(tag, tag)
        if tag in _BLOCK_AS_P:
            self._break()
            return
        if tag in _VOID or tag not in _ALLOWED:
            return
        if tag in self.stack:
            while self.stack:
                top = self.stack.pop()
                self.out.append(f"</{top}>")
                if top == tag:
                    break

    def _break(self):
        """A layout box starts or ends: finish any open inline run or paragraph so
        links and bold text never straddle two paragraphs."""
        while self.stack and self.stack[-1] in _INLINE_OR_TEXT:
            self.out.append(f"</{self.stack.pop()}>")
        # Inside a list or quote the box is just a line of the item, not a new paragraph.
        self.out.append(" " if self.stack else "\n\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(html.escape(data, quote=False))

    def result(self) -> str:
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        return "".join(self.out)


def sanitize_html(raw: str | None) -> str:
    """Return safe, simple HTML: paragraphs, lists, headings, bold and links only."""
    if not raw:
        return ""
    parser = _Sanitizer()
    parser.feed(raw)
    parser.close()
    text = parser.result()
    # Wrap loose text (outside any block element) in paragraphs.
    parts = re.split(r"\n\s*\n", text)
    blocks = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        first = _BLOCK_START.search(part)
        if first and first.start() == 0:
            blocks.append(part)
        elif re.match(r"<li\b", part):
            blocks.append(f"<ul>{part}</ul>")
        elif first:
            # Loose text followed by real blocks: only the loose part needs a paragraph.
            blocks.append(f"<p>{part[:first.start()].strip()}</p>")
            blocks.append(part[first.start():])
        else:
            blocks.append(f"<p>{part}</p>")
    out = "\n".join(blocks)
    out = re.sub(r"<a [^>]*>\s*</a>", "", out)
    out = re.sub(r"<(p|li|strong|em|h3|h4|ul|ol|blockquote)>\s*(?:<br>|&nbsp;|\s)*</\1>", "", out)
    out = re.sub(r"<p>\s*(?:<br>\s*)+", "<p>", out)
    out = re.sub(r"(?:<br>\s*){3,}", "<br><br>", out)
    return out.strip()


def _inline_md(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
                  lambda m: f'<a href="{html.escape(html.unescape(m.group(2)), quote=True)}" rel="nofollow noopener" target="_blank">{m.group(1)}</a>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"__(.+?)__", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    text = text.replace("\\-", "-").replace("\\.", ".").replace("\\*", "*").replace("\\_", "_").replace("\\&", "&amp;")
    return text


def markdown_to_html(md: str | None) -> str:
    """Small Markdown subset: headings, bullet and numbered lists, bold, italics, links."""
    if not md:
        return ""
    out: list[str] = []
    para: list[str] = []
    list_kind: str | None = None

    def flush_para():
        if para:
            out.append("<p>" + "<br>".join(para) + "</p>")
            para.clear()

    def close_list():
        nonlocal list_kind
        if list_kind:
            out.append(f"</{list_kind}>")
            list_kind = None

    lines = md.replace("\r\n", "\n").split("\n")
    for index, raw_line in enumerate(lines):
        line = raw_line.strip()
        if not line:
            flush_para()
            # A blank line only ends a list when the next real line is not another item.
            nxt = next((l.strip() for l in lines[index + 1:] if l.strip()), "")
            if list_kind and not re.match(r"([-*•+]|\d{1,2}[.)])\s+", nxt):
                close_list()
            continue
        heading = re.match(r"(#{1,6})\s+(.*)", line)
        bullet = re.match(r"[-*•+]\s+(.*)", line)
        numbered = re.match(r"\d{1,2}[.)]\s+(.*)", line)
        if heading:
            flush_para()
            close_list()
            tag = "h3" if len(heading.group(1)) <= 2 else "h4"
            out.append(f"<{tag}>{_inline_md(heading.group(2).strip('# '))}</{tag}>")
        elif bullet or numbered:
            flush_para()
            kind = "ul" if bullet else "ol"
            if list_kind != kind:
                close_list()
                out.append(f"<{kind}>")
                list_kind = kind
            out.append(f"<li>{_inline_md((bullet or numbered).group(1))}</li>")
        elif re.fullmatch(r"\*\*[^*]+\*\*:?", line):
            flush_para()
            close_list()
            out.append(f"<h4>{_inline_md(line.strip('*: '))}</h4>")
        else:
            close_list()
            para.append(_inline_md(line))
    flush_para()
    close_list()
    return "\n".join(out)


def text_to_html(text: str | None) -> str:
    """Plain text with blank-line paragraphs to HTML."""
    if not text:
        return ""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    return "\n".join("<p>" + html.escape(p, quote=False).replace("\n", "<br>") + "</p>" for p in paras)


def html_to_text(raw: str | None) -> str:
    if not raw:
        return ""
    text = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw)
    text = re.sub(r"(?i)<(br|/p|/li|/h\d|/div|/ul|/ol)\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t\xa0]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text)
    return text.strip()


def clean_text(text: str | None) -> str:
    return re.sub(r"\s+", " ", html.unescape(text or "")).strip()


_BOILERPLATE = re.compile(
    r"^(about (us|the (role|job|opportunity|project|company|study))|role overview|overview|job description|"
    r"description|the opportunity|summary|position|who we are|about \w+)\s*:?\s*", re.I)


def summarize(text: str | None, limit: int = 190) -> str:
    """One or two plain sentences for the job card."""
    text = clean_text(text)
    for _ in range(2):
        text = _BOILERPLATE.sub("", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    stop = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if stop > limit * 0.55:
        return cut[:stop + 1]
    return cut[:cut.rfind(" ")].rstrip(",;:—–- ") + "…"


def slugify(text: str, limit: int = 70) -> str:
    text = (text or "").lower()
    text = re.sub(r"[’'`]", "", text)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    if len(text) > limit:
        text = text[:limit].rsplit("-", 1)[0]
    return text or "job"


def iso_date(value: str | None) -> str | None:
    """Reduce assorted timestamp formats to YYYY-MM-DD."""
    if not value:
        return None
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", str(value))
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else None
