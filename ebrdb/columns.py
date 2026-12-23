"""Column detection.

The exact column headers on data.brla.gov can change, so instead of hard-coding
them we match each canonical field against a list of likely header names.
Run `python -m ebrdb inspect` to see what was matched, and fix any miss in
overrides.json, e.g.:

    {"tax_roll": {"taxpayer_name": "TAXPAYER NAME"}}
"""
import json
import re

from .config import OVERRIDES_PATH


def norm_col(c: str) -> str:
    return re.sub(r"[^a-z0-9]", "", c.lower())


# canonical -> (aliases in priority order, required?, substrings that disqualify a loose match)
SPECS = {
    "tax_roll": {
        "tax_year": (["taxyear", "rollyear", "year"], False, []),
        "property_number": (["propertynumber", "assessmentnumber", "assessmentno", "propertyno",
                             "parcelnumber", "parcelid"], True, ["legacy", "old"]),
        "taxpayer_name": (["taxpayername", "taxpayer", "ownername", "owner"], True, ["addr"]),
        "mailing_addr1": (["taxpayeraddr1", "taxpayeraddress1", "mailingaddress1", "taxpayeraddress"], False, []), # added 'taxpayeraddress' (manually)
        "mailing_addr2": (["taxpayeraddr2", "taxpayeraddress2", "mailingaddress2", "taxpayersubaddress"], False, []), # added 'taxpayersubaddress' (manually)
        "mailing_addr3": (["taxpayeraddr3", "taxpayeraddress3", "mailingaddress3", "taxpayercitystatezip"], False, []), # added 'taxpayercitystatezip' (manually)
        "situs_address": (["physicaladdress", "situsaddress", "propertyaddress", "streetaddress",
                           "address", "location"], False, ["taxpayer", "mailing", "owner", "email"]),
        "fair_market_value": (["fairmarketvalue", "totalfairmarketvalue", "fmv", "marketvalue"], False, []),
        "assessed_value": (["totalassessedvalue", "assessedvalue", "totalassessed"], False, []),
        "structure_use": (["structureuse", "structureusage", "structureusedescription"], False, []),
        "transfer_date": (["transferdate", "dateoftransfer"], False, []),
        "deed_number": (["deednumber", "deedno", "deed"], False, []),
    },
    "adjudicated": {
        "property_number": (["propertynumber", "assessmentnumber", "assessmentno", "parcelnumber",
                             "parcelid", "propertyno"], True, ["legacy", "old"]),
        "address": (["physicaladdress", "situsaddress", "propertyaddress", "address"], False,
                    ["taxpayer", "mailing", "owner"]),
        "adjudication_date": (["adjudicationdate", "dateadjudicated", "saledate"], False, []),
    },
    "permits": {
        "address": (["address", "physicaladdress", "siteaddress", "projectaddress", "streetaddress"],
                    True, ["email", "contractor"]),
        "permit_number": (["permitnumber", "permitno", "permitid"], False, []),
        "permit_type": (["permittype", "permitclass", "type"], False, []),
        "issue_date": (["issuedate", "dateissued", "issueddate", "permitdate", "applicationdate"], False, []),
        "project_value": (["projectvalue", "valuation", "estimatedcost", "jobvalue", "declaredvalue"], False, []),
    },
}


def _overrides(source: str) -> dict:
    if OVERRIDES_PATH.exists():
        try:
            return json.loads(OVERRIDES_PATH.read_text()).get(source, {})
        except json.JSONDecodeError:
            raise SystemExit(f"{OVERRIDES_PATH} is not valid JSON")
    return {}


def resolve(source: str, columns: list[str]) -> dict:
    """Return {canonical: actual_column_or_None}. Raises if a required field is missing."""
    by_norm = {norm_col(c): c for c in columns}
    used, result = set(), {}
    over = _overrides(source)

    for canon, (aliases, required, exclude) in SPECS[source].items():
        found = None
        if canon in over:
            if over[canon] not in columns:
                raise SystemExit(f"overrides.json: column '{over[canon]}' not found for {source}.{canon}")
            found = over[canon]
        if not found:  # exact header match, in alias priority order
            for a in aliases:
                c = by_norm.get(a)
                if c and c not in used:
                    found = c
                    break
        if not found:  # loose match: alias contained in header; shortest header wins
            cands = []
            for n, c in by_norm.items():
                if c in used or any(x in n for x in exclude):
                    continue
                if any(len(a) >= 6 and a in n for a in aliases):
                    cands.append(c)
            if cands:
                found = min(cands, key=len)
        if found:
            used.add(found)
        result[canon] = found
        if required and not found:
            raise SystemExit(
                f"\nCould not find a column for '{canon}' in the {source} file.\n"
                f"Columns present: {columns}\n"
                f"Add a line to overrides.json, e.g. {{\"{source}\": {{\"{canon}\": \"<column name>\"}}}}\n")
    return result
