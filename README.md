# EBR Property Database

A small Python project built with assistance from Claude that merges free East Baton Rouge Parish open data (tax roll, adjudicated
properties, building permits) into **one clean parcel table**, with cleaned owner names, entity
(LLC) matching, and a data-quality report. Free sources only.

## Data sources (all free)

| Dataset | Page | Direct CSV |
|---|---|---|
| EBRP Tax Roll | https://data.brla.gov/d/myfc-nh6n | https://data.brla.gov/api/v3/views/myfc-nh6n/export.csv?accessType=DOWNLOAD |
| Adjudicated Property | https://data.brla.gov/d/a4h4-zi7e | https://data.brla.gov/api/v3/views/a4h4-zi7e/export.csv?accessType=DOWNLOAD |
| EBR Building Permits | https://data.brla.gov/d/7fq7-8j7r | https://data.brla.gov/api/v3/views/7fq7-8j7r/export.csv?accessType=DOWNLOAD |

Portal home: https://data.brla.gov. The tax roll covers 2015 onward and is large (millions of rows),
so the download can take a while. Only the latest tax year is used.

**Free sources for later versions:**
- Tax parcel polygons (map shapes): https://catalog.data.gov/dataset/tax-parcel-52918
- FDIC BankFind API (lenders, foreclosed property held by banks): https://api.fdic.gov/banks/docs/
- HMDA mortgage data (mostly residential and multifamily): https://ffiec.cfpb.gov/documentation/api/data-browser/
- Louisiana Secretary of State business search (who is behind an LLC, manual lookup):
  https://www.sos.la.gov/BusinessServices/SearchForLouisianaBusinessFilings/Pages/default.aspx
- EBR Sheriff foreclosure sales: https://foreclosure.ebrso.org/
- EBR Assessor: https://www.ebrpa.org/

## Setup

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run it

```bash
python -m ebrdb demo        # try it on built-in FAKE data, no downloads needed
python -m ebrdb download    # get the real CSVs into data/raw/
python -m ebrdb inspect     # IMPORTANT: check how real column headers were mapped
python -m ebrdb build       # build the database and outputs
python -m pytest            # run the tests
```

**Do `inspect` before `build`.** The real column headers on data.brla.gov could not be checked while
this was written, so the loader matches headers by likely names (`ebrdb/columns.py`). If `inspect`
shows a wrong or missing match, fix it in `overrides.json`:

```json
{"tax_roll": {"taxpayer_name": "TAXPAYER NAME", "situs_address": "PHYSICAL ADDRESS"}}
```

If the tax roll has no street-address column, permits can't be joined to parcels. The quality
report will say so.

## What you get (in `outputs/`)

- `parcels_unified.csv`: one row per property with owner raw/clean name, owner group id,
  mailing address, cleaned street address, values, last transfer, adjudicated flag, permit count.
- `quality_report.md`: row counts, missing values, join rates, how many owner spellings merged.
- `owner_match_review.csv`: borderline owner-name pairs (score 85-91) left for a human to decide.

The DuckDB file (`data/ebr.duckdb`) also keeps the intermediate tables, so you can query it:

```python
import duckdb
duckdb.connect("data/ebr.duckdb").sql("SELECT * FROM parcels_unified WHERE is_adjudicated").show()
```

## How it works

1. **Load** each CSV as text into DuckDB (nothing is converted until needed).
2. **Parcels:** keep the latest tax year and collapse the multiple assessment lines per property
   (land + each building) into one row; values are summed.
3. **Owners:** clean names (case, punctuation, `L.L.C.` to `LLC`, leading `THE`), then fuzzy-match
   *entity* names only (rapidfuzz). Scores of 92+ merge; 85-91 go to the review file. Names that
   differ in a number (`HOLDINGS 1 LLC` vs `HOLDINGS 2 LLC`) never merge. People are not fuzzy-matched
   because two different "John Smith"s would collide.
4. **Addresses:** standardized to a street line (`1234 Main Street, Suite 2` becomes `1234 MAIN ST`).
5. **Joins:** adjudicated properties join on property number (digits only, leading zeros removed);
   permits join on cleaned address.

## Known limits

- Owner matching is name-based. It cannot tell you who is *behind* an LLC; that needs Secretary of
  State filings.
- Permits join by address only, so a wrong or missing address means a missed match.
- The mortgage and lien records live in the Clerk of Court system, which is paid, so they are out of
  scope here.
- The data includes owners' names and mailing addresses. Keep it out of public repos (`.gitignore`
  already excludes `data/raw` and `outputs/`).
- Adjudication year exists only inside a free-text field 'LEGAL DESCRIPTION' and is not parsed
- If 2 or more parcels share the same address (ex. condo units), each gets the permit, skewing results.

## Results

- 209,443 parcels, one row per property, from millions of raw tax roll lines
- 97.9% of adjudicated properties matched to a parcel
- 76.8% of 145,811 building permits linked to a parcel by standardized address
- The discovery that the Assessor stopped filling in physical addresses after 2023

### Missing values
- owner_name_raw: 0 (0.0%)
- situs_address_clean: 3,529 (1.7%)
- assessed_value: 176 (0.1%)
- last_transfer_date: 209,441 (100.0%)

### Joins
- Adjudicated properties matched to a parcel: 10,118 of 10,333 (97.9%)
- Parcels with at least one permit (matched by address): 68,016 (32.5%)
- Parcels with a clean address with at least one permit (matched by address): 112,042 (76.8%)

## Next steps

- Add parcel polygons for map views
- Add FDIC lender data
- A Sheriff foreclosure scraper (if the site's terms allow)
- Add an incremental refresh instead of a full rebuild
