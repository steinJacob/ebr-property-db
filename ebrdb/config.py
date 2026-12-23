from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
SAMPLE_DIR = ROOT / "data" / "sample"
OUT_DIR = ROOT / "outputs"
DB_PATH = ROOT / "data" / "ebr.duckdb"
OVERRIDES_PATH = ROOT / "overrides.json"

# Socrata dataset ids on data.brla.gov. Every Socrata dataset exposes its full
# CSV at /api/views/<id>/rows.csv?accessType=DOWNLOAD.
SOURCES = {
    "tax_roll": {
        "file": "tax_roll.csv",
        "page": "https://data.brla.gov/d/myfc-nh6n",
        "csv": "https://data.brla.gov/api/v3/views/myfc-nh6n/export.csv?accessType=DOWNLOAD",
    },
    "adjudicated": {
        "file": "adjudicated.csv",
        "page": "https://data.brla.gov/d/a4h4-zi7e",
        "csv": "https://data.brla.gov/api/v3/views/a4h4-zi7e/export.csv?accessType=DOWNLOAD",
    },
    "permits": {
        "file": "permits.csv",
        "page": "https://data.brla.gov/d/7fq7-8j7r",
        "csv": "https://data.brla.gov/api/v3/views/7fq7-8j7r/export.csv?accessType=DOWNLOAD",
    },
}

# Fuzzy owner matching thresholds (0-100, rapidfuzz token_sort_ratio)
AUTO_MERGE_SCORE = 92   # merged automatically
REVIEW_SCORE = 85       # written to a review file, not merged
MAX_BLOCK_SIZE = 8000   # skip pathological blocks, and say so
