"""Lập lại chỉ mục từ khóa cho mọi chunk, ví dụ sau khi đổi KEYWORD_TOKENIZER.

docker compose exec backend python -m app.reindex_keywords
"""

import logging
import time

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.keyword_index import reindex


def main() -> None:
    logging.basicConfig(level=settings.log_level, format="%(levelname)s %(message)s")
    started = time.perf_counter()
    with SessionLocal() as db:
        n = reindex(db)
    elapsed = time.perf_counter() - started
    print(f"Đã lập chỉ mục {n} chunk (tách từ: {settings.keyword_tokenizer}) trong {elapsed:.1f} s")


if __name__ == "__main__":
    main()
