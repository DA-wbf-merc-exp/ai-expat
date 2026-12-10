"""Country and region lookups used to normalise "who can apply" data.

Every source describes location differently (ISO-3 codes, country names,
continents, free text). Everything is reduced to ISO-2 country codes plus a
list of continent-level regions and a "worldwide" flag.
"""
from __future__ import annotations

import re

# ISO2|ISO3|Name|Continent
_TABLE = """
AF|AFG|Afghanistan|Asia
AL|ALB|Albania|Europe
DZ|DZA|Algeria|Africa
AD|AND|Andorra|Europe
AO|AGO|Angola|Africa
AG|ATG|Antigua and Barbuda|North America
AR|ARG|Argentina|South America
AM|ARM|Armenia|Asia
AU|AUS|Australia|Oceania
AT|AUT|Austria|Europe
AZ|AZE|Azerbaijan|Asia
BS|BHS|Bahamas|North America
BH|BHR|Bahrain|Asia
BD|BGD|Bangladesh|Asia
BB|BRB|Barbados|North America
BY|BLR|Belarus|Europe
BE|BEL|Belgium|Europe
BZ|BLZ|Belize|North America
BJ|BEN|Benin|Africa
BT|BTN|Bhutan|Asia
BO|BOL|Bolivia|South America
BA|BIH|Bosnia and Herzegovina|Europe
BW|BWA|Botswana|Africa
BR|BRA|Brazil|South America
BN|BRN|Brunei|Asia
BG|BGR|Bulgaria|Europe
BF|BFA|Burkina Faso|Africa
BI|BDI|Burundi|Africa
KH|KHM|Cambodia|Asia
CM|CMR|Cameroon|Africa
CA|CAN|Canada|North America
CV|CPV|Cape Verde|Africa
CF|CAF|Central African Republic|Africa
TD|TCD|Chad|Africa
CL|CHL|Chile|South America
CN|CHN|China|Asia
CO|COL|Colombia|South America
KM|COM|Comoros|Africa
CG|COG|Republic of the Congo|Africa
CD|COD|DR Congo|Africa
CR|CRI|Costa Rica|North America
CI|CIV|Ivory Coast|Africa
HR|HRV|Croatia|Europe
CU|CUB|Cuba|North America
CY|CYP|Cyprus|Europe
CZ|CZE|Czechia|Europe
DK|DNK|Denmark|Europe
DJ|DJI|Djibouti|Africa
DM|DMA|Dominica|North America
DO|DOM|Dominican Republic|North America
EC|ECU|Ecuador|South America
EG|EGY|Egypt|Africa
SV|SLV|El Salvador|North America
GQ|GNQ|Equatorial Guinea|Africa
ER|ERI|Eritrea|Africa
EE|EST|Estonia|Europe
SZ|SWZ|Eswatini|Africa
ET|ETH|Ethiopia|Africa
FJ|FJI|Fiji|Oceania
FI|FIN|Finland|Europe
FR|FRA|France|Europe
GA|GAB|Gabon|Africa
GM|GMB|Gambia|Africa
GE|GEO|Georgia|Asia
DE|DEU|Germany|Europe
GH|GHA|Ghana|Africa
GR|GRC|Greece|Europe
GD|GRD|Grenada|North America
GT|GTM|Guatemala|North America
GN|GIN|Guinea|Africa
GW|GNB|Guinea-Bissau|Africa
GY|GUY|Guyana|South America
HT|HTI|Haiti|North America
HN|HND|Honduras|North America
HK|HKG|Hong Kong|Asia
HU|HUN|Hungary|Europe
IS|ISL|Iceland|Europe
IN|IND|India|Asia
ID|IDN|Indonesia|Asia
IR|IRN|Iran|Asia
IQ|IRQ|Iraq|Asia
IE|IRL|Ireland|Europe
IL|ISR|Israel|Asia
IT|ITA|Italy|Europe
JM|JAM|Jamaica|North America
JP|JPN|Japan|Asia
JO|JOR|Jordan|Asia
KZ|KAZ|Kazakhstan|Asia
KE|KEN|Kenya|Africa
KI|KIR|Kiribati|Oceania
XK|XKX|Kosovo|Europe
KW|KWT|Kuwait|Asia
KG|KGZ|Kyrgyzstan|Asia
LA|LAO|Laos|Asia
LV|LVA|Latvia|Europe
LB|LBN|Lebanon|Asia
LS|LSO|Lesotho|Africa
LR|LBR|Liberia|Africa
LY|LBY|Libya|Africa
LI|LIE|Liechtenstein|Europe
LT|LTU|Lithuania|Europe
LU|LUX|Luxembourg|Europe
MO|MAC|Macau|Asia
MG|MDG|Madagascar|Africa
MW|MWI|Malawi|Africa
MY|MYS|Malaysia|Asia
MV|MDV|Maldives|Asia
ML|MLI|Mali|Africa
MT|MLT|Malta|Europe
MH|MHL|Marshall Islands|Oceania
MR|MRT|Mauritania|Africa
MU|MUS|Mauritius|Africa
MX|MEX|Mexico|North America
FM|FSM|Micronesia|Oceania
MD|MDA|Moldova|Europe
MC|MCO|Monaco|Europe
MN|MNG|Mongolia|Asia
ME|MNE|Montenegro|Europe
MA|MAR|Morocco|Africa
MZ|MOZ|Mozambique|Africa
MM|MMR|Myanmar|Asia
NA|NAM|Namibia|Africa
NR|NRU|Nauru|Oceania
NP|NPL|Nepal|Asia
NL|NLD|Netherlands|Europe
NZ|NZL|New Zealand|Oceania
NI|NIC|Nicaragua|North America
NE|NER|Niger|Africa
NG|NGA|Nigeria|Africa
KP|PRK|North Korea|Asia
MK|MKD|North Macedonia|Europe
NO|NOR|Norway|Europe
OM|OMN|Oman|Asia
PK|PAK|Pakistan|Asia
PW|PLW|Palau|Oceania
PS|PSE|Palestine|Asia
PA|PAN|Panama|North America
PG|PNG|Papua New Guinea|Oceania
PY|PRY|Paraguay|South America
PE|PER|Peru|South America
PH|PHL|Philippines|Asia
PL|POL|Poland|Europe
PT|PRT|Portugal|Europe
PR|PRI|Puerto Rico|North America
QA|QAT|Qatar|Asia
RO|ROU|Romania|Europe
RU|RUS|Russia|Europe
RW|RWA|Rwanda|Africa
KN|KNA|Saint Kitts and Nevis|North America
LC|LCA|Saint Lucia|North America
VC|VCT|Saint Vincent and the Grenadines|North America
WS|WSM|Samoa|Oceania
SM|SMR|San Marino|Europe
ST|STP|Sao Tome and Principe|Africa
SA|SAU|Saudi Arabia|Asia
SN|SEN|Senegal|Africa
RS|SRB|Serbia|Europe
SC|SYC|Seychelles|Africa
SL|SLE|Sierra Leone|Africa
SG|SGP|Singapore|Asia
SK|SVK|Slovakia|Europe
SI|SVN|Slovenia|Europe
SB|SLB|Solomon Islands|Oceania
SO|SOM|Somalia|Africa
ZA|ZAF|South Africa|Africa
KR|KOR|South Korea|Asia
SS|SSD|South Sudan|Africa
ES|ESP|Spain|Europe
LK|LKA|Sri Lanka|Asia
SD|SDN|Sudan|Africa
SR|SUR|Suriname|South America
SE|SWE|Sweden|Europe
CH|CHE|Switzerland|Europe
SY|SYR|Syria|Asia
TW|TWN|Taiwan|Asia
TJ|TJK|Tajikistan|Asia
TZ|TZA|Tanzania|Africa
TH|THA|Thailand|Asia
TL|TLS|Timor-Leste|Asia
TG|TGO|Togo|Africa
TO|TON|Tonga|Oceania
TT|TTO|Trinidad and Tobago|North America
TN|TUN|Tunisia|Africa
TR|TUR|Turkey|Asia
TM|TKM|Turkmenistan|Asia
TV|TUV|Tuvalu|Oceania
UG|UGA|Uganda|Africa
UA|UKR|Ukraine|Europe
AE|ARE|United Arab Emirates|Asia
GB|GBR|United Kingdom|Europe
US|USA|United States|North America
UY|URY|Uruguay|South America
UZ|UZB|Uzbekistan|Asia
VU|VUT|Vanuatu|Oceania
VE|VEN|Venezuela|South America
VN|VNM|Vietnam|Asia
YE|YEM|Yemen|Asia
ZM|ZMB|Zambia|Africa
ZW|ZWE|Zimbabwe|Africa
"""

