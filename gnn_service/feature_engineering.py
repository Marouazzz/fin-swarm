import hashlib
from typing import Dict, List, Tuple
import numpy as np
import pandas as pd

# Matches RGTAN cat_table vocab sizes in rgtan_S-FFSD.pth
CAT_VOCAB_LIMITS = {
    "target_id": 886,
    "location": 296,
    "tx_type": 166,
}

# Time windows (in time_step units) matching S-FFSD rolling feature engineering
TIME_WINDOWS = [1, 3, 5, 10, 20, 50, 100]
GROUP_COLS = ["source_id", "target_id", "location", "tx_type"]


def _encode_cat(value: str, vocab_size: int) -> int:
    """Deterministic hash encoding bounded to the checkpoint's embedding table size."""
    digest = hashlib.md5(str(value).encode("utf-8")).hexdigest()
    return int(digest, 16) % vocab_size


def _build_edges(df: pd.DataFrame) -> Tuple[List[int], List[int]]:
    """Connect transactions that share source_id, target_id, location, or tx_type."""
    n = len(df)
    if n <= 1:
        return [0], [0]

    src_list: List[int] = []
    dst_list: List[int] = []
    for col in GROUP_COLS:
        groups = df.groupby(col).indices
        for idxs in groups.values():
            if len(idxs) > 1:
                for i in range(len(idxs)):
                    for j in range(i + 1, len(idxs)):
                        u, v = int(idxs[i]), int(idxs[j])
                        src_list.extend([u, v])
                        dst_list.extend([v, u])

    # Fallback: ensure target (0) is connected to all neighbors if no shared attribute matched
    if not src_list:
        src_list = [0] * (n - 1) + list(range(1, n))
        dst_list = list(range(1, n)) + [0] * (n - 1)

    return src_list, dst_list


def _compute_node_features(df: pd.DataFrame) -> List[List[float]]:
    """Compute rolling time-window numerical features padded/sliced to 126 dims."""
    feats = []
    times = df["time_step"].to_numpy(dtype=np.float64)
    amounts = df["amount"].to_numpy(dtype=np.float64)

    for idx in range(len(df)):
        row_feats: List[float] = [float(amounts[idx]), float(times[idx])]
        t_cur = times[idx]

        for col in GROUP_COLS:
            val = df.iloc[idx][col]
            same_entity = (df[col] == val).to_numpy()
            for w in TIME_WINDOWS:
                mask = same_entity & (np.abs(times - t_cur) <= w)
                sub_amt = amounts[mask]
                if len(sub_amt) > 0:
                    row_feats.extend([
                        float(len(sub_amt)),
                        float(np.sum(sub_amt)),
                        float(np.mean(sub_amt)),
                        float(np.std(sub_amt)),
                    ])
                else:
                    row_feats.extend([0.0, 0.0, 0.0, 0.0])

        # Pad or trim to exact 126-dim input expected by rgtan_S-FFSD.pth
        if len(row_feats) < 126:
            row_feats.extend([0.0] * (126 - len(row_feats)))
        else:
            row_feats = row_feats[:126]
        feats.append(row_feats)

    return feats


def _compute_neigh_features(
    df: pd.DataFrame, edges_src: List[int], edges_dst: List[int]
) -> List[List[float]]:
    """Compute 6 risk-aware neighbor aggregation features per node."""
    n = len(df)
    adj: Dict[int, List[int]] = {i: [] for i in range(n)}
    for u, v in zip(edges_src, edges_dst):
        if u != v:
            adj[u].append(v)

    amounts = df["amount"].to_numpy(dtype=np.float64)
    labels = df["label"].to_numpy(dtype=np.int64)

    neigh_feats: List[List[float]] = []
    for i in range(n):
        nbrs = adj[i]
        if not nbrs:
            neigh_feats.append([0.0] * 6)
            continue
        nbr_lbls = labels[nbrs]
        nbr_amts = amounts[nbrs]
        neigh_feats.append([
            float(len(nbrs)),
            float(np.sum(nbr_lbls == 1)),   # fraud neighbors
            float(np.sum(nbr_lbls == 0)),   # legit neighbors
            float(np.sum(nbr_lbls == 2)),   # unlabeled neighbors
            float(np.mean(nbr_amts)),       # mean neighbor amount
            float(np.max(nbr_amts)),        # max neighbor amount
        ])

    return neigh_feats


def build_rgtan_inputs(target: dict, neighbors: List[dict]) -> dict:
    """Transform raw target + neighbor transaction dicts into RGTAN PredictRequest fields."""
    rows = [target] + neighbors
    df = pd.DataFrame(rows)
    df["label"] = df.get("label", 2)

    edges_src, edges_dst = _build_edges(df)
    node_features = _compute_node_features(df)
    cat_features = [
        [
            _encode_cat(r.get("target_id", ""), CAT_VOCAB_LIMITS["target_id"]),
            _encode_cat(r.get("location", ""), CAT_VOCAB_LIMITS["location"]),
            _encode_cat(r.get("tx_type", ""), CAT_VOCAB_LIMITS["tx_type"]),
        ]
        for r in rows
    ]
    neigh_features = _compute_neigh_features(df, edges_src, edges_dst)
    labels = [int(r.get("label", 2)) for r in rows]

    return {
        "num_nodes": len(rows),
        "edges_src": edges_src,
        "edges_dst": edges_dst,
        "node_features": node_features,
        "cat_features": cat_features,
        "neigh_features": neigh_features,
        "labels": labels,
        "target_node_idx": 0,
    }
