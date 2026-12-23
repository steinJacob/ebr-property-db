"""Load the raw CSVs into DuckDB, clean them, join them, export one unified table."""
import duckdb
import pandas as pd

from .columns import resolve
from .config import DB_PATH, OUT_DIR, SOURCES
from .normalize import clean_address
from .owners import build_owner_table


def q(c):  # quote an identifier
    return '"' + c.replace('"', '""') + '"'


def num(c):
    return f"TRY_CAST(REPLACE(REPLACE({q(c)}, '$', ''), ',', '') AS DOUBLE)"


def dt(c):
    return (f"COALESCE(TRY_CAST(TRY_STRPTIME({q(c)}, '%m/%d/%Y %I:%M:%S %p') AS DATE), "
            f"TRY_CAST(TRY_STRPTIME({q(c)}, '%m/%d/%Y') AS DATE), TRY_CAST({q(c)} AS DATE))")


def key(c):  # property number -> digits only, no leading zeros
    return f"NULLIF(LTRIM(REGEXP_REPLACE(TRIM({q(c)}), '[^0-9]', '', 'g'), '0'), '')"


def load_raw(con, name, path):
    con.execute(f"""CREATE OR REPLACE TABLE raw_{name} AS
        SELECT * FROM read_csv_auto('{path.as_posix()}', all_varchar=true,
                                    ignore_errors=true, sample_size=20000)""")
    cols = [r[0] for r in con.execute(f"DESCRIBE raw_{name}").fetchall()]
    n = con.execute(f"SELECT COUNT(*) FROM raw_{name}").fetchone()[0]
    return cols, n


def show_mapping(name, mapping):
    print(f"\n[{name}] column mapping")
    for canon, actual in mapping.items():
        print(f"  {canon:<20} <- {actual if actual else '(not found, will be empty)'}")