_ALIASES = {
    "usa": "US", "u.s.": "US", "u.s.a.": "US", "us": "US", "united states of america": "US",
    "america": "US", "uk": "GB", "u.k.": "GB", "great britain": "GB", "britain": "GB",
    "england": "GB", "scotland": "GB", "wales": "GB", "uae": "AE", "korea": "KR",
    "republic of korea": "KR", "korea, republic of": "KR", "russian federation": "RU",
    "czech republic": "CZ", "türkiye": "TR", "turkiye": "TR", "viet nam": "VN",
    "cote d'ivoire": "CI", "côte d'ivoire": "CI", "the netherlands": "NL", "holland": "NL",
    "macao": "MO", "burma": "MM", "swaziland": "SZ", "cabo verde": "CV",
    "democratic republic of the congo": "CD", "congo": "CG", "the bahamas": "BS",
    "the gambia": "GM", "east timor": "TL", "brasil": "BR", "méxico": "MX",
    "people's republic of china": "CN", "mainland china": "CN", "hong kong sar": "HK",
}

REGIONS = ["Africa", "Asia", "Europe", "North America", "South America", "Oceania"]

_REGION_ALIASES = {
    "africa": "Africa", "asia": "Asia", "europe": "Europe", "north america": "North America",
    "south america": "South America", "latin america": "South America", "latam": "South America",
    "oceania": "Oceania", "australia and oceania": "Oceania", "apac": "Asia",
    "emea": "Europe", "eu": "Europe", "european union": "Europe", "western europe": "Europe",
    "eastern europe": "Europe", "middle east": "Asia", "southeast asia": "Asia",
}

