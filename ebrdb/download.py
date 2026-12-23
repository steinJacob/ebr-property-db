import requests

from .config import RAW_DIR, SOURCES


def download(only=None):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for name, src in SOURCES.items():
        if only and name not in only:
            continue
        dest = RAW_DIR / src["file"]
        print(f"Downloading {name} -> {dest}\n  {src['csv']}")
        if name == "tax_roll":
            print("  (the tax roll covers 2015+ and is large; this can take several minutes)")
        with requests.get(src["csv"], stream=True, timeout=60) as r:
            r.raise_for_status()
            done = 0
            with open(dest, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
                    done += len(chunk)
                    print(f"\r  {done / 1e6:,.0f} MB", end="", flush=True)
        print("\n  done")
