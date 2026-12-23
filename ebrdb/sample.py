"""FAKE sample data so `python -m ebrdb demo` runs with no downloads.
Everything here is invented. Column headers are *guesses* at the real ones; the real
files are matched by ebrdb/columns.py."""
import csv
import random

STREETS = ["Main Street", "Perkins Road", "Florida Boulevard", "Airline Highway", "Government Street",
           "Bluebonnet Boulevard", "Siegen Lane", "Choctaw Drive", "Jefferson Highway", "Nicholson Drive"]
OWNERS = [("Acme Holdings", 6), ("River Bend Properties", 4), ("Capital City Investments", 5),
          ("Magnolia Realty Group", 3), ("Pelican Storage", 4)]
PEOPLE = ["SMITH JOHN A", "BROUSSARD MARIE", "LANDRY PAUL", "THIBODEAUX ANNE", "GAUTREAUX JAMES"]


def _variants(base, i):
    return [f"{base.upper()} LLC", f"{base.upper()}, L.L.C.", f"{base.upper()} LLC.", f"THE {base.upper()} LLC"][i % 4]


def make_sample(out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(7)
    rows, pnum = [], 1000
    owners = []
    for base, n in OWNERS:
        owners += [(_variants(base, i), True) for i in range(n)]
    owners.append(("ACME HOLDINGS 2 LLC", True))      # must NOT merge with ACME HOLDINGS LLC
    owners += [(p, False) for p in PEOPLE for _ in range(3)]
    for owner, _ in owners:
        for _ in range(rnd.randint(1, 3)):
            pnum += 1
            street = f"{rnd.randint(100, 9999)} {rnd.choice(STREETS)}"
            for year in (2024, 2025):
                for use in ("LAND", "WAREHOUSE") if rnd.random() < .5 else ("LAND",):
                    rows.append({"TAX YEAR": year, "PROPERTY NUMBER": f"{pnum:08d}",
                                 "TAXPAYER NAME": owner, "TAXPAYER ADDR 1": "PO BOX 123",
                                 "TAXPAYER ADDR 2": "BATON ROUGE LA", "TAXPAYER ADDR 3": "70801",
                                 "PHYSICAL ADDRESS": street.upper(),
                                 "FAIR MARKET VALUE": f"${rnd.randint(50, 900) * 1000:,}",
                                 "TOTAL ASSESSED VALUE": f"${rnd.randint(5, 90) * 1000:,}",
                                 "STRUCTURE USE": use,
                                 "TRANSFER DATE": f"{rnd.randint(1, 12)}/{rnd.randint(1, 28)}/{rnd.randint(2008, 2025)}",
                                 "DEED NUMBER": f"D{rnd.randint(10000, 99999)}"})
    with open(out_dir / "tax_roll.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

    latest = {r["PROPERTY NUMBER"]: r for r in rows if r["TAX YEAR"] == 2025}
    ids = sorted(latest)
    adj = rnd.sample(ids, 6)
    with open(out_dir / "adjudicated.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ASSESSMENT NUMBER", "ADDRESS", "ADJUDICATION DATE"])
        for pid in adj:
            w.writerow([pid.lstrip("0"), latest[pid]["PHYSICAL ADDRESS"].title(), "03/15/2024"])
        w.writerow(["99999999", "1 NOWHERE ST", "01/01/2024"])        # unmatched on purpose
    with open(out_dir / "permits.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["PERMIT NUMBER", "ADDRESS", "PERMIT TYPE", "ISSUE DATE", "PROJECT VALUE"])
        for i, pid in enumerate(rnd.sample(ids, 12)):
            a = latest[pid]["PHYSICAL ADDRESS"].title().replace("Street", "St").replace("Road", "Rd")
            w.writerow([f"P{i:05d}", f"{a}, Suite {i + 1}", "Commercial Remodel", "06/01/2025", rnd.randint(5, 80) * 1000])
