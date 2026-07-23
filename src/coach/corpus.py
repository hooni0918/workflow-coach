"""코퍼스 로딩 + 로컬 임베딩 + 코사인 검색 (RAG).

CLI:
  python -m coach.corpus build [--force]   # 임베딩 캐시 생성
  python -m coach.corpus query "질문"       # 상위 카드 출력

주의: 라이브러리 함수(build/retrieve)는 stdout에 아무것도 출력하지 않는다
(MCP stdio 서버가 이 모듈을 import 하므로). 진행 로그는 stderr(logging)로만.
"""

from __future__ import annotations

import hashlib
import logging
import os
import sys
from dataclasses import dataclass

import frontmatter
import numpy as np

from coach import config
from coach.schema import Card

logger = logging.getLogger("coach.corpus")

# HF/sentence-transformers가 stdout을 오염시키지 않도록 (MCP stdio 대비)
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

_model = None
_cache_state: dict = {}


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        logger.info("임베딩 모델 로딩: %s", config.EMBED_MODEL)
        _model = SentenceTransformer(config.EMBED_MODEL)
    return _model


def load_cards() -> list[Card]:
    cards: list[Card] = []
    if not config.CORPUS_DIR.exists():
        return cards
    for path in sorted(config.CORPUS_DIR.glob("*.md")):
        post = frontmatter.load(str(path))
        meta = dict(post.metadata)
        meta.setdefault("id", path.stem)
        cards.append(Card(body=post.content.strip(), **meta))
    return cards


def _passage_text(card: Card) -> str:
    return f"passage: {card.title}\n{' '.join(card.tags)}\n{card.body}"


def _signature(cards: list[Card]) -> str:
    h = hashlib.sha256()
    for c in cards:
        h.update(c.id.encode())
        h.update(_passage_text(c).encode())
    h.update(config.EMBED_MODEL.encode())
    return h.hexdigest()


def build(force: bool = False) -> tuple[list[Card], np.ndarray]:
    """카드를 로드하고 임베딩을 (캐시가 유효하면 재사용) 반환한다."""
    cards = load_cards()
    if not cards:
        raise SystemExit(f"카드가 없습니다: {config.CORPUS_DIR}")
    sig = _signature(cards)
    cache = config.EMBEDDINGS_CACHE
    if cache.exists() and not force:
        try:
            data = np.load(cache, allow_pickle=True)
            if (
                "signature" in data.files
                and str(data["signature"]) == sig
                and list(map(str, data["ids"])) == [c.id for c in cards]
            ):
                return cards, np.asarray(data["vectors"], dtype=np.float32)
        except Exception as e:  # 손상된 캐시 등 → 재생성
            logger.warning("캐시 로드 실패, 재생성: %s", e)

    model = _get_model()
    vectors = model.encode([_passage_text(c) for c in cards], normalize_embeddings=True)
    vectors = np.asarray(vectors, dtype=np.float32)
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez(cache, ids=np.array([c.id for c in cards]), vectors=vectors, signature=sig)
    logger.info("임베딩 캐시 저장: %s (%d cards)", cache, len(cards))
    return cards, vectors


@dataclass
class Hit:
    card: Card
    score: float


def _section(body: str, heading: str) -> str:
    """## <heading> 섹션 본문 추출."""
    out: list[str] = []
    capture = False
    for line in body.splitlines():
        if line.strip().startswith("## "):
            capture = line.strip("# ").strip() == heading
            continue
        if capture:
            out.append(line)
    return "\n".join(out).strip()


def coaching_questions(card: Card) -> list[str]:
    sec = _section(card.body, "코칭 질문")
    return [ln.lstrip("-* ").strip() for ln in sec.splitlines() if ln.strip().startswith(("-", "*"))]


def excerpt(card: Card, limit: int = 400) -> str:
    principle = _section(card.body, "원칙")
    why = _section(card.body, "왜 중요한가")
    text = principle + (("\n\n" + why) if why else "")
    text = text or card.body
    return text[:limit].strip()


def retrieve(query: str, k: int | None = None) -> list[Hit]:
    """질문과 의미적으로 가까운 카드 상위 k개를 반환한다."""
    k = k or config.TOP_K
    cards = _cache_state.get("cards")
    vectors = _cache_state.get("vectors")
    if cards is None:
        cards, vectors = build()
        _cache_state["cards"], _cache_state["vectors"] = cards, vectors
    model = _get_model()
    q = np.asarray(model.encode([f"query: {query}"], normalize_embeddings=True), dtype=np.float32)[0]
    sims = vectors @ q
    idx = np.argsort(-sims)[:k]
    return [Hit(card=cards[i], score=float(sims[i])) for i in idx]


def _main(argv: list[str]) -> int:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")
    cmd = argv[0] if argv else "build"
    if cmd == "build":
        cards, _ = build(force="--force" in argv)
        print(f"built embeddings for {len(cards)} cards")
        return 0
    if cmd == "query":
        if len(argv) < 2:
            print('usage: python -m coach.corpus query "..."', file=sys.stderr)
            return 2
        for hit in retrieve(argv[1]):
            print(f"[{hit.score:.3f}] {hit.card.id} — {hit.card.title}")
        return 0
    print(f"unknown command: {cmd}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
