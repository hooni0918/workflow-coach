"""터미널 데모 드라이버 (rich): 제출물 → 스트리밍 피드백 → 승인/편집/반려 게이트."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import tempfile
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from coach.agent import run_session
from coach.hitl import CoachDecision, make_gate
from coach.schema import DIMENSION_LABELS_KO, CoachFeedback

console = Console()


def _render_draft(draft: CoachFeedback) -> None:
    console.rule("[bold]코칭 피드백 초안")
    if draft.strengths:
        console.print(Panel("\n".join(f"• {s}" for s in draft.strengths), title="강점", border_style="green"))
    table = Table(title="루브릭 (1–5)")
    table.add_column("차원")
    table.add_column("점수", justify="center")
    table.add_column("근거")
    table.add_column("사람검토", justify="center")
    for r in draft.rubric:
        table.add_row(
            DIMENSION_LABELS_KO.get(r.dimension.value, r.dimension.value),
            f"{r.score}/5",
            r.rationale,
            "⚠" if r.needs_human_review else "",
        )
    console.print(table)
    for imp in draft.improvements:
        body = f"[bold]왜 중요[/]: {imp.why_it_matters}\n[bold]생각해볼 질문[/]: {imp.socratic_question}"
        if imp.concrete_next_step:
            body += f"\n[bold]다음 한 걸음[/]: {imp.concrete_next_step}"
        console.print(Panel(body, title=f"개선: {imp.title}", border_style="yellow"))
    if draft.overall:
        console.print(Panel(draft.overall, title="총평", border_style="cyan"))


def _edit_in_editor(draft: CoachFeedback) -> CoachFeedback:
    editor = os.environ.get("EDITOR", "nano")
    with tempfile.NamedTemporaryFile("w+", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(draft.model_dump(), f, ensure_ascii=False, indent=2)
        path = f.name
    subprocess.call([editor, path])
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return CoachFeedback.model_validate(data)


async def _get_decision(draft: CoachFeedback, round_no: int) -> CoachDecision:
    _render_draft(draft)
    ans = (await asyncio.to_thread(input, f"[라운드 {round_no}] 승인(a) / 편집(e) / 반려(r)? ")).strip().lower()
    if ans.startswith("a"):
        return CoachDecision("approve")
    if ans.startswith("e"):
        edited = await asyncio.to_thread(_edit_in_editor, draft)
        return CoachDecision("edit", edited=edited)
    notes = (await asyncio.to_thread(input, "반려 사유(에이전트가 반영해 재작성): ")).strip()
    return CoachDecision("reject", notes=notes)


def _on_event(kind: str, payload: dict) -> None:
    if kind == "text":
        console.print(payload["text"], end="")
    elif kind == "tool":
        console.print(f"\n[dim]· {payload['label']}[/]")
    elif kind == "done":
        console.print("\n[bold green]피드백 전달 완료[/]")


def main() -> int:
    ap = argparse.ArgumentParser(prog="coach", description="AI/자동화 워크플로우 코칭 피드백 (HITL)")
    ap.add_argument("--submission", required=True, type=Path, help="제출물 마크다운 파일 경로")
    args = ap.parse_args()
    submission = args.submission.read_text(encoding="utf-8")
    gate = make_gate(_get_decision)
    asyncio.run(run_session(submission, gate, _on_event))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
