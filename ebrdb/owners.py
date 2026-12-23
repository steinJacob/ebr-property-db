"""Owner-name cleaning and fuzzy clustering of entity names (LLC variants etc.)."""
import hashlib
from collections import defaultdict

import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process

from .config import AUTO_MERGE_SCORE, MAX_BLOCK_SIZE, REVIEW_SCORE
from .normalize import clean_owner, is_entity


def _cid(name: str) -> str:
    return "OWN_" + hashlib.md5(name.encode()).hexdigest()[:10]


def _digits(name: str) -> tuple:
    return tuple(sorted(t for t in name.split() if any(ch.isdigit() for ch in t)))


def build_owner_table(raw_counts: pd.DataFrame):
    """raw_counts: columns owner_raw, parcel_count.
    Returns (owners, review). Only entity-looking names are fuzzy-merged: merging people by
    similarity is too risky (two different 'John Smith's)."""
    df = raw_counts.copy()
    df["owner_clean"] = df["owner_raw"].map(clean_owner)
    df["is_entity"] = df["owner_clean"].map(is_entity)
    counts = df.groupby("owner_clean")["parcel_count"].sum().to_dict()

    ents = sorted(n for n in df.loc[df.is_entity, "owner_clean"].unique() if n)
    parent = {n: n for n in ents}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    blocks = defaultdict(list)
    for n in ents:
        blocks[n.replace(" ", "")[:6]].append(n)

    review, skipped = [], []
    for key, names in blocks.items():
        if len(names) < 2:
            continue
        if len(names) > MAX_BLOCK_SIZE:
            skipped.append((key, len(names)))
            continue
        scores = process.cdist(names, names, scorer=fuzz.token_sort_ratio,
                               score_cutoff=REVIEW_SCORE, dtype=np.uint8, workers=-1)
        ii, jj = np.nonzero(np.triu(scores, 1))
        for i, j in zip(ii, jj):
            a, b, s = names[i], names[j], int(scores[i, j])
            if _digits(a) != _digits(b):      # HOLDINGS 1 LLC != HOLDINGS 2 LLC
                continue
            if s >= AUTO_MERGE_SCORE:
                union(a, b)
            else:
                review.append({"name_a": a, "name_b": b, "score": s})

    groups = defaultdict(list)
    for n in ents:
        groups[find(n)].append(n)
    cluster_name = {}
    for members in groups.values():
        rep = sorted(members, key=lambda m: (-counts.get(m, 0), len(m), m))[0]
        for m in members:
            cluster_name[m] = rep

    df["cluster_name"] = df["owner_clean"].map(lambda n: cluster_name.get(n, n))
    df["owner_cluster_id"] = df["cluster_name"].map(lambda n: _cid(n) if n else None)
    owners = df[["owner_raw", "owner_clean", "is_entity", "owner_cluster_id", "cluster_name"]]

    rev = pd.DataFrame(review, columns=["name_a", "name_b", "score"])
    if len(rev):  # drop pairs that were merged anyway through a third name
        rev = rev[[cluster_name.get(a) != cluster_name.get(b) for a, b in zip(rev.name_a, rev.name_b)]]
        rev = rev.sort_values("score", ascending=False).reset_index(drop=True)
    return owners, rev, skipped
