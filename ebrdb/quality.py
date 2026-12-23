from datetime import date

from .config import OUT_DIR


def report(con, maps, counts, skipped, label=""):
    one = lambda sql: con.execute(sql).fetchone()[0]
    total = one("SELECT COUNT(*) FROM parcels_unified")
    pct = lambda n, d=total: f"{(100 * n / d):.1f}%" if d else "n/a"
    nulls = {c: one(f"SELECT COUNT(*) FROM parcels_unified WHERE {c} IS NULL")
             for c in ["owner_name_raw", "situs_address_clean", "assessed_value", "last_transfer_date"]}
    dups = one("SELECT COUNT(*) - COUNT(DISTINCT property_key) FROM parcels_unified")
    entities = one("SELECT COUNT(*) FROM parcels_unified WHERE owner_is_entity")
    raw_ent = one("SELECT COUNT(DISTINCT owner_name_raw) FROM parcels_unified WHERE owner_is_entity")
    grp_ent = one("SELECT COUNT(DISTINCT owner_cluster_id) FROM parcels_unified WHERE owner_is_entity")
    multi = one("""SELECT COUNT(*) FROM (SELECT owner_cluster_id FROM parcels_unified
                   WHERE owner_is_entity GROUP BY 1 HAVING COUNT(*) > 1)""")
    top = con.execute("""SELECT owner_group_name, COUNT(*) AS parcels, ROUND(SUM(assessed_value)) AS assessed
                         FROM parcels_unified WHERE owner_is_entity AND owner_group_name IS NOT NULL
                         GROUP BY 1 ORDER BY 2 DESC LIMIT 10""").fetchall()
    L = [f"# Data quality report {label}".strip(), f"Generated {date.today()}", "",
         "## Rows", f"- Raw tax roll lines: {counts.get('tax_roll', 0):,}",
         f"- Unified parcels (one per property, latest year): {total:,}",
         f"- Duplicate property keys in output: {dups:,} (should be 0)", "", "## Missing values"]
    L += [f"- {c}: {n:,} ({pct(n)})" for c, n in nulls.items()]
    L += ["", "## Joins"]
    if "adjudicated" in counts:
        adj_rows = one("SELECT COUNT(*) FROM adjudicated_flags")
        adj_hit = one("SELECT COUNT(*) FROM adjudicated_flags af JOIN parcels_base pb USING (property_key)")
        L.append(f"- Adjudicated properties matched to a parcel: {adj_hit:,} of {adj_rows:,} ({pct(adj_hit, adj_rows)})")
    else:
        L.append("- Adjudicated file not loaded")
    if "permits" in counts:
        perm_hit = one("SELECT COUNT(*) FROM parcels_unified WHERE permit_count > 0")
        L.append(f"- Parcels with at least one permit (matched by address): {perm_hit:,} ({pct(perm_hit)})")
        if not maps["tax_roll"].get("situs_address"):
            L.append("- WARNING: no street-address column found in the tax roll, so permits cannot be joined.")
    else:
        L.append("- Permits file not loaded")
    L += ["", "## Owner matching",
          f"- Parcels owned by entities (LLC, Inc, trust, etc.): {entities:,} ({pct(entities)})",
          f"- Distinct entity name spellings: {raw_ent:,}  ->  after merging: {grp_ent:,}",
          f"- Owner groups holding more than one parcel: {multi:,}",
          "- Borderline pairs for human review: outputs/owner_match_review.csv"]
    if skipped:
        L.append(f"- Skipped {len(skipped)} oversized name blocks (largest {max(n for _, n in skipped):,})")
    L += ["", "## Largest entity owners by parcel count", "| Owner group | Parcels | Total assessed value |", "|---|---|---|"]
    L += [f"| {n} | {p:,} | {a:,.0f} |" if a is not None else f"| {n} | {p:,} | n/a |" for n, p, a in top]
    text = "\n".join(L) + "\n"
    (OUT_DIR / "quality_report.md").write_text(text)
    return text
