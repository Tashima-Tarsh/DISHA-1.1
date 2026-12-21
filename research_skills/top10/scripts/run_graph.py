"""Chronological batter-bowler graph regression using PyTorch Geometric."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.dataset as ds
import torch
from torch import nn
from torch_geometric.data import Data
from torch_geometric.nn import GCNConv

from common import DELIVERIES, provenance, save

CUTOFF = "2025-01-01"


def load_deliveries():
    dataset = ds.dataset(DELIVERIES, format="parquet")
    columns = ["match_id", "match_date", "batter_id", "bowler_id", "batter_runs",
               "is_legal_ball", "super_over", "basic_valid", "player_ids_complete", "raw_match_type"]
    frame = dataset.to_table(columns=columns, filter=(
        ds.field("raw_match_type").isin(["T20", "IT20"])
        & ds.field("basic_valid") & ds.field("player_ids_complete")
        & ds.field("is_legal_ball") & ~ds.field("super_over")
    )).to_pandas()
    frame["match_date"] = frame.match_date.astype(str)
    return frame


def aggregate(frame):
    result = frame.groupby(["batter_id", "bowler_id"], as_index=False).agg(
        batter_runs=("batter_runs", "sum"), legal_balls=("batter_runs", "size"),
        match_dates=("match_date", lambda values: sorted(set(values))),
        match_ids=("match_id", "nunique"),
    )
    result["rate"] = result.batter_runs / result.legal_balls
    return result


def main():
    torch.manual_seed(42)
    np.random.seed(42)
    raw = load_deliveries()
    train = aggregate(raw[raw.match_date < CUTOFF])
    test = aggregate(raw[raw.match_date >= CUTOFF])
    test = test[test.legal_balls >= 5].copy()
    # Stable identities, with historical edges only. Test node features are frozen.
    batters = sorted(set(train.batter_id) | set(test.batter_id))
    bowlers = sorted(set(train.bowler_id) | set(test.bowler_id))
    bmap = {pid: i for i, pid in enumerate(batters)}
    pmap = {pid: len(batters) + i for i, pid in enumerate(bowlers)}
    num_nodes = len(batters) + len(bowlers)
    edge_index = torch.tensor([
        [bmap[row.batter_id] for row in train.itertuples()],
        [pmap[row.bowler_id] for row in train.itertuples()],
    ], dtype=torch.long)
    # Include reverse edges for undirected bipartite message passing.
    edge_index = torch.cat([edge_index, edge_index.flip(0)], dim=1)
    train_pairs = set(zip(train.batter_id, train.bowler_id))
    degrees = np.zeros(num_nodes)
    for row in train.itertuples():
        degrees[bmap[row.batter_id]] += row.legal_balls
        degrees[pmap[row.bowler_id]] += row.legal_balls
    features = np.zeros((num_nodes, 6), dtype=float)
    batter_stats = train.groupby("batter_id").agg(edges=("rate", "size"), balls=("legal_balls", "sum"), runs=("batter_runs", "sum"))
    bowler_stats = train.groupby("bowler_id").agg(edges=("rate", "size"), balls=("legal_balls", "sum"), runs=("batter_runs", "sum"))
    for i, pid in enumerate(batters):
        stats = batter_stats.get(pid)
        if stats is not None:
            features[i] = [np.log1p(stats.edges), np.log1p(stats.balls), stats.runs / max(1, stats.balls),
                           np.log1p(degrees[i]), float(pid in set(test.batter_id)), 0]
    for i, pid in enumerate(bowlers):
        stats = bowler_stats.get(pid)
        if stats is not None:
            features[len(batters) + i] = [np.log1p(stats.edges), np.log1p(stats.balls), stats.runs / max(1, stats.balls),
                                          np.log1p(degrees[len(batters) + i]), 0, 1]
    x = torch.tensor(features, dtype=torch.float32)
    data = Data(x=x, edge_index=edge_index)
    data.validate(raise_on_error=True)
    edges = [(bmap[row.batter_id], pmap[row.bowler_id]) for row in train.itertuples()]
    y = torch.tensor(train.rate.to_numpy(dtype=float), dtype=torch.float32)
    edge_tensor = torch.tensor(edges, dtype=torch.long)
    global_mean = float(train.batter_runs.sum() / train.legal_balls.sum())

    class GraphModel(nn.Module):
        def __init__(self):
            super().__init__()
            self.conv1 = GCNConv(6, 32)
            self.conv2 = GCNConv(32, 16)
            self.predict = nn.Linear(2 * 16, 1)

        def forward(self, x, edge_index, pairs):
            z = torch.relu(self.conv1(x, edge_index))
            z = torch.relu(self.conv2(z, edge_index))
            return self.predict(torch.cat([z[pairs[:, 0]], z[pairs[:, 1]]], dim=1)).squeeze(-1)

    model = GraphModel()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.01, weight_decay=1e-4)
    best = None
    best_loss = float("inf")
    for epoch in range(1, 61):
        optimizer.zero_grad()
        prediction = model(data.x, data.edge_index, edge_tensor)
        loss = torch.mean((prediction - y) ** 2)
        loss.backward()
        optimizer.step()
        if float(loss) < best_loss:
            best_loss = float(loss)
            best = {k: v.detach().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best)
    model.eval()
    with torch.no_grad():
        z = torch.relu(model.conv1(data.x, data.edge_index))
        z = torch.relu(model.conv2(z, data.edge_index))
    pairs = torch.tensor([(bmap[row.batter_id], pmap[row.bowler_id]) for row in test.itertuples()], dtype=torch.long)
    with torch.no_grad():
        prediction = model.predict(torch.cat([z[pairs[:, 0]], z[pairs[:, 1]]], dim=1)).squeeze(-1).numpy()
    actual = test.rate.to_numpy(dtype=float)
    balls = test.legal_balls.to_numpy(dtype=float)
    known = np.array([(row.batter_id, row.bowler_id) in train_pairs for row in test.itertuples()])
    train_pair_rate = {(row.batter_id, row.bowler_id): row.rate for row in train.itertuples()}
    prior = np.array([train_pair_rate[(row.batter_id, row.bowler_id)] if (row.batter_id, row.bowler_id) in train_pairs else np.nan for row in test.itertuples()])
    player_stats = train.groupby("batter_id").agg(balls=("legal_balls", "sum"), runs=("batter_runs", "sum"))
    player_prior = np.array([
        player_stats.loc[row.batter_id].runs / player_stats.loc[row.batter_id].balls
        if row.batter_id in player_stats.index else np.nan
        for row in test.itertuples()
    ])
    prior = np.where(np.isnan(prior), np.nan_to_num(player_prior, nan=global_mean), prior)
    player_prior = np.where(np.isnan(player_prior), global_mean, player_prior)

    def metric(pred):
        error = pred - actual
        weights = balls / balls.sum()
        return {"pairs": len(actual), "legal_balls": int(balls.sum()),
                "mae_unweighted": float(np.abs(error).mean()),
                "rmse_unweighted": float(np.sqrt(np.square(error).mean())),
                "mae_ball_weighted": float(np.sum(weights * np.abs(error))),
                "rmse_ball_weighted": float(np.sqrt(np.sum(weights * np.square(error)))),
                "bias_unweighted": float(error.mean())}

    report = {
        "schema": "disha.top10.graph-evaluation.v1",
        "status": "IMPROVES_HISTORICAL_PAIR_BASELINE" if metric(prediction)["mae_ball_weighted"] < metric(prior)["mae_ball_weighted"] else "NO_IMPROVEMENT",
        "provenance": provenance(),
        "model": "Two-layer undirected bipartite GCN with frozen historical node features; historical edges only",
        "cutoff": CUTOFF,
        "train_edges": len(train), "test_pairs_min5_balls": len(test),
        "nodes": num_nodes, "batters": len(batters), "bowlers": len(bowlers),
        "epochs": 60, "best_train_mse": best_loss,
        "known_pair_fraction": float(known.mean()),
        "global_baseline": metric(np.full(len(actual), global_mean)),
        "historical_pair_baseline": metric(prior),
        "historical_batter_baseline": metric(player_prior),
        "graph_candidate": metric(prediction),
        "scope": "Batter runs per legal delivery by pair; not team fantasy points, match totals, fielding or contest rank",
        "active_production_binding": False,
    }
    path = Path(os.environ.get("DISHA_TOP10_RESULTS", "/opt/disha-training/top10-results")) / "graph-predictions.npz"
    np.savez_compressed(path, actual=actual, prediction=prediction, pair_prior=prior,
                        player_prior=player_prior, balls=balls, known=known)
    report["prediction_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    report["checkpoint_sha256"] = hashlib.sha256(
        b"".join(v.numpy().tobytes() for v in model.state_dict().values())
    ).hexdigest()
    save("torch-geometric", report)


if __name__ == "__main__":
    main()
