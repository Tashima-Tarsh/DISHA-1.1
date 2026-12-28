"""
Phase 3 v2: Full 16-Match (3.90M Real Teams) Multi-Tier Calibrator + Multivariable Duplication Model.

Strictly consumes real Hero11 Fair Play PDFs parsed by scripts/parse_hero11_pdfs_v2.py.
Evaluates strictly out-of-sample via Leave-One-Match-Out (LOMO) cross-validation.
Does NOT fabricate pre-lock chronology or flip full_fantasy_calibrated prematurely.

Usage:
  python scripts/build_rank1_calibrator_v2.py --data-dir ./out
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.preprocessing import StandardScaler


def safe_log(x: float, floor: float = 0.0005) -> float:
    return math.log(max(floor, float(x)))


def main() -> None:
    ap = argparse.ArgumentParser(description="Fit v2 duplication model and 16-fold LOMO Top-10/Top-100 calibrator.")
    ap.add_argument("--data-dir", type=Path, required=True, help="Directory with empirical-16-matches-full-pdfs-v2.json")
    args = ap.parse_args()

    emp_path = args.data_dir / "empirical-16-matches-full-pdfs-v2.json"
    smp_path = args.data_dir / "training_samples_16_matches.json"
    out_dup = args.data_dir / "duplication_model_v2.json"
    out_cal = args.data_dir / "rank1_ev_calibrator_v2.json"

    emp = json.loads(emp_path.read_text(encoding="utf-8"))
    smp = json.loads(smp_path.read_text(encoding="utf-8"))
    matches = [m for m in emp["matches"] if m.get("parsed", 0) > 0 and "error" not in m]
    print(f"Loaded {len(matches)} clean matches, {sum(m['parsed'] for m in matches):,} total real teams.")

    # 1) MULTIVARIABLE DUPLICATION MODEL (v2)
    y_dup = np.array([m["dup_rate"] for m in matches], dtype=float)
    X_v1 = np.array([[math.log10(m["parsed"])] for m in matches], dtype=float)

    def match_concentration(m: dict) -> tuple[float, float, float, float]:
        po = m.get("player_ownership", [])
        max_c = max((p["c_pct"] / 100.0 for p in po), default=0.0)
        top3_sel = statistics.mean(sorted((p["sel_pct"] / 100.0 for p in po), reverse=True)[:3]) if po else 0.0
        top5_c = sum(sorted((p["c_pct"] / 100.0 for p in po), reverse=True)[:5])
        hhi_c = sum((p["c_pct"] / 100.0) ** 2 for p in po)
        return max_c, top3_sel, top5_c, hhi_c

    conc = [match_concentration(m) for m in matches]
    X_v2 = np.array(
        [[math.log10(m["parsed"]), c[0], c[1], c[3]] for m, c in zip(matches, conc)],
        dtype=float,
    )

    def eval_dup_lomo(X: np.ndarray, alpha: float = 1.0) -> tuple[float, float]:
        preds = np.zeros(len(y_dup))
        for i in range(len(y_dup)):
            tr = [j for j in range(len(y_dup)) if j != i]
            sc = StandardScaler().fit(X[tr])
            reg = Ridge(alpha=alpha).fit(sc.transform(X[tr]), y_dup[tr])
            preds[i] = float(reg.predict(sc.transform(X[i : i + 1]))[0])
        ss_res = float(np.sum((y_dup - preds) ** 2))
        ss_tot = float(np.sum((y_dup - np.mean(y_dup)) ** 2))
        return round(1.0 - ss_res / max(ss_tot, 1e-12), 4), round(math.sqrt(ss_res / len(y_dup)), 4)

    r2_v1_in = float(Ridge(alpha=1e-6).fit(X_v1, y_dup).score(X_v1, y_dup))
    sc_v2_all = StandardScaler().fit(X_v2)
    reg_v2_all = Ridge(alpha=3.0).fit(sc_v2_all.transform(X_v2), y_dup)
    r2_v2_in = float(reg_v2_all.score(sc_v2_all.transform(X_v2), y_dup))
    rmse_v2_in = float(np.sqrt(np.mean((y_dup - reg_v2_all.predict(sc_v2_all.transform(X_v2))) ** 2)))
    r2_v1_lomo, rmse_v1_lomo = eval_dup_lomo(X_v1, alpha=1.0)
    r2_v2_lomo, rmse_v2_lomo = eval_dup_lomo(X_v2, alpha=3.0)

    band_keys = ["top10", "top100", "top1pct", "top10pct", "middle50", "bottom25", "field_all"]
    band_curve = {}
    for bk in band_keys:
        vals = [m["bands"][bk] for m in matches if bk in m.get("bands", {})]
        band_curve[bk] = {
            "dup_rate_mean": round(statistics.mean(v["dup_rate"] for v in vals), 4),
            "dup_rate_median": round(statistics.median(v["dup_rate"] for v in vals), 4),
            "c_pct_median": round(statistics.median(v["c_pct_median"] for v in vals), 4),
            "vc_pct_median": round(statistics.median(v["vc_pct_median"] for v in vals), 4),
            "avg_sel_median": round(statistics.median(v["avg_sel_median"] for v in vals), 4),
            "sub20_mean": round(statistics.mean(v["sub20_mean"] for v in vals), 2),
            "sub10_mean": round(statistics.mean(v["sub10_mean"] for v in vals), 2),
        }

    # Team-level clone classifier across sampled real field teams
    X_clone, y_clone, row_groups = [], [], []
    for idx, m in enumerate(matches):
        ls = math.log10(m["parsed"])
        for row in smp[m["match"]]["field"]:
            c_p, vc_p, a_sel, s20, s10, c70, is_dup, _clones, _pct_r = row
            X_clone.append([safe_log(c_p), safe_log(vc_p), a_sel, s20, s10, c70, ls])
            y_clone.append(int(is_dup))
            row_groups.append(idx)
    X_clone_arr = np.array(X_clone, dtype=float)
    y_clone_arr = np.array(y_clone, dtype=int)
    rg_arr = np.array(row_groups)

    clone_sc = StandardScaler().fit(X_clone_arr)
    clone_clf = LogisticRegression(C=1.0, max_iter=500).fit(clone_sc.transform(X_clone_arr), y_clone_arr)
    clone_auc_in = float(roc_auc_score(y_clone_arr, clone_clf.predict_proba(clone_sc.transform(X_clone_arr))[:, 1]))
    clone_brier_in = float(brier_score_loss(y_clone_arr, clone_clf.predict_proba(clone_sc.transform(X_clone_arr))[:, 1]))

    clone_aucs, clone_briers = [], []
    for i in range(len(matches)):
        tr = rg_arr != i
        te = rg_arr == i
        sc_i = StandardScaler().fit(X_clone_arr[tr])
        clf_i = LogisticRegression(C=1.0, max_iter=500).fit(sc_i.transform(X_clone_arr[tr]), y_clone_arr[tr])
        p_te = clf_i.predict_proba(sc_i.transform(X_clone_arr[te]))[:, 1]
        clone_aucs.append(float(roc_auc_score(y_clone_arr[te], p_te)))
        clone_briers.append(float(brier_score_loss(y_clone_arr[te], p_te)))

    dup_v2 = {
        "version": "hero11-duplication-v2",
        "trained_on_clean_matches": len(matches),
        "total_real_teams": sum(m["parsed"] for m in matches),
        "total_members_reported": sum(m["members_reported"] for m in matches),
        "contest_level_model": {
            "features": ["log10_spots", "max_captain_pct", "top3_player_sel_mean", "captain_hhi"],
            "v1_spots_only_r2_insample": round(r2_v1_in, 4),
            "v1_spots_only_r2_lomo": r2_v1_lomo,
            "v1_spots_only_rmse_lomo": rmse_v1_lomo,
            "v2_multivar_r2_insample": round(r2_v2_in, 4),
            "v2_multivar_rmse_insample": round(rmse_v2_in, 4),
            "v2_multivar_r2_lomo": r2_v2_lomo,
            "v2_multivar_rmse_lomo": rmse_v2_lomo,
            "scaler_mean": [round(float(x), 6) for x in sc_v2_all.mean_],
            "scaler_std": [round(float(x), 6) for x in sc_v2_all.scale_],
            "ridge_coef": [round(float(x), 6) for x in reg_v2_all.coef_],
            "ridge_intercept": round(float(reg_v2_all.intercept_), 6),
        },
        "team_clone_classifier": {
            "features": ["log_c_pct", "log_vc_pct", "avg_sel", "sub20_count", "sub10_count", "chalk70_count", "log10_spots"],
            "sample_size_real_teams": int(len(y_clone_arr)),
            "positive_clone_rate": round(float(np.mean(y_clone_arr)), 4),
            "lomo_roc_auc_mean": round(float(np.mean(clone_aucs)), 4),
            "lomo_brier_mean": round(float(np.mean(clone_briers)), 4),
            "baseline_brier": round(float(np.mean(y_clone_arr) * (1 - np.mean(y_clone_arr))), 4),
            "insample_roc_auc": round(clone_auc_in, 4),
            "insample_brier": round(clone_brier_in, 4),
            "scaler_mean": [round(float(x), 6) for x in clone_sc.mean_],
            "scaler_std": [round(float(x), 6) for x in clone_sc.scale_],
            "coef": [round(float(x), 6) for x in clone_clf.coef_[0]],
            "intercept": round(float(clone_clf.intercept_[0]), 6),
        },
        "observed_dup_rate_median": round(statistics.median(y_dup.tolist()), 5),
        "observed_dup_rate_range": [round(float(np.min(y_dup)), 5), round(float(np.max(y_dup)), 5)],
        "r1_solo_rate": round(sum(1 for m in matches if m["r1"]["clones"] == 1) / len(matches), 4),
        "median_most_cloned_count": int(statistics.median(m["most_cloned_count"] for m in matches)),
        "max_most_cloned_count": max(m["most_cloned_count"] for m in matches),
        "rank_band_duplication_curve": band_curve,
    }
    out_dup.write_text(json.dumps(dup_v2, indent=2), encoding="utf-8")

    # 2) MULTI-TIER RANK 1-10 / TOP-100 CALIBRATOR (16-FOLD LOMO)
    def feat_vec(c_pct, vc_pct, avg_sel, sub20, sub10, chalk70, log_spots):
        lc = safe_log(c_pct)
        lv = safe_log(vc_pct)
        return [lc, lc * lc, lv, lv * lv, avg_sel, avg_sel * avg_sel, sub20, sub10, chalk70, log_spots]

    feat_names = [
        "log_c_pct", "log_c_pct_sq",
        "log_vc_pct", "log_vc_pct_sq",
        "avg_sel", "avg_sel_sq",
        "sub20_count", "sub10_count", "chalk70_count",
        "log10_spots",
    ]

    X_rows, y_top100, y_top10, g_match = [], [], [], []
    for idx, m in enumerate(matches):
        ls = math.log10(m["parsed"])
        for row in smp[m["match"]]["top100"]:
            rank, c_p, vc_p, a_sel, s20, s10, c70, _is_dup, _clones = row
            X_rows.append(feat_vec(c_p, vc_p, a_sel, s20, s10, c70, ls))
            y_top100.append(1)
            y_top10.append(1 if rank <= 10 else 0)
            g_match.append(idx)
        for row in smp[m["match"]]["field"]:
            c_p, vc_p, a_sel, s20, s10, c70, _is_dup, _clones, _pct_r = row
            X_rows.append(feat_vec(c_p, vc_p, a_sel, s20, s10, c70, ls))
            y_top100.append(0)
            y_top10.append(0)
            g_match.append(idx)

    X_all = np.array(X_rows, dtype=float)
    y100 = np.array(y_top100, dtype=int)
    y10 = np.array(y_top10, dtype=int)
    groups = np.array(g_match, dtype=int)

    aucs_100, briers_100, lifts_100, aucs_10 = [], [], [], []
    r1_pcts_100, r1_pcts_10, user_pcts_100 = [], [], []
    fold_reports = []

    for i, m in enumerate(matches):
        tr = groups != i
        te = groups == i
        sc_i = StandardScaler().fit(X_all[tr])
        X_tr, X_te = sc_i.transform(X_all[tr]), sc_i.transform(X_all[te])

        clf100 = LogisticRegression(C=0.5, class_weight="balanced", max_iter=800).fit(X_tr, y100[tr])
        p100 = clf100.predict_proba(X_te)[:, 1]
        auc100 = float(roc_auc_score(y100[te], p100))
        aucs_100.append(auc100)

        clf100_cal = LogisticRegression(C=0.5, max_iter=800).fit(X_tr, y100[tr])
        briers_100.append(float(brier_score_loss(y100[te], clf100_cal.predict_proba(X_te)[:, 1])))

        q90 = float(np.quantile(p100, 0.90))
        lift = float(np.mean(p100[y100[te] == 1] >= q90)) / 0.10
        lifts_100.append(lift)

        clf10 = LogisticRegression(C=0.3, class_weight="balanced", max_iter=800).fit(X_tr, y10[tr])
        p10 = clf10.predict_proba(X_te)[:, 1]
        auc10 = float(roc_auc_score(y10[te], p10)) if y10[te].sum() > 0 else float("nan")
        aucs_10.append(auc10)

        r1 = m["r1"]
        ls = math.log10(m["parsed"])
        x_r1 = sc_i.transform([feat_vec(r1["c_pct"], r1["vc_pct"], r1["avg_sel"], r1["sub20_count"], r1["sub10_count"], r1["chalk70_count"], ls)])
        field_mask = y100[te] == 0
        pct_r1_100 = float(np.mean(p100[field_mask] <= float(clf100.predict_proba(x_r1)[0, 1])))
        pct_r1_10 = float(np.mean(p10[field_mask] <= float(clf10.predict_proba(x_r1)[0, 1])))
        r1_pcts_100.append(pct_r1_100)
        r1_pcts_10.append(pct_r1_10)

        u_res = []
        for ut in m["user_teams"]:
            x_u = sc_i.transform([feat_vec(ut["c_pct"], ut["vc_pct"], ut["avg_sel"], ut["sub20_count"], ut["sub10_count"], ut["chalk70_count"], ls)])
            pct_u = float(np.mean(p100[field_mask] <= float(clf100.predict_proba(x_u)[0, 1])))
            user_pcts_100.append(pct_u)
            u_res.append({"rank": ut["rank"], "field_pct_score": round(pct_u, 4)})

        fold_reports.append({
            "match": m["match"],
            "parsed": m["parsed"],
            "lomo_auc_top100": round(auc100, 4),
            "lomo_auc_top10": round(auc10, 4),
            "top_decile_lift_top100": round(lift, 2),
            "r1_field_pct_top100": round(pct_r1_100, 4),
            "r1_field_pct_top10": round(pct_r1_10, 4),
            "user_teams": u_res,
        })

    sc_all = StandardScaler().fit(X_all)
    X_all_s = sc_all.transform(X_all)
    clf100_final = LogisticRegression(C=0.5, class_weight="balanced", max_iter=800).fit(X_all_s, y100)
    clf10_final = LogisticRegression(C=0.3, class_weight="balanced", max_iter=800).fit(X_all_s, y10)

    def hard_gate_pass(c_pct: float, vc_pct: float, avg_sel: float) -> bool:
        return (c_pct >= 0.01) and (vc_pct < 0.20) and (0.30 <= avg_sel <= 0.70)

    r1_gate_pass = sum(1 for m in matches if hard_gate_pass(m["r1"]["c_pct"], m["r1"]["vc_pct"], m["r1"]["avg_sel"]))
    u_all = [ut for m in matches for ut in m["user_teams"]]
    u_gate_pass = sum(1 for ut in u_all if hard_gate_pass(ut["c_pct"], ut["vc_pct"], ut["avg_sel"]))

    lc_r1 = [safe_log(m["r1"]["c_pct"]) for m in matches]
    lv_r1 = [safe_log(m["r1"]["vc_pct"]) for m in matches]
    sel_r1 = [m["r1"]["avg_sel"] for m in matches]
    top10_all = [t for m in matches for t in m["top10"]]
    lc_t10 = [safe_log(t["c_pct"]) for t in top10_all]
    lv_t10 = [safe_log(t["vc_pct"]) for t in top10_all]
    sel_t10 = [t["avg_sel"] for t in top10_all]
    base_prev = float(np.mean(y100))

    cal_v2 = {
        "version": "hero11-rank1-ev-calibrator-v2",
        "trained_on_clean_matches": len(matches),
        "total_real_teams_universe": sum(m["parsed"] for m in matches),
        "training_rows_top100": int(np.sum(y100)),
        "training_rows_top10": int(np.sum(y10)),
        "training_rows_field_sample": int(np.sum(y100 == 0)),
        "ownership_geometry_sweet_spots": {
            "rank1_16_matches": {
                "c_pct_geometric_mean": round(math.exp(statistics.mean(lc_r1)) * 100, 2),
                "c_pct_median": round(statistics.median(m["r1"]["c_pct"] for m in matches) * 100, 2),
                "c_pct_range": [
                    round(min(m["r1"]["c_pct"] for m in matches) * 100, 2),
                    round(max(m["r1"]["c_pct"] for m in matches) * 100, 2),
                ],
                "vc_pct_geometric_mean": round(math.exp(statistics.mean(lv_r1)) * 100, 2),
                "vc_pct_median": round(statistics.median(m["r1"]["vc_pct"] for m in matches) * 100, 2),
                "vc_pct_range": [
                    round(min(m["r1"]["vc_pct"] for m in matches) * 100, 2),
                    round(max(m["r1"]["vc_pct"] for m in matches) * 100, 2),
                ],
                "avg_sel_mean": round(statistics.mean(sel_r1) * 100, 2),
                "avg_sel_median": round(statistics.median(sel_r1) * 100, 2),
                "sub20_median": statistics.median(m["r1"]["sub20_count"] for m in matches),
                "sub10_median": statistics.median(m["r1"]["sub10_count"] for m in matches),
            },
            "top10_160_teams": {
                "c_pct_geometric_mean": round(math.exp(statistics.mean(lc_t10)) * 100, 2),
                "c_pct_median": round(statistics.median(t["c_pct"] for t in top10_all) * 100, 2),
                "vc_pct_geometric_mean": round(math.exp(statistics.mean(lv_t10)) * 100, 2),
                "vc_pct_median": round(statistics.median(t["vc_pct"] for t in top10_all) * 100, 2),
                "avg_sel_mean": round(statistics.mean(sel_t10) * 100, 2),
                "avg_sel_median": round(statistics.median(sel_t10) * 100, 2),
                "solo_rate": round(sum(1 for t in top10_all if t["clones"] == 1) / len(top10_all), 4),
            },
        },
        "lomo_out_of_sample_metrics": {
            "top100_vs_field_roc_auc_mean": round(float(np.mean(aucs_100)), 4),
            "top100_vs_field_roc_auc_median": round(float(np.median(aucs_100)), 4),
            "top10_vs_field_roc_auc_mean": round(float(np.nanmean(aucs_10)), 4),
            "top10_vs_field_roc_auc_median": round(float(np.nanmedian(aucs_10)), 4),
            "top100_top_decile_lift_mean": round(float(np.mean(lifts_100)), 2),
            "top100_brier_score_mean": round(float(np.mean(briers_100)), 5),
            "baseline_brier_score": round(base_prev * (1.0 - base_prev), 5),
            "r1_mean_field_percentile_top100_model": round(float(np.mean(r1_pcts_100)), 4),
            "r1_mean_field_percentile_top10_model": round(float(np.mean(r1_pcts_10)), 4),
            "user_mean_field_percentile_top100_model": round(float(np.mean(user_pcts_100)), 4) if user_pcts_100 else None,
            "r1_hard_gate_pass": f"{r1_gate_pass}/{len(matches)} ({r1_gate_pass/len(matches):.1%})",
            "user_hard_gate_pass": f"{u_gate_pass}/{len(u_all)} ({u_gate_pass/max(1,len(u_all)):.1%})",
        },
        "models": {
            "features": feat_names,
            "scaler_mean": [round(float(x), 6) for x in sc_all.mean_],
            "scaler_std": [round(float(x), 6) for x in sc_all.scale_],
            "top100_balanced_logistic": {
                "coef": [round(float(x), 6) for x in clf100_final.coef_[0]],
                "intercept": round(float(clf100_final.intercept_[0]), 6),
            },
            "top10_balanced_logistic": {
                "coef": [round(float(x), 6) for x in clf10_final.coef_[0]],
                "intercept": round(float(clf10_final.intercept_[0]), 6),
            },
        },
        "folds": fold_reports,
        "limitations": [
            "Ownership/leverage classifier only: separates winning Top-10/Top-100 lineup structure from real contest entries.",
            "Does NOT replace player-point projection/ceiling simulation (provided by AWS Lambda prod).",
            "Prospective full_fantasy_calibrated remains false until 20 immutable pre-lock -> post-match pairs pass contest_rank.py chronology.",
        ],
    }
    out_cal.write_text(json.dumps(cal_v2, indent=2), encoding="utf-8")

    print(json.dumps(dup_v2["contest_level_model"], indent=2))
    print(json.dumps(cal_v2["lomo_out_of_sample_metrics"], indent=2))


if __name__ == "__main__":
    main()