_WORLDWIDE = {"worldwide", "global", "anywhere", "international", "all countries", "world"}

BY_ISO2: dict[str, dict] = {}
BY_ISO3: dict[str, str] = {}
BY_NAME: dict[str, str] = {}

for _line in _TABLE.strip().splitlines():
    _a2, _a3, _name, _cont = _line.split("|")
    BY_ISO2[_a2] = {"code": _a2, "name": _name, "region": _cont}
    BY_ISO3[_a3] = _a2
    BY_NAME[_name.lower()] = _a2
for _alias, _code in _ALIASES.items():
    BY_NAME[_alias] = _code


def country_name(code: str) -> str:
    return BY_ISO2.get(code, {}).get("name", code)


def country_region(code: str) -> str | None:
    return BY_ISO2.get(code, {}).get("region")


def lookup_country(value: str | None) -> str | None:
    """Resolve an ISO-2 code, ISO-3 code or country name to an ISO-2 code."""
    if not value:
        return None
    raw = value.strip()
    up = raw.upper()
    if len(up) == 2 and up in BY_ISO2:
        return up
    if len(up) == 3 and up in BY_ISO3:
        return BY_ISO3[up]
    return BY_NAME.get(raw.lower().strip(" .")) or None


def lookup_region(value: str | None) -> str | None:
    if not value:
        return None
    return _REGION_ALIASES.get(value.strip().lower())


def is_worldwide(value: str | None) -> bool:
    return bool(value) and value.strip().lower() in _WORLDWIDE


def empty_location() -> dict:
    return {"worldwide": False, "countries": [], "regions": [], "note": ""}


def location_from_values(values, note: str = "") -> dict:
    """Build a location record from a list of codes / names / regions."""
    loc = empty_location()
    loc["note"] = note or ""
    for value in values or []:
        if not value:
            continue
        if is_worldwide(str(value)):
            loc["worldwide"] = True
            continue
        code = lookup_country(str(value))
        if code:
            if code not in loc["countries"]:
                loc["countries"].append(code)
            continue
        region = lookup_region(str(value))
        if region and region not in loc["regions"]:
            loc["regions"].append(region)
    return finish_location(loc)


_COUNTRY_WORDS: list[tuple[re.Pattern, str]] = []


def _country_patterns():
    if not _COUNTRY_WORDS:
        names = sorted(BY_NAME.items(), key=lambda kv: -len(kv[0]))
        for name, code in names:
            if len(name) < 4 and name not in ("usa", "uk", "uae"):
                continue  # too ambiguous in free text ("us", "eu", ...)
            _COUNTRY_WORDS.append((re.compile(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", re.I), code))
        # Case-sensitive short forms that are safe as whole words.
        _COUNTRY_WORDS.append((re.compile(r"(?<![\w-])US(?![\w-])"), "US"))
        _COUNTRY_WORDS.append((re.compile(r"(?<![\w-])U\.S\.(?![\w])"), "US"))
        _COUNTRY_WORDS.append((re.compile(r"(?<![\w-])UK(?![\w-])"), "GB"))
    return _COUNTRY_WORDS


def countries_in_text(text: str | None) -> list[str]:
    """Find country mentions in a short piece of free text (a title or location line)."""
    if not text:
        return []
    found: list[tuple[int, str]] = []
    taken: list[tuple[int, int]] = []
    for pattern, code in _country_patterns():
        for m in pattern.finditer(text):
            if any(s < m.end() and m.start() < e for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            found.append((m.start(), code))
    out: list[str] = []
    for _, code in sorted(found):
        if code not in out:
            out.append(code)
    return out


def finish_location(loc: dict) -> dict:
    """Sort and de-duplicate a location record."""
    loc["countries"] = sorted(dict.fromkeys(loc.get("countries", [])), key=country_name)
    loc["regions"] = [r for r in REGIONS if r in set(loc.get("regions", []))]
    loc["note"] = (loc.get("note") or "").strip()
    return loc


def merge_locations(a: dict, b: dict) -> dict:
    out = empty_location()
    out["worldwide"] = bool(a.get("worldwide") or b.get("worldwide"))
    out["countries"] = list(a.get("countries", [])) + list(b.get("countries", []))
    out["regions"] = list(a.get("regions", [])) + list(b.get("regions", []))
    notes = [n for n in (a.get("note"), b.get("note")) if n]
    out["note"] = notes[0] if notes else ""
    return finish_location(out)


def location_text(loc: dict, limit: int = 3) -> str:
    """Short human label, e.g. "United States, Canada +4"."""
    if loc.get("worldwide"):
        return "Worldwide"
    names = [country_name(c) for c in loc.get("countries", [])] + list(loc.get("regions", []))
    if not names:
        return ""
    if len(names) <= limit:
        return ", ".join(names)
    return ", ".join(names[:limit]) + f" +{len(names) - limit}"