def build(data_dir, label=""):
    OUT_DIR.mkdir(exist_ok=True)
    DB_PATH.parent.mkdir(exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    maps, counts = {}, {}

    for name, src in SOURCES.items():
        path = data_dir / src["file"]
        if not path.exists():
            if name == "tax_roll":
                raise SystemExit(f"Missing {path}. Run `python -m ebrdb download` first.")
            print(f"[{name}] {path.name} not found, skipping")
            continue
        cols, n = load_raw(con, name, path)
        maps[name] = resolve(name, cols)
        counts[name] = n
        show_mapping(name, maps[name])

    # ---- 1. parcels: one row per property, latest tax year -------------------------------
    m = maps["tax_roll"]
    opt = lambda canon, fn: fn(m[canon]) if m.get(canon) else "NULL"
    text = lambda c: f"NULLIF(TRIM({q(c)}), '')"
    year_expr = opt("tax_year", lambda c: f"TRY_CAST({q(c)} AS INTEGER)")
    where = (f"WHERE {year_expr} = (SELECT MAX({year_expr}) FROM raw_tax_roll)"
             if m["tax_year"] else "")
    transfer = opt("transfer_date", dt)
    con.execute(f"""
        CREATE OR REPLACE TABLE parcels_base AS
        SELECT {key(m['property_number'])} AS property_key,
               MAX({year_expr}) AS tax_year,
               MIN({text(m['taxpayer_name'])}) AS owner_raw,
               MIN({opt('mailing_addr1', text)}) AS mailing_addr1,
               MIN({opt('mailing_addr2', text)}) AS mailing_addr2,
               MIN({opt('mailing_addr3', text)}) AS mailing_addr3,
               MIN({opt('situs_address', text)}) AS situs_raw,
               SUM({opt('fair_market_value', num)}) AS fair_market_value,
               SUM({opt('assessed_value', num)}) AS assessed_value,
               {("STRING_AGG(DISTINCT " + text(m['structure_use']) + ", '; ')") if m['structure_use'] else "NULL"} AS structure_use,
               MAX({transfer}) AS last_transfer_date,
               ARG_MAX({opt('deed_number', text)}, {transfer}) AS deed_number,
               COUNT(*) AS assessment_lines
        FROM raw_tax_roll {where}
        GROUP BY 1 HAVING {key(m['property_number'])} IS NOT NULL
    """)
    
    # The Assessor stopped filling in PHYSICAL ADDRESS after the 2023 roll, so take each
    # property's most recent non-blank address from any year.
    if m["situs_address"]:
        con.execute(f"""
            CREATE OR REPLACE TABLE situs_latest AS
            SELECT {key(m['property_number'])} AS property_key,
                   ARG_MAX({text(m['situs_address'])}, {year_expr}) AS situs_raw
            FROM raw_tax_roll
            WHERE {text(m['situs_address'])} IS NOT NULL
              AND {key(m['property_number'])} IS NOT NULL
            GROUP BY 1""")
        con.execute("""UPDATE parcels_base SET situs_raw = s.situs_raw
                       FROM situs_latest s WHERE parcels_base.property_key = s.property_key""")

    # ---- 2. owners: clean + cluster --------------------------------------------------------
    raw_counts = con.execute("""SELECT owner_raw, COUNT(*) AS parcel_count FROM parcels_base
                                WHERE owner_raw IS NOT NULL GROUP BY 1""").df()
    owners, review, skipped = build_owner_table(raw_counts)
    con.register("owners_df", owners)
    con.execute("CREATE OR REPLACE TABLE owners AS SELECT * FROM owners_df")
    review.to_csv(OUT_DIR / "owner_match_review.csv", index=False)

    # ---- 3. addresses ----------------------------------------------------------------------
    addr_sources = ["SELECT situs_raw AS raw FROM parcels_base"]
    if "adjudicated" in maps and maps["adjudicated"]["address"]:
        addr_sources.append(f"SELECT {q(maps['adjudicated']['address'])} AS raw FROM raw_adjudicated")
    if "permits" in maps:
        addr_sources.append(f"SELECT {q(maps['permits']['address'])} AS raw FROM raw_permits")
    raw_addr = con.execute("SELECT DISTINCT raw FROM (" + " UNION ALL ".join(addr_sources) +
                           ") WHERE raw IS NOT NULL").df()
    raw_addr["clean"] = raw_addr["raw"].map(clean_address)
    con.register("addr_df", raw_addr)
    con.execute("CREATE OR REPLACE TABLE addr_map AS SELECT * FROM addr_df WHERE clean <> ''")

    # ---- 4. adjudicated flags + permit summary --------------------------------------------
    if "adjudicated" in maps:
        a = maps["adjudicated"]
        adate = dt(a["adjudication_date"]) if a["adjudication_date"] else "NULL"
        con.execute(f"""CREATE OR REPLACE TABLE adjudicated_flags AS
            SELECT {key(a['property_number'])} AS property_key, MAX({adate}) AS adjudication_date
            FROM raw_adjudicated GROUP BY 1 HAVING {key(a['property_number'])} IS NOT NULL""")
    else:
        con.execute("CREATE OR REPLACE TABLE adjudicated_flags(property_key VARCHAR, adjudication_date DATE)")

    if "permits" in maps:
        p = maps["permits"]
        pdate = dt(p["issue_date"]) if p["issue_date"] else "NULL"
        pval = num(p["project_value"]) if p["project_value"] else "NULL"
        con.execute(f"""CREATE OR REPLACE TABLE permit_summary AS
            SELECT am.clean AS address_clean, COUNT(*) AS permit_count,
                   MAX({pdate}) AS last_permit_date, SUM({pval}) AS permit_value_total
            FROM raw_permits r JOIN addr_map am ON am.raw = r.{q(p['address'])}
            GROUP BY 1""")
    else:
        con.execute("""CREATE OR REPLACE TABLE permit_summary(address_clean VARCHAR, permit_count BIGINT,
                       last_permit_date DATE, permit_value_total DOUBLE)""")

    # ---- 5. the unified template table ------------------------------------------------------
    con.execute("""
        CREATE OR REPLACE TABLE parcels_unified AS
        SELECT pb.property_key, pb.tax_year,
               pb.owner_raw AS owner_name_raw, o.owner_clean AS owner_name_clean,
               o.owner_cluster_id, o.cluster_name AS owner_group_name, o.is_entity AS owner_is_entity,
                CONCAT_WS(', ', pb.mailing_addr1, pb.mailing_addr2,
                    CASE WHEN CONTAINS(pb.mailing_addr2, pb.mailing_addr3)
                        THEN NULL ELSE pb.mailing_addr3 END) AS mailing_address,
               pb.situs_raw AS situs_address_raw, am.clean AS situs_address_clean,
               pb.fair_market_value, pb.assessed_value, pb.structure_use,
               pb.last_transfer_date, pb.deed_number, pb.assessment_lines,
               (af.property_key IS NOT NULL) AS is_adjudicated, af.adjudication_date,
               COALESCE(ps.permit_count, 0) AS permit_count, ps.last_permit_date, ps.permit_value_total
        FROM parcels_base pb
        LEFT JOIN owners o ON o.owner_raw = pb.owner_raw
        LEFT JOIN addr_map am ON am.raw = pb.situs_raw
        LEFT JOIN adjudicated_flags af ON af.property_key = pb.property_key
        LEFT JOIN permit_summary ps ON ps.address_clean = am.clean
    """)
    con.execute(f"COPY parcels_unified TO '{(OUT_DIR / 'parcels_unified.csv').as_posix()}' (HEADER, DELIMITER ',')")
    return con, maps, counts, skipped, label
