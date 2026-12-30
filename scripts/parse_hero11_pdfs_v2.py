"""
Exact column-coordinate Hero11 Fair Play PDF parser (v2).

Uses vector cell rectangles from each PDF's header row (0.01pt precision) instead
of fragile line scraping, eliminating line-wrap splits (e.g., mid-word player wraps
and Team# wraps) across all 18 Hero11 PDFs (16 unique matches, including rank_2
overflow files for 500k+ mega contests).

Usage:
  python scripts/parse_hero11_pdfs_v2.py --pdf-dir ./Hero11_PDFs --out-dir ./out --user-marker 795832
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import time
import unicodedata
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pymupdf

DEFAULT_MATCH_GROUPS: dict[str, list[str]] = {
    "ADKR_vs_DC": ["ADKR_vs_DC__ADKR_vs_DC_rank_1.pdf"],
    "HEA_vs_SIX": ["HEA_vs_SIX__HEA_vs_SIX_rank_1.pdf"],
    "HUR_vs_HEA": ["HUR_vs_HEA__HUR_vs_HEA_rank_1.pdf"],
    "IND_vs_SL_2nd": [
        "IND_vs_SL_2nd__IND_vs_SL_rank_1.pdf",
        "IND_vs_SL_2nd__IND_vs_SL_rank_2.pdf",
    ],
    "IND_vs_SL_3rd": [
        "IND_vs_SL_3rd__IND_vs_SL_rank_1.pdf",
        "IND_vs_SL_3rd__IND_vs_SL_rank_2.pdf",
    ],
    "IND_vs_SL_ODI": ["IND_vs_SL_ODI__IND_vs_SL_rank_1.pdf"],
    "REN_vs_HUR": ["REN_vs_HUR__REN_vs_HUR_rank_1.pdf"],
    "SA-W_vs_IND-W": ["SA-W_vs_IND-W__SA-W_vs_IND-W_rank_1.pdf"],
    "SCO_vs_HUR": ["SCO_vs_HUR__SCO_vs_HUR_rank_1.pdf"],
    "SCO_vs_STA": ["SCO_vs_STA__SCO_vs_STA_rank_1.pdf"],
    "SIX_vs_HEA": ["SIX_vs_HEA__SIX_vs_HEA_rank_1.pdf"],
    "SIX_vs_REN": ["SIX_vs_REN__SIX_vs_REN_rank_1.pdf"],
    "STA_vs_HEA": ["STA_vs_HEA__STA_vs_HEA_rank_1.pdf"],
    "STA_vs_STR": ["STA_vs_STR__STA_vs_STR_rank_1.pdf"],
    "STR_vs_THU": ["STR_vs_THU__STR_vs_THU_rank_1.pdf"],
    "THU_vs_REN": ["THU_vs_REN_rank_1.pdf"],
    "HEA_vs_STR": ["HEA_vs_STR_rank_1.pdf"],
    "HUR_vs_STA": ["HUR_vs_STA_rank_1.pdf"],
    "SCO_vs_THU": ["SCO_vs_THU_rank_1.pdf"],
}

# Landscape A3 Hero11 Fair Play PDF default column boundaries (1190.55 x 841.89 pt)
# Columns: 0=Rank, 1=User, 2=P1(C), 3=P2(VC), 4=P3, ..., 12=P11
DEFAULT_BOUNDS = [
    72.52, 185.91, 285.12, 384.33, 469.37, 554.41,
    639.45, 724.49, 809.53, 894.57, 979.61, 1064.65,
]


CANONICAL_PLAYER_ALIASES: dict[str, str] = {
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


def normalize_name(raw: str) -> str:
    """Clean wrapped tokens, fix mojibake apostrophes, collapse whitespace, and canonicalize aliases."""
    s = unicodedata.normalize("NFKC", raw)
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("â€™", "'")
    s = re.sub(r"\s+", " ", s).strip()
    return CANONICAL_PLAYER_ALIASES.get(s, s)


def join_cell_lines(items: list[tuple[float, float, str]]) -> str:
    """Rejoin wrapped lines inside a single cell rectangle cleanly."""
    if not items:
        return ""
    items.sort(key=lambda t: (round(t[1] / 4.0), t[0]))
    lines: list[tuple[float, list[str]]] = []
    for _x0, y0, txt in items:
        if lines and abs(y0 - lines[-1][0]) <= 4.5:
            lines[-1][1].append(txt)
        else:
            lines.append((y0, [txt]))
    out = " ".join(lines[0][1])
    for _, toks in lines[1:]:
        nxt = " ".join(toks)
        if (
            (nxt and nxt[0].islower() and out and out[-1].isalpha())
            or (out.endswith("#") and nxt and nxt[0].isdigit())
            or (out.endswith("-") or (nxt and nxt[0] == "-"))
        ):
            out += nxt
        else:
            out += " " + nxt
    return normalize_name(out)


def detect_column_bounds(page) -> tuple[list[float], float]:
    """Detect exact X boundaries from the 13 header cell rectangles in page drawings."""
    words = page.get_text("words")
    header_y = None
    for x0, y0, _x1, _y1, txt, *_ in words:
        if txt == "Rank" and x0 < 90 and 50 < y0 < 120:
            header_y = y0
            break
    if header_y is None:
        return DEFAULT_BOUNDS, 90.0

    try:
        hdr_rects = sorted(
            (round(dr["rect"].x0, 2), round(dr["rect"].x1, 2))
            for dr in page.get_drawings()
            if dr.get("rect")
            and 18 < dr["rect"].height < 45
            and 30 < dr["rect"].width < 160
            and abs(dr["rect"].y0 - (header_y - 7.3)) < 10
        )
        dedup: list[tuple[float, float]] = []
        for x0, x1 in hdr_rects:
            if not dedup or abs(x0 - dedup[-1][0]) > 2.0:
                dedup.append((x0, x1))
        if len(dedup) == 13:
            return [r[1] for r in dedup[:12]], header_y + 16.0
    except Exception:
        pass

    return DEFAULT_BOUNDS, header_y + 16.0


def col_index(x_mid: float, bounds: list[float]) -> int:
    for i, b in enumerate(bounds):
        if x_mid < b:
            return i
    return 12


def parse_pdf_file(pdf_path: str) -> dict:
    """Parse one Hero11 Fair Play PDF strictly by cell geometry."""
    doc = pymupdf.open(pdf_path)
    p0_text = doc[0].get_text("text")
    m_members = re.search(r"Members:\s*(\d+)", p0_text)
    m_prize = re.search(r"Win Rs\.\s*([\d.]+)", p0_text)
    m_fee = re.search(r"Entry Fee Rs\.\s*([\d.]+)", p0_text)
    meta = {
        "file": Path(pdf_path).name,
        "pages": len(doc),
        "members_reported": int(m_members.group(1)) if m_members else 0,
        "prize_pool_inr": float(m_prize.group(1)) if m_prize else 0.0,
        "entry_fee_inr": float(m_fee.group(1)) if m_fee else 0.0,
    }

    bounds, _ = detect_column_bounds(doc[0])
    rows: list[tuple[int, str, tuple[str, ...]]] = []

    for pno in range(len(doc)):
        words = doc[pno].get_text("words")
        if not words:
            continue

        min_y = 95.0 if pno == 0 else 55.0
        rank_words: list[tuple[float, int]] = []
        body_words: list[tuple[float, float, int, str]] = []
        for w in words:
            x0, y0, x1, y1, txt = w[0], w[1], w[2], w[3], w[4]
            if y0 < min_y:
                continue
            xc = (x0 + x1) * 0.5
            yc = (y0 + y1) * 0.5
            ci = col_index(xc, bounds)
            if ci == 0 and txt.isdigit():
                rank_words.append((yc, int(txt)))
            else:
                body_words.append((x0, yc, ci, txt))

        if not rank_words:
            continue
        rank_words.sort(key=lambda t: t[0])

        n_r = len(rank_words)
        y_cuts = [(rank_words[i][0] + rank_words[i + 1][0]) * 0.5 for i in range(n_r - 1)]

        def row_idx(yc: float) -> int:
            for idx, cut in enumerate(y_cuts):
                if yc < cut:
                    return idx
            return n_r - 1

        max_y = rank_words[-1][0] + (
            (rank_words[-1][0] - rank_words[-2][0]) * 0.75 if n_r > 1 else 26.0
        )
        min_body_y = rank_words[0][0] - (
            (rank_words[1][0] - rank_words[0][0]) * 0.75 if n_r > 1 else 26.0
        )

        cells: list[list[list[tuple[float, float, str]]]] = [
            [[] for _ in range(13)] for _ in range(n_r)
        ]
        for x0, yc, ci, txt in body_words:
            if yc < min_body_y or yc > max_y or ci == 0:
                continue
            cells[row_idx(yc)][ci].append((x0, yc, txt))

        for ri, (_, rnum) in enumerate(rank_words):
            user = join_cell_lines(cells[ri][1])
            players = tuple(join_cell_lines(cells[ri][c]) for c in range(2, 13))
            if all(players):
                rows.append((rnum, user, players))

    doc.close()
    return {"meta": meta, "rows": rows, "bounds": bounds}


def process_match(pdf_dir_str: str, match_name: str, filenames: list[str], user_marker: str) -> dict:
    t0 = time.time()
    pdf_dir = Path(pdf_dir_str)
    all_rows: list[tuple[int, str, tuple[str, ...]]] = []
    meta_combined: dict = {
        "match": match_name,
        "files": [],
        "pages": 0,
        "members_reported": 0,
        "prize_pool_inr": 0.0,
        "entry_fee_inr": 0.0,
    }
    for fn in filenames:
        res = parse_pdf_file(str(pdf_dir / fn))
        m = res["meta"]
        meta_combined["files"].append(fn)
        meta_combined["pages"] += m["pages"]
        meta_combined["members_reported"] = max(meta_combined["members_reported"], m["members_reported"])
        meta_combined["prize_pool_inr"] = max(meta_combined["prize_pool_inr"], m["prize_pool_inr"])
        meta_combined["entry_fee_inr"] = max(meta_combined["entry_fee_inr"], m["entry_fee_inr"])
        all_rows.extend(res["rows"])

    total = len(all_rows)
    if total == 0:
        return {"match": match_name, "error": "zero_rows_parsed", **meta_combined}

    sel_raw: Counter[str] = Counter()
    c_raw: Counter[str] = Counter()
    vc_raw: Counter[str] = Counter()
    for _, _, p in all_rows:
        c_raw[p[0]] += 1
        vc_raw[p[1]] += 1
        for x in p:
            sel_raw[x] += 1

    major_players = [k for k, v in sel_raw.items() if v >= total * 0.005]
    all_rows.sort(key=lambda r: r[0])

    combo_counts: Counter[tuple] = Counter()
    combo_best_rank: dict[tuple, int] = {}
    for rank, _user, p in all_rows:
        sig = (p[0], p[1], tuple(sorted(p)))
        combo_counts[sig] += 1
        if sig not in combo_best_rank or rank < combo_best_rank[sig]:
            combo_best_rank[sig] = rank

    unique_combos = len(combo_counts)
    dup_teams = sum(cnt for cnt in combo_counts.values() if cnt > 1)
    dup_rate = dup_teams / total
    most_cloned_sig, most_cloned_count = combo_counts.most_common(1)[0]

    def team_features(rank: int, user: str, p: tuple[str, ...]) -> dict:
        c_name, vc_name = p[0], p[1]
        c_pct = c_raw[c_name] / total
        vc_pct = vc_raw[vc_name] / total
        sels = [sel_raw[x] / total for x in p]
        sig = (c_name, vc_name, tuple(sorted(p)))
        return {
            "rank": rank,
            "pct_rank": round(rank / total, 6),
            "user": user,
            "c": c_name,
            "vc": vc_name,
            "c_pct": round(c_pct, 5),
            "vc_pct": round(vc_pct, 5),
            "avg_sel": round(statistics.mean(sels), 5),
            "min_sel": round(min(sels), 5),
            "max_sel": round(max(sels), 5),
            "sum_sel": round(sum(sels), 4),
            "sub20_count": sum(1 for s in sels if s < 0.20),
            "sub10_count": sum(1 for s in sels if s < 0.10),
            "chalk70_count": sum(1 for s in sels if s >= 0.70),
            "clones": combo_counts[sig],
            "players": list(p),
        }

    r1_feat = team_features(*all_rows[0])
    top10_rows = all_rows[:10]
    top10_feats = [team_features(*r) for r in top10_rows]
    top100_rows = all_rows[: min(100, total)]

    def band_summary(sub_rows) -> dict:
        c_p, vc_p, avg_s, sub20, sub10, dup_flags = [], [], [], [], [], []
        for _r, _u, p in sub_rows:
            c_p.append(c_raw[p[0]] / total)
            vc_p.append(vc_raw[p[1]] / total)
            sels = [sel_raw[x] / total for x in p]
            avg_s.append(sum(sels) / 11.0)
            sub20.append(sum(1 for s in sels if s < 0.20))
            sub10.append(sum(1 for s in sels if s < 0.10))
            sig = (p[0], p[1], tuple(sorted(p)))
            dup_flags.append(1 if combo_counts[sig] > 1 else 0)
        return {
            "n": len(sub_rows),
            "c_pct_mean": round(statistics.mean(c_p), 5),
            "c_pct_median": round(statistics.median(c_p), 5),
            "vc_pct_mean": round(statistics.mean(vc_p), 5),
            "vc_pct_median": round(statistics.median(vc_p), 5),
            "avg_sel_mean": round(statistics.mean(avg_s), 5),
            "avg_sel_median": round(statistics.median(avg_s), 5),
            "sub20_mean": round(statistics.mean(sub20), 3),
            "sub10_mean": round(statistics.mean(sub10), 3),
            "dup_rate": round(statistics.mean(dup_flags), 5),
        }

    def quick_band(sub) -> dict:
        step = max(1, len(sub) // 10000)
        return band_summary(sub[::step])

    field_pool = all_rows[min(100, total):]
    stride = max(1, len(field_pool) // 2000)
    field_compact = []
    for r, _u, p in field_pool[::stride][:2000]:
        sels = [sel_raw[x] / total for x in p]
        sig = (p[0], p[1], tuple(sorted(p)))
        field_compact.append([
            round(c_raw[p[0]] / total, 5),
            round(vc_raw[p[1]] / total, 5),
            round(sum(sels) / 11.0, 5),
            sum(1 for s in sels if s < 0.20),
            sum(1 for s in sels if s < 0.10),
            sum(1 for s in sels if s >= 0.70),
            1 if combo_counts[sig] > 1 else 0,
            combo_counts[sig],
            round(r / total, 5),
        ])

    top100_compact = []
    for r, _u, p in top100_rows:
        sels = [sel_raw[x] / total for x in p]
        sig = (p[0], p[1], tuple(sorted(p)))
        top100_compact.append([
            r,
            round(c_raw[p[0]] / total, 5),
            round(vc_raw[p[1]] / total, 5),
            round(sum(sels) / 11.0, 5),
            sum(1 for s in sels if s < 0.20),
            sum(1 for s in sels if s < 0.10),
            sum(1 for s in sels if s >= 0.70),
            1 if combo_counts[sig] > 1 else 0,
            combo_counts[sig],
        ])

    user_entries = [team_features(*r) for r in all_rows if user_marker and user_marker in r[1]]
    elapsed = round(time.time() - t0, 1)
    print(
        f"[{match_name}] parsed={total:,} / reported={meta_combined['members_reported']:,} "
        f"({total/max(1,meta_combined['members_reported']):.1%}) unique={unique_combos:,} "
        f"dup={dup_rate:.1%} R1_C={r1_feat['c']} ({r1_feat['c_pct']*100:.2f}%) "
        f"R1_VC={r1_feat['vc']} ({r1_feat['vc_pct']*100:.2f}%) avgSel={r1_feat['avg_sel']*100:.1f}% "
        f"user={len(user_entries)} in {elapsed}s",
        flush=True,
    )

    players_table = [
        {
            "name": name,
            "sel_pct": round(cnt / total * 100, 3),
            "c_pct": round(c_raw[name] / total * 100, 3),
            "vc_pct": round(vc_raw[name] / total * 100, 3),
            "count": cnt,
        }
        for name, cnt in sel_raw.most_common(35)
    ]

    mid_lo, mid_hi = int(total * 0.25), int(total * 0.75)
    return {
        **meta_combined,
        "parsed": total,
        "coverage_pct": round(total / max(1, meta_combined["members_reported"]) * 100, 2),
        "elapsed_sec": elapsed,
        "unique_combos": unique_combos,
        "dup_teams": dup_teams,
        "dup_rate": round(dup_rate, 5),
        "most_cloned_count": most_cloned_count,
        "most_cloned_best_rank": combo_best_rank[most_cloned_sig],
        "most_cloned_c": most_cloned_sig[0],
        "most_cloned_vc": most_cloned_sig[1],
        "r1": r1_feat,
        "top10": top10_feats,
        "bands": {
            "top10": band_summary(top10_rows),
            "top100": band_summary(top100_rows),
            "top1pct": quick_band(all_rows[: max(10, int(total * 0.01))]),
            "top10pct": quick_band(all_rows[: max(10, int(total * 0.10))]),
            "middle50": quick_band(all_rows[mid_lo:mid_hi]),
            "bottom25": quick_band(all_rows[mid_hi:]),
            "field_all": quick_band(all_rows),
        },
        "user_teams": user_entries,
        "player_ownership": players_table,
        "unique_player_tokens": len(sel_raw),
        "major_player_count": len(major_players),
        "_top100_compact": top100_compact,
        "_field_sample": field_compact,
    }


def discover_exports(folder: Path) -> dict[str, list[str]]:
    """Group MATCH__contest_rank_N.pdf or MATCH_rank_N.pdf in part order.

    Use a distinct fixture/date prefix for repeat meetings. Never silently
    merge different contests, duplicate browser downloads or missing parts.
    """
    groups: dict[str, dict[int, str]] = {}
    stems: dict[str, str] = {}
    for path in sorted(folder.iterdir()):
        if not path.is_file() or path.suffix.lower() != ".pdf":
            continue
        match = re.fullmatch(r"(.+)_rank_([1-9]\d*)\.pdf", path.name, re.I)
        if not match:
            if "_rank_" in path.name.lower():
                raise ValueError(f"Check duplicate or malformed rank export: {path.name}")
            continue
        stem, number = match.groups()
        key = stem.split("__", 1)[0]
        parts = groups.setdefault(key, {})
        if not key or stems.setdefault(key, stem) != stem or int(number) in parts:
            raise ValueError(f"Ambiguous contest export: {path.name}")
        parts[int(number)] = path.name
    for key, parts in groups.items():
        if sorted(parts) != list(range(1, len(parts) + 1)):
            raise ValueError(f"Missing PDF part for {key}")
    return {k: [v[i] for i in sorted(v)] for k, v in groups.items()}


def main() -> None:
    ap = argparse.ArgumentParser(description="Parse Hero11 Fair Play PDFs using exact cell geometry.")
    ap.add_argument("--pdf-dir", type=Path, required=True, help="Directory containing Hero11 Fair Play PDFs")
    ap.add_argument("--out-dir", type=Path, required=True, help="Output directory for parsed JSON artifacts")
    ap.add_argument("--user-marker", default="795832", help="Substring identifying the target user handle")
    ap.add_argument("--workers", type=int, default=min(4, max(1, (os.cpu_count() or 2) - 1)))
    args = ap.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    t_start = time.time()

    available = discover_exports(args.pdf_dir)
    if not available:
        raise FileNotFoundError(f"No matching Hero11 PDFs found in {args.pdf_dir}")

    items = sorted(
        available.items(),
        key=lambda kv: sum((args.pdf_dir / f).stat().st_size for f in kv[1]),
        reverse=True,
    )
    print(f"Parsing {len(items)} matches with {args.workers} workers...", flush=True)

    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futs = {
            pool.submit(process_match, str(args.pdf_dir), name, files, args.user_marker): name
            for name, files in items
        }
        for fut in as_completed(futs):
            results.append(fut.result())

    for item in results:
        if not item["parsed"] or item["parsed"] != item["members_reported"]:
            raise ValueError(f"Incomplete leaderboard for {item['match']}")
    count = len(results)
    results.sort(key=lambda m: m["match"])
    train_samples = {
        m["match"]: {
            "parsed": m["parsed"],
            "top100": m.pop("_top100_compact", []),
            "field": m.pop("_field_sample", []),
        }
        for m in results
    }
    (args.out_dir / f"training_samples_{count}_matches.json").write_text(
        json.dumps(train_samples), encoding="utf-8"
    )

    total_parsed = sum(m.get("parsed", 0) for m in results)
    total_reported = sum(m.get("members_reported", 0) for m in results)
    summary = {
        "schema_version": "hero11-full-pdfs-v2",
        "matches_analyzed": len(results),
        "total_pdfs": sum(len(m.get("files", [])) for m in results),
        "total_real_teams_parsed": total_parsed,
        "total_members_reported": total_reported,
        "overall_coverage_pct": round(total_parsed / max(1, total_reported) * 100, 2),
        "total_user_teams_found": sum(len(m.get("user_teams", [])) for m in results),
        "median_dup_rate": round(statistics.median(m["dup_rate"] for m in results), 5),
        "r1_solo_rate": round(sum(1 for m in results if m["r1"]["clones"] == 1) / len(results), 4),
        "median_r1_c_pct": round(statistics.median(m["r1"]["c_pct"] for m in results), 5),
        "median_r1_vc_pct": round(statistics.median(m["r1"]["vc_pct"] for m in results), 5),
        "median_r1_avg_sel": round(statistics.median(m["r1"]["avg_sel"] for m in results), 5),
        "elapsed_total_sec": round(time.time() - t_start, 1),
        "matches": results,
    }
    out_file = args.out_dir / f"empirical-{count}-matches-full-pdfs-v2.json"
    out_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        f"DONE in {summary['elapsed_total_sec']}s! Parsed {total_parsed:,} / {total_reported:,} "
        f"({summary['overall_coverage_pct']}%) across {len(results)} matches -> {out_file}",
        flush=True,
    )


if __name__ == "__main__":
    main()

