"""Đo chất lượng tìm kiếm trên bộ câu hỏi có đáp án.

Mỗi dòng của file câu hỏi (JSONL):
  {"question": "...", "expected_doc": "ten-file.pdf", "expected_text": "cụm từ đặc trưng (tuỳ chọn)",
   "kind": "nhóm câu hỏi (tuỳ chọn)"}

Một kết quả được tính là "trúng" khi đúng tài liệu và (nếu có expected_text) chunk chứa cụm từ đó.
Câu có "expected_doc": null là câu tài liệu không trả lời được: không tính vào hit@k, chỉ ghi lại
điểm tương đồng cao nhất để so với câu có đáp án (dùng khi chọn ngưỡng min_score).

Chỉ số:
  hit@n  tỷ lệ câu hỏi có ít nhất một kết quả trúng trong top n (n = 1, 3 và k)
  MRR    trung bình 1/vị trí của kết quả trúng đầu tiên (càng cao càng tốt, tối đa 1)

Chạy trong container (API đang chạy):
  docker compose exec backend python /eval/run_eval.py --questions /eval/legal-v1.jsonl   # mọi bộ tài liệu
  docker compose exec backend python /eval/run_eval.py --kb <kb_id> --questions /eval/legal-v1.jsonl
"""

import argparse
import json
import sys
import time
from pathlib import Path

import httpx


def normalize(s: str) -> str:
    return " ".join(s.lower().split())


def first_hit_rank(results: list[dict], expected_doc: str, expected_text: str | None) -> int | None:
    for rank, r in enumerate(results, start=1):
        if r["filename"] != expected_doc:
            continue
        if expected_text is None or normalize(expected_text) in normalize(r["content"]):
            return rank
    return None


def summarize(rows: list[dict], cuts: list[int]) -> dict:
    n = len(rows)
    out = {f"hit_at_{c}": sum(1 for d in rows if d["rank"] and d["rank"] <= c) / n for c in cuts}
    out["mrr"] = sum(1 / d["rank"] for d in rows if d["rank"]) / n
    return out


def describe(m: dict, cuts: list[int]) -> str:
    hits = " · ".join(f"hit@{c} = {m[f'hit_at_{c}']:.1%}" for c in cuts)
    return f"{hits} · MRR = {m['mrr']:.3f}"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kb", help="id của bộ tài liệu; bỏ trống để tìm trên mọi bộ tài liệu")
    p.add_argument("--questions", default="/eval/questions.jsonl")
    p.add_argument("--k", type=int, default=5)
    p.add_argument("--api", default="http://localhost:8000")
    p.add_argument("--mode", choices=["vector", "keyword", "hybrid"], help="bỏ trống = theo cấu hình máy chủ")
    p.add_argument("--rerank", choices=["on", "off"], help="bật/tắt rerank; bỏ trống = theo cấu hình máy chủ")
    p.add_argument("--rewrite", choices=["on", "off"], help="viết lại câu hỏi; bỏ trống = theo cấu hình")
    p.add_argument("--label", default="", help="tên cấu hình, ví dụ 'vector-only' hoặc 'hybrid+rerank'")
    args = p.parse_args()

    lines = Path(args.questions).read_text(encoding="utf-8").splitlines()
    items = [json.loads(line) for line in lines if line.strip() and not line.lstrip().startswith("//")]
    if not items:
        print("Không có câu hỏi nào.", file=sys.stderr)
        return 1

    url = f"/api/knowledge-bases/{args.kb}/search" if args.kb else "/api/search"
    details: list[dict] = []
    negatives: list[dict] = []
    started = time.perf_counter()
    rerank = {"on": True, "off": False}.get(args.rerank)
    rewrite = {"on": True, "off": False}.get(args.rewrite)
    with httpx.Client(base_url=args.api, timeout=300) as client:
        for item in items:
            r = client.post(
                url,
                json={
                    "query": item["question"],
                    "top_k": args.k,
                    "mode": args.mode,
                    "rerank": rerank,
                    "rewrite": rewrite,
                },
            )
            r.raise_for_status()
            results = r.json()
            # Có rerank thì điểm đáng tin để đặt ngưỡng là điểm rerank, không phải cosine.
            top = (results[0].get("rerank_score") or results[0]["score"]) if results else 0.0
            if item.get("expected_doc") is None:
                negatives.append({"question": item["question"], "top_score": top})
                print(f"∅ [{top:.3f}] {item['question']}")
                continue
            rank = first_hit_rank(results, item["expected_doc"], item.get("expected_text"))
            details.append(
                {"question": item["question"], "kind": item.get("kind"), "rank": rank, "top_score": top}
            )
            print(f"{'✓' if rank else '✗'} [{rank or '-'}] {item['question']}")
    per_query = (time.perf_counter() - started) / len(items)

    cuts = sorted(c for c in {1, 3, args.k} if c <= args.k)
    scope = f"bộ {args.kb}" if args.kb else "mọi bộ tài liệu"
    metrics: dict = {}
    by_kind: dict = {}
    print()
    if details:
        metrics = summarize(details, cuts)
        print(f"{len(details)} câu có đáp án ({scope}) · {describe(metrics, cuts)} · {per_query:.2f} s/câu")
        for kind in sorted({d["kind"] for d in details if d["kind"]}):
            rows = [d for d in details if d["kind"] == kind]
            by_kind[kind] = summarize(rows, cuts)
            print(f"  {kind:<11} {len(rows):>2} câu · {describe(by_kind[kind], cuts)}")
    if negatives:
        neg = [x["top_score"] for x in negatives]
        pos = [d["top_score"] for d in details]
        print(
            f"{len(negatives)} câu không có đáp án · điểm cao nhất: trung bình {sum(neg) / len(neg):.3f},"
            f" lớn nhất {max(neg):.3f}"
            + (
                f" (câu có đáp án: trung bình {sum(pos) / len(pos):.3f}, nhỏ nhất {min(pos):.3f})"
                if pos
                else ""
            )
        )

    out_dir = Path(args.questions).parent / "results"
    out_dir.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = out_dir / f"{stamp}-{Path(args.questions).stem}{'-' + args.label if args.label else ''}.json"
    out.write_text(
        json.dumps(
            {
                "label": args.label,
                "mode": args.mode,
                "rerank": args.rerank,
                "rewrite": args.rewrite,
                "questions": Path(args.questions).name,
                "kb": args.kb,
                "k": args.k,
                "n": len(details),
                **metrics,
                "by_kind": by_kind,
                "seconds_per_query": per_query,
                "details": details,
                "negatives": negatives,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Đã lưu kết quả: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
