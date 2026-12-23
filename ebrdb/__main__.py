import argparse

from .config import RAW_DIR, SAMPLE_DIR


def main():
    ap = argparse.ArgumentParser(prog="ebrdb", description="Merge free EBR open data into one table.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("download", help="download the CSVs from data.brla.gov")
    d.add_argument("--only", nargs="*", choices=["tax_roll", "adjudicated", "permits"])
    sub.add_parser("inspect", help="show columns and how they were mapped")
    sub.add_parser("build", help="build the database and unified CSV from data/raw")
    sub.add_parser("demo", help="run the whole pipeline on built-in FAKE sample data")
    a = ap.parse_args()

    if a.cmd == "download":
        from .download import download
        download(a.only)
    elif a.cmd == "inspect":
        import duckdb
        from .columns import resolve
        from .config import SOURCES
        from .build import show_mapping
        con = duckdb.connect()
        for name, src in SOURCES.items():
            p = RAW_DIR / src["file"]
            if not p.exists():
                print(f"[{name}] {p.name} not found")
                continue
            cols = [r[0] for r in con.execute(
                f"DESCRIBE SELECT * FROM read_csv_auto('{p.as_posix()}', all_varchar=true, sample_size=2000)").fetchall()]
            print(f"\n[{name}] {len(cols)} columns: {cols}")
            show_mapping(name, resolve(name, cols))
    else:
        from .build import build
        from .quality import report
        if a.cmd == "demo":
            from .sample import make_sample
            make_sample(SAMPLE_DIR)
            res = build(SAMPLE_DIR, "(DEMO, FAKE DATA)")
        else:
            res = build(RAW_DIR)
        print("\n" + report(*res))
        print("Wrote outputs/parcels_unified.csv, outputs/quality_report.md, outputs/owner_match_review.csv")


main()
