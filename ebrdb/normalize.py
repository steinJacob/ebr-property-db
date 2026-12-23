"""Cleaning rules for owner names and street addresses."""
import re

_LEGAL = [
    (r"\bL L C\b", "LLC"), (r"\bL L P\b", "LLP"), (r"\bL P\b", "LP"), (r"\bL T D\b", "LTD"),
    (r"\bINCORPORATED\b", "INC"), (r"\bCORPORATION\b", "CORP"), (r"\bCOMPANY\b", "CO"),
    (r"\bLIMITED\b", "LTD"), (r"\bPARTNERSHIP\b", "PARTNERSHIP"),
]
_NOISE = re.compile(r"\b(ET AL|ETAL|ETUX|ETVIR|ET UX|ET VIR)\b")
ENTITY_WORDS = {
    "LLC", "INC", "CORP", "CO", "LP", "LLP", "LTD", "TRUST", "BANK", "ASSOCIATION", "PARTNERSHIP",
    "HOLDINGS", "PROPERTIES", "INVESTMENTS", "ENTERPRISES", "CHURCH", "FOUNDATION", "REALTY",
    "DEVELOPMENT", "VENTURES", "GROUP", "PARTNERS", "CAPITAL", "MANAGEMENT", "FUND", "ESTATE",
    "PARISH", "CITY", "STATE", "UNITED", "ASSOC", "CLUB", "SCHOOL", "BOARD",
}


def clean_owner(name) -> str:
    """Uppercase, strip punctuation, standardise legal suffixes. Keeps the entity type
    (LLC vs INC) because they are legally different owners."""
    if name is None:
        return ""
    s = str(name).upper().replace("&", " AND ")
    s = re.sub(r"[.'’`]", "", s)
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    for pat, rep in _LEGAL:
        s = re.sub(pat, rep, s)
    s = _NOISE.sub(" ", s)
    s = re.sub(r"^THE ", "", s)
    return re.sub(r"\s+", " ", s).strip()


def is_entity(clean: str) -> bool:
    return any(t in ENTITY_WORDS for t in clean.split())


_SUFFIX = {
    "STREET": "ST", "AVENUE": "AVE", "ROAD": "RD", "DRIVE": "DR", "BOULEVARD": "BLVD",
    "HIGHWAY": "HWY", "LANE": "LN", "COURT": "CT", "CIRCLE": "CIR", "PARKWAY": "PKWY",
    "PLACE": "PL", "TERRACE": "TER", "TRAIL": "TRL", "SQUARE": "SQ", "FREEWAY": "FWY",
    "NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W",
}
_UNIT = re.compile(r"\b(STE|SUITE|APT|UNIT|BLDG|BUILDING|FL|FLOOR|RM|ROOM)\b.*$|#.*$")


def clean_address(addr) -> str:
    """Street line only: 1234 Main Street, Suite 200 -> 1234 MAIN ST"""
    if addr is None:
        return ""
    s = str(addr).upper().split(",")[0]
    s = _UNIT.sub(" ", s)
    s = re.sub(r"[.'’`]", "", s)
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    s = " ".join(_SUFFIX.get(t, t) for t in s.split())
    return s.strip()
