"""Đo chất lượng tìm kiếm trên bộ câu hỏi có đáp án.

Mỗi dòng của file câu hỏi (JSONL):
  {"question": "...", "expected_doc": "ten-file.pdf", "expected_text": "cụm từ đặc trưng (tuỳ chọn)"}

Một kết quả được tính là "trúng" khi đúng tài liệu và (nếu có expected_text) chunk chứa cụm từ đó.

Chỉ số:
  hit@k  tỷ lệ câu hỏi có ít nhất một kết quả trúng trong top k (còn gọi là recall@k ở đây)
  MRR    trung bình 1/vị trí của kết quả trúng đầu tiên (càng cao càng tốt, tối đa 1)

Chạy trong container (API đang chạy):
  docker compose exec backend python /eval/run_eval.py --kb <kb_id> --questions /eval/questions.jsonl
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


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kb", required=True, help="id của bộ tài liệu")
    p.add_argument("--questions", default="/eval/questions.jsonl")
    p.add_argument("--k", type=int, default=5)
    p.add_argument("--api", default="http://localhost:8000")
    p.add_argument("--label", default="", help="tên cấu hình, ví dụ 'vector-only' hoặc 'hybrid+rerank'")
    args = p.parse_args()

    lines = Path(args.questions).read_text(encoding="utf-8").splitlines()
    items = [json.loads(line) for line in lines if line.strip() and not line.lstrip().startswith("//")]
    if not items:
        print("Không có câu hỏi nào.", file=sys.stderr)
        return 1

    details = []
    with httpx.Client(base_url=args.api, timeout=120) as client:
        for item in items:
            r = client.post(f"/api/knowledge-bases/{args.kb}/search", json={"query": item["question"], "top_k": args.k})
            r.raise_for_status()
            rank = first_hit_rank(r.json(), item["expected_doc"], item.get("expected_text"))
            details.append({"question": item["question"], "rank": rank})
            print(f"{'✓' if rank else '✗'} [{rank or '-'}] {item['question']}")

    n = len(details)
    hit = sum(1 for d in details if d["rank"]) / n
    mrr = sum(1 / d["rank"] for d in details if d["rank"]) / n
    print(f"\n{n} câu hỏi · hit@{args.k} = {hit:.1%} · MRR = {mrr:.3f}")

    out_dir = Path(args.questions).parent / "results"
    out_dir.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = out_dir / f"{stamp}{'-' + args.label if args.label else ''}.json"
    out.write_text(
        json.dumps(
            {"label": args.label, "k": args.k, "n": n, "hit_at_k": hit, "mrr": mrr, "details": details},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Đã lưu kết quả: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
