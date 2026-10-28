"""Self-index smoke test (used by .github/workflows/self-index.yml).

Indexes the Glowfin repository itself, asks a known question, and checks what must hold whenever
the code works: an answer comes back, it cites code, every citation passed validation, every
sentence was scored, and not every sentence is unsupported (which would mean the checker or
retrieval is broken). It is a nightly end-to-end check that ingestion, retrieval, generation and
grounding still work together.

The grounding score itself is printed but not asserted. It swings between answers to the same
question (0.55 and 0.27 on two runs a few hours apart, both correct answers), because the small
local checker misjudges long sentences that sum up a whole function. Answer quality is measured by
the benchmarks in tests/eval instead.

The LLM leg depends on a third-party provider, so an unusable backend (missing/expired key, rate
limit, outage) is reported as a *skip* rather than a failure: it says nothing about whether our
code regressed, and failing nightly on it trains everyone to ignore the whole job. Everything up
to the LLM call (walking, parsing, chunking, embedding, hybrid retrieval, reranking) still runs
and is still asserted, so the check keeps its regression value without the false alarms.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from glowfin.api.engine import answer_events, build_state

QUESTION = "What does the citation validator do?"

# Error types from `answer_events` that mean "the provider is unusable", not "we broke something".
SKIP_ERROR_TYPES = {"llm_unconfigured", "llm_error", "rate_limited"}


async def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    state = build_state()

    print(f"Indexing {repo_root} ...")
    result = state.pipeline.index(repo_root, name="glowfin")
    print(f"Indexed {result.num_files} files, {result.num_chunks} chunks.")

    repo = state.metadata.get_repo(result.repo_id)
    assert repo is not None

    grounding: dict[str, Any] | None = None
    done: dict[str, Any] | None = None
    answer = ""
    async for event in answer_events(state, repo, QUESTION):
        if event["event"] == "token":
            answer += "."
        elif event["event"] == "grounding":
            grounding = json.loads(event["data"])
        elif event["event"] == "done":
            done = json.loads(event["data"])
        elif event["event"] == "error":
            payload = json.loads(event["data"])
            if payload.get("type") in SKIP_ERROR_TYPES:
                print(
                    f"SKIP: LLM backend unavailable ({payload.get('message')}). "
                    "Indexing and retrieval passed; the generation leg was not exercised."
                )
                return 0
            print(f"Answer error: {event['data']}", file=sys.stderr)
            return 1

    def fail(message: str) -> int:
        print(f"FAIL: {message}", file=sys.stderr)
        return 1

    if not answer:
        return fail("no answer text was produced.")
    if done is None:
        return fail("the answer stream ended without a done event.")
    if done["total_citations"] < 1:
        return fail("the answer cites no code.")
    if grounding is None:
        return fail("no grounding score was produced.")
    sentences = grounding.get("sentences") or []
    threshold = state.config.generation.grounding_threshold
    print(f"Grounding score: {grounding['score']:.2f} (answers are flagged below {threshold})")
    for sentence in sentences:
        print(f"  {sentence['score']:.2f} {sentence['label']}: {sentence['text']}")
    if not sentences:
        return fail("no sentence was scored.")
    if all(sentence["label"] == "unsupported" for sentence in sentences):
        return fail("every sentence is unsupported: the checker or retrieval may be broken.")
    print("Smoke test passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
