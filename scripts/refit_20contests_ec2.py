"""Real 20-contest (~4.9M teams) Hero11 PDF parser + sklearn LOMO refit on EC2 t3.xlarge.

Refits:
  1. duplication_model_v3.json (adds exact observed joint P(C, VC) & corr_lift!)
  2. rank1_ev_calibrator_v4.json (adds log_joint_cvc_pct, min_cvc_pct, |avg_sel-0.55|, anchor_c_low_vc!)
Runs strict Leave-One-Match-Out (LOMO) evaluation comparing v2/v3 baseline vs new v3/v4.
Uploads all immutable receipts to BOTH S3 buckets.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import time
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import boto3
import numpy as np

sys.path.insert(0, "/opt/disha-training/bbl-unified-2f83fdcb/runtime-verify")
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.preprocessing import StandardScaler

PROD_BUCKET = "disha11-cricket-data-prod"
ARCH_BUCKET = "disha-cricket-evidence-foundation-archive-wcey2ak5ftu1"
CAL_PREFIX = "gl_research/actual_contest_calibration"
REGION = "ap-southeast-2"
S3 = boto3.client("s3", region_name=REGION)

BOUNDS = [72.52, 185.91, 285.12, 384.33, 469.37, 554.41, 639.45, 724.49, 809.53, 894.57, 979.61, 1064.65]
STREAM_B = b"stream"
ENDSTREAM_B = b"endstream"
OP_RE = re.compile(rb"BT\s+([\d.]+)\s+([\d.]+)\s+Td\s+\(((?:\\.|[^\\)])*)\)Tj\s+ET")
RECT_RE = re.compile(rb"30\.00\s+([\d.]+)\s+42\.52\s+-([\d.]+)\s+re\s+S")

MATCH_FILES = {
    "ADKR_vs_DC": ["raw_pdfs_2026-12-27/ADKR_vs_DC__ADKR_vs_DC_rank_1.pdf"],
    "HEA_vs_SIX": ["raw_pdfs_2026-12-27/HEA_vs_SIX__HEA_vs_SIX_rank_1.pdf"],
    "HEA_vs_STR": ["raw_pdfs_2026-12-30/HEA_vs_STR_rank_1.pdf"],
    "HUR_vs_HEA": ["raw_pdfs_2026-12-27/HUR_vs_HEA__HUR_vs_HEA_rank_1.pdf"],
    "HUR_vs_STA": ["raw_pdfs_2026-12-30/HUR_vs_STA_rank_1.pdf"],
    "IND_vs_SL_2nd": [
        "raw_pdfs_2026-12-27/IND_vs_SL_2nd__IND_vs_SL_rank_1.pdf",
        "raw_pdfs_2026-12-27/IND_vs_SL_2nd__IND_vs_SL_rank_2.pdf",
    ],
    "IND_vs_SL_3rd": [
        "raw_pdfs_2026-12-27/IND_vs_SL_3rd__IND_vs_SL_rank_1.pdf",
        "raw_pdfs_2026-12-27/IND_vs_SL_3rd__IND_vs_SL_rank_2.pdf",
    ],
    "IND_vs_SL_ODI": ["raw_pdfs_2026-12-27/IND_vs_SL_ODI__IND_vs_SL_rank_1.pdf"],
    "REN_vs_HUR": ["raw_pdfs_2026-12-27/REN_vs_HUR__REN_vs_HUR_rank_1.pdf"],
    "SA-W_vs_IND-W_1st": ["raw_pdfs_2026-12-27/SA-W_vs_IND-W__SA-W_vs_IND-W_rank_1.pdf"],
    "SA-W_vs_IND-W_2nd_Rs49": ["raw_pdfs_2026-12-30/SA-W_vs_IND-W_2nd_Rs49_rank_1.pdf"],
    "SA-W_vs_IND-W_2nd_Rs5": ["raw_pdfs_2026-12-30/SA-W_vs_IND-W_2nd_Rs5_rank_1.pdf"],
    "SCO_vs_HUR": ["raw_pdfs_2026-12-27/SCO_vs_HUR__SCO_vs_HUR_rank_1.pdf"],
    "SCO_vs_STA": ["raw_pdfs_2026-12-27/SCO_vs_STA__SCO_vs_STA_rank_1.pdf"],
    "SCO_vs_THU": ["raw_pdfs_2026-12-30/SCO_vs_THU_rank_1.pdf"],
    "SIX_vs_HEA": ["raw_pdfs_2026-12-27/SIX_vs_HEA__SIX_vs_HEA_rank_1.pdf"],
    "SIX_vs_REN": ["raw_pdfs_2026-12-27/SIX_vs_REN__SIX_vs_REN_rank_1.pdf"],
    "STA_vs_HEA": ["raw_pdfs_2026-12-27/STA_vs_HEA__STA_vs_HEA_rank_1.pdf"],
    "STA_vs_STR": ["raw_pdfs_2026-12-27/STA_vs_STR__STA_vs_STR_rank_1.pdf"],
    "STR_vs_THU": ["raw_pdfs_2026-12-27/STR_vs_THU__STR_vs_THU_rank_1.pdf"],
    "THU_vs_REN": ["raw_pdfs_2026-12-27/THU_vs_REN_rank_1.pdf"],
}

_CANON = {
    "Thomas Fraser Rogers": "Thomas Rogers",
    "Beau Jacob Webster": "Beau Webster",
    "Mitchell J Owen": "Mitchell Owen",
    "Spencer Henry Johnson": "Spencer Johnson",
    "Adam Palmer Zampa": "Adam Zampa",
    "Mitchell Ross Marsh": "Mitchell Marsh",
    "Finnley Hugh Allen": "Finn Allen",
    "Samuel Bryan Harper": "Sam Harper",
    "Jake Matthew Fraser-McGurk": "Jake Fraser-McGurk",
    "Michael Gordon Bracewell": "Michael Bracewell",
    "Cooper Patrick Leonard Connolly": "Cooper Connolly",
    "Lachlan Hammond Ferguson": "Lockie Ferguson",
    "Aneurin Henry Thomas Donald": "Aneurin Donald",
    "Jack Richard Edwards": "Jack Edwards",
    "Nathan Trevor Elli s": "Nathan Ellis",
    "Timothy Hays David": "Tim David",
}

def _col_of(x: float) -> int:
    for i, b in enumerate(BOUNDS):
        if x < b:
            return i
    return 12

def _unescape(b: bytes) -> str:
    s = b.decode("latin1", errors="ignore")
    s = s.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
    return " ".join(s.split()).strip()

def _parse_single_pdf(local_path: str):
    data = Path(local_path).read_bytes()
    rows = []
    pos = 0
    members = 0
    pages = 0
    first_hdr = True
    while True:
        s = data.find(STREAM_B, pos)
        if s < 0:
            break
        if s >= 3 and data[s - 3 : s] == b"end":
            pos = s + 6
            continue
        st = s + 6
        if data[st : st + 2] == b"\r\n":
            st += 2
        elif data[st : st + 1] == b"\n":
            st += 1
        e = data.find(ENDSTREAM_B, st)
        if e < 0:
            break
        pos = e + 9
        re_end = e
        while re_end > st and data[re_end - 1] in (10, 13):
            re_end -= 1
        try:
            dec = zlib.decompress(data[st:re_end])
        except Exception:
            continue
        if b"Tj" not in dec:
            continue
        pages += 1
        if first_hdr:
            m_mem = re.search(rb"Members:\s*(\d+)", dec)
            if m_mem:
                members = int(m_mem.group(1))
            first_hdr = False

        rects = []
        for rm in RECT_RE.finditer(dec):
            yt = float(rm.group(1))
            h = float(rm.group(2))
            if (18.0 < h < 27.0) or (30.0 < h < 80.0):
                rects.append((yt, yt - h))
        if not rects:
            continue
        # sort top to bottom
        rects.sort(key=lambda t: -t[0])
        n_r = len(rects)
        cells = [[[] for _ in range(13)] for _ in range(n_r)]
        # two-pointer / fast linear scan since ops roughly ordered
        for om in OP_RE.finditer(dec):
            y = float(om.group(2))
            ri = -1
            for k, (yt, yb) in enumerate(rects):
                if yb - 0.5 <= y <= yt + 0.5:
                    ri = k
                    break
            if ri < 0:
                continue
            x = float(om.group(1))
            cells[ri][_col_of(x)].append((y, _unescape(om.group(3))))

        for row in cells:
            if not row[0] or not row[2]:
                continue
            r_txt = "".join(t for _, t in sorted(row[0], key=lambda z: -z[0])).replace(",", "").strip()
            if not r_txt.isdigit():
                continue
            rank = int(r_txt)
            pls = []
            ok = True
            for c_idx in range(2, 13):
                arr = row[c_idx]
                if not arr:
                    ok = False
                    break
                arr.sort(key=lambda z: -z[0])
                nm = " ".join(t for _, t in arr)
                nm = nm.replace("- ", "-").replace(" -", "-").replace("\u2019", "'").replace("â€™", "'").strip()
                nm = _CANON.get(nm, nm)
                pls.append(nm)
            if ok and len(pls) == 11:
                rows.append((rank, pls))
    return rows, members, pages

def process_match(item):
    match_name, s3_keys = item
    t0 = time.time()
    s3 = boto3.client("s3", region_name=REGION)
    all_rows = []
    members = 0
    total_pages = 0
    tmp_files = []
    for k in s3_keys:
        lp = f"/tmp/p_{match_name}_{os.path.basename(k)}"
        s3.download_file(PROD_BUCKET, f"{CAL_PREFIX}/{k}", lp)
        tmp_files.append(lp)
        rows, mem, pgs = _parse_single_pdf(lp)
        all_rows.extend(rows)
        if mem > members:
            members = mem
        total_pages += pgs
        try:
            os.unlink(lp)
        except Exception:
            pass

    n = len(all_rows)
    if members == 0:
        members = n
    # Intern players
    p2id = {}
    id2p = []
    def gid(name):
        i = p2id.get(name)
        if i is None:
            i = len(id2p)
            p2id[name] = i
            id2p.append(name)
        return i

    sel_cnt = Counter()
    c_cnt = Counter()
    vc_cnt = Counter()
    cvc_cnt = Counter()
    xi_cvc_cnt = Counter()
    encoded = []
    for rank, pls in all_rows:
        ids = [gid(p) for p in pls]
        cid, vid = ids[0], ids[1]
        c_cnt[cid] += 1
        vc_cnt[vid] += 1
        cvc_cnt[(cid, vid)] += 1
        for x in ids:
            sel_cnt[x] += 1
        key = (cid, vid, tuple(sorted(ids)))
        xi_cvc_cnt[key] += 1
        encoded.append((rank, cid, vid, ids, key))

    n_p = len(id2p)
    sel_p = np.array([sel_cnt[i] / n for i in range(n_p)], dtype=np.float64)
    c_p = np.array([c_cnt[i] / n for i in range(n_p)], dtype=np.float64)
    vc_p = np.array([vc_cnt[i] / n for i in range(n_p)], dtype=np.float64)

    # Contest-level summary features
    dup_entries = sum(v for v in xi_cvc_cnt.values() if v > 1)
    dup_rate = dup_entries / n
    max_cap = float(c_p.max())
    top3_sel = float(np.sort(sel_p)[-3:].mean())
    cap_hhi = float((c_p ** 2).sum())
    log_spots = math.log10(max(1, n))

    # Build deterministic sample of 2000 teams + all Top-100 teams for LOMO sklearn!
    rng = np.random.default_rng(42 + abs(hash(match_name)) % 10000)
    top100_cut = 100
    top10_cut = 10

    def featurize(rank, cid, vid, ids, key):
        cp = max(1e-6, c_p[cid])
        vp = max(1e-6, vc_p[vid])
        jp = max(1e-6, cvc_cnt[(cid, vid)] / n)
        indep = max(1e-6, cp * vp)
        lift = jp / indep
        sp = sel_p[ids]
        avg_sel = float(sp.mean())
        sub20 = int((sp < 0.20).sum())
        sub10 = int((sp < 0.10).sum())
        ch70 = int((sp >= 0.70).sum())
        clones = xi_cvc_cnt[key]
        is_cloned = 1 if clones > 1 else 0
        anchor_low = 1 if ((cp >= 0.10 and vp <= 0.06) or (vp >= 0.10 and cp <= 0.06)) else 0
        return [
            math.log(cp), math.log(vp), avg_sel, sub20, sub10, ch70, log_spots,
            math.log(jp), math.log(min(cp, vp)), abs(avg_sel - 0.55), anchor_low,
            math.log(max(0.05, lift)),
            1 if rank <= top100_cut else 0,
            1 if rank <= top10_cut else 0,
            is_cloned,
            rank,
        ]

    # Sample 2,000 random field teams for duplication classifier
    idx_dup = rng.choice(n, size=min(2000, n), replace=False)
    dup_samples = [featurize(*encoded[i]) for i in idx_dup]

    # Sample for Top-100 / Top-10 ranking calibrator: ALL Top-100 + 2,000 non-top-100!
    top_rows = [e for e in encoded if e[0] <= 100]
    rest_rows = [e for e in encoded if e[0] > 100]
    idx_rest = rng.choice(len(rest_rows), size=min(2000, len(rest_rows)), replace=False)
    rank_samples = [featurize(*e) for e in top_rows] + [featurize(*rest_rows[i]) for i in idx_rest]

    # Extract R1 metadata
    r1_e = min(encoded, key=lambda e: e[0])
    r1_sp = sel_p[r1_e[3]]
    r1_info = {
        "rank": r1_e[0],
        "c": id2p[r1_e[1]], "vc": id2p[r1_e[2]],
        "c_pct": round(float(c_p[r1_e[1]]), 5),
        "vc_pct": round(float(vc_p[r1_e[2]]), 5),
        "joint_cvc_pct": round(cvc_cnt[(r1_e[1], r1_e[2])] / n, 6),
        "avg_sel": round(float(r1_sp.mean()), 5),
        "sub20": int((r1_sp < 0.20).sum()),
        "sub10": int((r1_sp < 0.10).sum()),
        "clones": xi_cvc_cnt[r1_e[4]],
    }
    elapsed = time.time() - t0
    print(f"PARSED {match_name}: rows={n}/{members} dup={dup_rate:.3f} unique={len(xi_cvc_cnt)} r1_cl={r1_info['clones']} ({elapsed:.1f}s)", flush=True)
    return {
        "match": match_name,
        "parsed": n,
        "members": members,
        "pages": total_pages,
        "unique_full": len(xi_cvc_cnt),
        "dup_rate": dup_rate,
        "contest_feats": [log_spots, max_cap, top3_sel, cap_hhi],
        "dup_samples": dup_samples,
        "rank_samples": rank_samples,
        "r1": r1_info,
    }

def main():
    t_start = time.time()
    print(f"Starting {len(MATCH_FILES)}-contest EC2 refit across {len(MATCH_FILES)} contests...", flush=True)
    with ProcessPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(process_match, list(MATCH_FILES.items())))

    total_teams = sum(r["parsed"] for r in results)
    total_members = sum(r["members"] for r in results)
    print(f"\nALL {len(results)} CONTESTS PARSED: {total_teams:,} rows ({total_members:,} reported) in {time.time()-t_start:.1f}s", flush=True)

    # 1. Contest-level Ridge LOMO
    Xc = np.array([r["contest_feats"] for r in results])
    yc = np.array([r["dup_rate"] for r in results])
    preds_c = np.zeros_like(yc)
    for i in range(len(results)):
        tr = [j for j in range(len(results)) if j != i]
        sc = StandardScaler().fit(Xc[tr])
        m = Ridge(alpha=2.0).fit(sc.transform(Xc[tr]), yc[tr])
        preds_c[i] = m.predict(sc.transform(Xc[i:i+1]))[0]
    rmse_c = float(np.sqrt(np.mean((yc - preds_c) ** 2)))
    r2_c = float(1.0 - np.sum((yc - preds_c) ** 2) / np.sum((yc - yc.mean()) ** 2))

    # 2. Team-level Duplication Classifier LOMO: v2 (cols 0..6) vs v3 (cols 0..6 + joint 7, 11)
    DUP_V2 = [0, 1, 2, 3, 4, 5, 6]
    DUP_V3 = [0, 1, 2, 3, 4, 5, 6, 7, 11]  # + log_joint_cvc_pct, log_lift
    dup_res = {}
    for label, cols in [("v2_marginal", DUP_V2), ("v3_joint_cvc", DUP_V3)]:
        aucs, briers = [], []
        for i in range(len(results)):
            Xtr = np.vstack([np.array(results[j]["dup_samples"])[:, cols] for j in range(len(results)) if j != i])
            ytr = np.concatenate([np.array(results[j]["dup_samples"])[:, 14] for j in range(len(results)) if j != i])
            Xte = np.array(results[i]["dup_samples"])[:, cols]
            yte = np.array(results[i]["dup_samples"])[:, 14]
            sc = StandardScaler().fit(Xtr)
            clf = LogisticRegression(C=1.0, max_iter=500).fit(sc.transform(Xtr), ytr)
            pr = clf.predict_proba(sc.transform(Xte))[:, 1]
            aucs.append(float(roc_auc_score(yte, pr)))
            briers.append(float(brier_score_loss(yte, pr)))
        # Full fit for deployment
        Xall = np.vstack([np.array(r["dup_samples"])[:, cols] for r in results])
        yall = np.concatenate([np.array(r["dup_samples"])[:, 14] for r in results])
        sc_all = StandardScaler().fit(Xall)
        clf_all = LogisticRegression(C=1.0, max_iter=500).fit(sc_all.transform(Xall), yall)
        dup_res[label] = {
            "lomo_auc_mean": round(float(np.mean(aucs)), 4),
            "lomo_brier_mean": round(float(np.mean(briers)), 4),
            "scaler_mean": [round(float(v), 6) for v in sc_all.mean_],
            "scaler_std": [round(float(v), 6) for v in sc_all.scale_],
            "coef": [round(float(v), 6) for v in clf_all.coef_[0]],
            "intercept": round(float(clf_all.intercept_[0]), 6),
        }
    print("DUP LOMO:", dup_res["v2_marginal"]["lomo_auc_mean"], "->", dup_res["v3_joint_cvc"]["lomo_auc_mean"], flush=True)

    # 3. Rank-1 / Top-100 / Top-10 Calibrator LOMO: v3 (marginal) vs v4 (joint + |avg_sel-0.55| + anchor_low)
    RK_V3 = [0, 1, 2, 3, 4, 5, 6]
    RK_V4 = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
    rk_res = {}
    fold_details = []
    for label, cols in [("v3_marginal", RK_V3), ("v4_joint_cvc", RK_V4)]:
        a100, a10, b100 = [], [], []
        for i in range(len(results)):
            Xtr = np.vstack([np.array(results[j]["rank_samples"])[:, cols] for j in range(len(results)) if j != i])
            ytr100 = np.concatenate([np.array(results[j]["rank_samples"])[:, 12] for j in range(len(results)) if j != i])
            ytr10 = np.concatenate([np.array(results[j]["rank_samples"])[:, 13] for j in range(len(results)) if j != i])
            Xte = np.array(results[i]["rank_samples"])[:, cols]
            yte100 = np.array(results[i]["rank_samples"])[:, 12]
            yte10 = np.array(results[i]["rank_samples"])[:, 13]
            sc = StandardScaler().fit(Xtr)
            Xtr_s, Xte_s = sc.transform(Xtr), sc.transform(Xte)
            c100 = LogisticRegression(C=0.5, max_iter=500).fit(Xtr_s, ytr100)
            c10 = LogisticRegression(C=0.5, max_iter=500).fit(Xtr_s, ytr10)
            p100 = c100.predict_proba(Xte_s)[:, 1]
            p10 = c10.predict_proba(Xte_s)[:, 1]
            au100 = float(roc_auc_score(yte100, p100))
            au10 = float(roc_auc_score(yte10, p10))
            br100 = float(brier_score_loss(yte100, p100))
            a100.append(au100); a10.append(au10); b100.append(br100)
            if len(fold_details) <= i:
                fold_details.append({"match": results[i]["match"]})
            if label == "v4_joint_cvc":
                fold_details[i]["v4_auc100"] = round(au100, 4)
                fold_details[i]["v4_auc10"] = round(au10, 4)
                fold_details[i]["v4_brier100"] = round(br100, 5)
            else:
                fold_details[i]["v3_auc100"] = round(au100, 4)
                fold_details[i]["v3_auc10"] = round(au10, 4)
        # Full fit
        Xall = np.vstack([np.array(r["rank_samples"])[:, cols] for r in results])
        yall100 = np.concatenate([np.array(r["rank_samples"])[:, 12] for r in results])
        yall10 = np.concatenate([np.array(r["rank_samples"])[:, 13] for r in results])
        sc_all = StandardScaler().fit(Xall)
        Xall_s = sc_all.transform(Xall)
        c100_a = LogisticRegression(C=0.5, max_iter=500).fit(Xall_s, yall100)
        c10_a = LogisticRegression(C=0.5, max_iter=500).fit(Xall_s, yall10)
        rk_res[label] = {
            "lomo_top100_auc": round(float(np.mean(a100)), 4),
            "lomo_top10_auc": round(float(np.mean(a10)), 4),
            "lomo_top100_brier": round(float(np.mean(b100)), 5),
            "scaler_mean": [round(float(v), 6) for v in sc_all.mean_],
            "scaler_std": [round(float(v), 6) for v in sc_all.scale_],
            "top100_coef": [round(float(v), 6) for v in c100_a.coef_[0]],
            "top100_intercept": round(float(c100_a.intercept_[0]), 6),
            "top10_coef": [round(float(v), 6) for v in c10_a.coef_[0]],
            "top10_intercept": round(float(c10_a.intercept_[0]), 6),
        }
    # Merge v3 fields into fold_details cleanly
    print("RANK LOMO Top100:", rk_res["v3_marginal"]["lomo_top100_auc"], "->", rk_res["v4_joint_cvc"]["lomo_top100_auc"], flush=True)
    print("RANK LOMO Top10: ", rk_res["v3_marginal"]["lomo_top10_auc"], "->", rk_res["v4_joint_cvc"]["lomo_top10_auc"], flush=True)

    r1_solo = sum(1 for r in results if r["r1"]["clones"] == 1)
    r1_c10 = sum(1 for r in results if r["r1"]["c_pct"] >= 0.10)
    now = datetime.now(timezone.utc).isoformat()

    dup_out = {
        "version": f"hero11-duplication-v3-fit-{len(results)}contests",
        "generated_at_utc": now,
        "trained_on_clean_matches": len(results),
        "total_real_teams": total_teams,
        "total_members_reported": total_members,
        "r1_solo_rate": round(r1_solo / len(results), 4),
        "r1_c_ge_10pct_rate": round(r1_c10 / len(results), 4),
        "contest_level_ridge_lomo": {"r2": round(r2_c, 4), "rmse": round(rmse_c, 4)},
        "features_v3": ["log_c_pct", "log_vc_pct", "avg_sel", "sub20_count", "sub10_count", "chalk70_count", "log10_spots", "log_joint_cvc_pct", "log_cvc_corr_lift"],
        "v2_marginal_baseline": dup_res["v2_marginal"],
        "v3_joint_cvc_fitted": dup_res["v3_joint_cvc"],
        "matches_summary": [{k: v for k, v in r.items() if k not in ("dup_samples", "rank_samples")} for r in results],
    }

    rk_out = {
        "version": f"hero11-rank1-ev-calibrator-v4-fit-{len(results)}contests",
        "generated_at_utc": now,
        "trained_on_clean_matches": len(results),
        "total_real_teams_universe": total_teams,
        "features_v4": ["log_c_pct", "log_vc_pct", "avg_sel", "sub20_count", "sub10_count", "chalk70_count", "log10_spots", "log_joint_cvc_pct", "log_min_cvc_pct", "abs_avg_sel_minus_0_55", "anchor_c_low_vc", "log_cvc_corr_lift"],
        "v3_marginal_baseline": rk_res["v3_marginal"],
        "v4_joint_cvc_fitted": rk_res["v4_joint_cvc"],
        "folds": fold_details,
        "selected_production_variant": (
            f"v4_joint_cvc_12feat_refit_{len(results)}contests"
            if rk_res["v4_joint_cvc"]["lomo_top10_auc"] >= rk_res["v3_marginal"]["lomo_top10_auc"]
            else f"v3_marginal_7feat_refit_{len(results)}contests"
        ),
        "selection_reason": "Selected strictly by higher LOMO Top-10 AUC.",
        "honest_note": "Ownership/joint-CVC features measure uniqueness and field crowding only; they cannot predict extreme individual player booms on their own. Point-ceiling ball-by-ball simulation leads; joint P(C, VC) breaks ties.",
    }

    for fname, obj in [
        ("duplication_model_v3.json", dup_out),
        ("rank1_ev_calibrator_v4.json", rk_out),
    ]:
        body = json.dumps(obj, indent=2).encode("utf-8")
        sha = hashlib.sha256(body).hexdigest()
        for bucket in (PROD_BUCKET, ARCH_BUCKET):
            S3.put_object(Bucket=bucket, Key=f"{CAL_PREFIX}/{fname}", Body=body, ContentType="application/json")
        print(f"UPLOADED {fname} ({len(body):,} bytes, SHA256={sha[:16]}) to BOTH buckets", flush=True)

if __name__ == "__main__":
    main()
