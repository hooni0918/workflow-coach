"""전역 설정: 경로 · 모델 · 검색/루프 상수. 모두 환경변수로 override 가능."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# --- 경로 ---
SRC_DIR = Path(__file__).resolve().parent  # .../src/coach
PROJECT_ROOT = SRC_DIR.parent.parent  # 레포 루트
CORPUS_DIR = PROJECT_ROOT / "corpus" / "cards"
EMBEDDINGS_CACHE = PROJECT_ROOT / "corpus" / "embeddings.npz"
MCP_SERVER_PATH = SRC_DIR / "mcp_server.py"

# --- 모델 ---
# Claude Agent SDK가 사용하는 모델. 별칭("sonnet"/"opus") 또는 전체 model id 허용.
MODEL = os.environ.get("COACH_MODEL", "sonnet")
# 로컬 임베딩 모델 (한국어 지원, 추가 API 키 불필요).
EMBED_MODEL = os.environ.get("COACH_EMBED_MODEL", "intfloat/multilingual-e5-small")

# --- 검색 / 루프 상수 ---
TOP_K = int(os.environ.get("COACH_TOP_K", "3"))
MAX_REVISION_ROUNDS = int(os.environ.get("COACH_MAX_REVISION_ROUNDS", "3"))
