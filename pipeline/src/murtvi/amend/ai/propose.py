# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Ask the model for the requests the cache has no proposal for (docs/AI-STEPS.md).

Run on Actions (``scale.yml`` ``job=ai``) with the ``ANTHROPIC_API_KEY`` secret, never in a
build: the build only reads the cache. Each request is asked once; a proposal the gate
refuses is asked once more with the gate's reason; every attempt goes into the request's
cache file, whatever it says. A cost cap stops the run before it is passed (``--budget``, in
US dollars; ``--dry-run`` asks nothing and estimates). The key is read by the SDK from the
environment and never printed.
"""

from __future__ import annotations

import datetime as dt
import json
import threading
from collections import Counter
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from typing import Any

from murtvi.amend.ai.applier import accepted_attempt
from murtvi.amend.ai.gate import edits_from, gate
from murtvi.amend.ai.request import (
    MODEL,
    OUTPUT_SCHEMA,
    PROMPT_VERSION,
    RETRY,
    SYSTEM,
    canonical,
    gate_input,
    prompt_sha256,
    signature,
    user_message,
)
from murtvi.amend.ai.store import ProposalStore

#: US dollars per million tokens (input, output), from the Claude API price list
#: (checked 18.12.2026). A server-side fallback bills at the fallback model's rates.
PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-5-5": (4.0, 20.0),
    "claude-opus-5": (5.0, 25.0),
    "claude-opus-4-8": (5.0, 25.0),
}
#: Prompt caching rates relative to input (writes, reads)
CACHE_WRITE, CACHE_READ = 1.25, 0.10
#: The server-side refusal fallback (beta): Anthropic's recommended model per category
FALLBACK_BETA = "server-side-fallback-2026-07-01"
EFFORT = "high"
MAX_TOKENS = 16000
#: A proposal the gate refuses is asked once more, with the reason
MAX_ATTEMPTS = 2
#: For the estimate of a dry run: characters per token of Bulgarian legal text and JSON, and
#: tokens an answer takes with its thinking
CHARS_PER_TOKEN = 2.6
EST_OUTPUT_TOKENS = 2500


def _get(obj: Any, name: str) -> Any:
    return getattr(obj, name, None) if not isinstance(obj, dict) else obj.get(name)


def usage_cost(resp: Any) -> tuple[dict[str, Any], float]:
    """The tokens of a response, per attempt the API made (``usage.iterations`` when a
    fallback ran, else ``usage``), and their price in dollars."""
    usage = _get(resp, "usage")
    its = _get(usage, "iterations") or [usage]
    total = 0.0
    rows = []
    for it in its:
        model = _get(it, "model") or _get(resp, "model") or MODEL
        pin, pout = PRICES.get(model, PRICES[MODEL])
        inp = _get(it, "input_tokens") or 0
        out = _get(it, "output_tokens") or 0
        cw = _get(it, "cache_creation_input_tokens") or 0
        cr = _get(it, "cache_read_input_tokens") or 0
        total += (inp * pin + cw * pin * CACHE_WRITE + cr * pin * CACHE_READ + out * pout) / 1e6
        rows.append({"model": model, "type": _get(it, "type") or "message", "input": inp,
                     "output": out, "cacheWrite": cw, "cacheRead": cr})  # fmt: skip
    return {"iterations": rows}, round(total, 6)


def estimate(req: dict[str, Any]) -> float:
    """A dry run's guess at one request's cost (one attempt)."""
    chars = len(SYSTEM) + len(canonical(OUTPUT_SCHEMA)) + len(user_message(req))
    tokens_in = chars / CHARS_PER_TOKEN
    pin, pout = PRICES[MODEL]
    return (tokens_in * pin + EST_OUTPUT_TOKENS * pout) / 1e6


def _now() -> str:
    return dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _text(content: Any) -> str | None:
    for b in content or []:
        if _get(b, "type") == "text":
            t = _get(b, "text")
            return str(t) if t is not None else None
    return None


def ask(client: Any, messages: list[dict[str, Any]]) -> Any:
    """One Messages API call: adaptive thinking, structured output, refusal fallback."""
    return client.beta.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        betas=[FALLBACK_BETA],
        fallbacks="default",
        thinking={"type": "adaptive"},
        output_config={
            "effort": EFFORT,
            "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA},
        },
        system=SYSTEM,
        messages=messages,
    )


def attempt_record(resp: Any) -> dict[str, Any]:
    """What an answer says: its proposal (None on a refusal or a cut-off), who served it."""
    usage, cost = usage_cost(resp)
    stop = _get(resp, "stop_reason")
    proposal: dict[str, Any] | None = None
    error = None
    if stop in ("end_turn", "stop_sequence"):
        text = _text(_get(resp, "content"))
        try:
            proposal = json.loads(text) if text else None
        except json.JSONDecodeError as e:
            error = f"answer is not JSON: {e}"
    rec: dict[str, Any] = {
        "proposal": proposal,
        "servedBy": _get(resp, "model") or MODEL,
        "stopReason": stop,
        "requestId": _get(resp, "_request_id"),
        "usage": usage,
        "costUsd": cost,
        "at": _now(),
    }
    details = _get(resp, "stop_details")
    if stop == "refusal" and details is not None:
        rec["refusal"] = {"category": _get(details, "category"),
                          "explanation": _get(details, "explanation")}  # fmt: skip
    if error:
        rec["error"] = error
    return rec


def propose_one(client: Any, req: dict[str, Any]) -> dict[str, Any]:
    """Ask, gate, ask once more with the gate's reason if it refused: the cache record."""
    inp = gate_input(req)
    messages: list[dict[str, Any]] = [{"role": "user", "content": user_message(req)}]
    attempts: list[dict[str, Any]] = []
    for _ in range(MAX_ATTEMPTS):
        resp = ask(client, messages)
        a = attempt_record(resp)
        p = a["proposal"]
        if p and p.get("applicable"):
            res = gate(inp, edits_from(p), reparse=signature)
            a["gate"] = res.to_json()
            attempts.append(a)
            if res.ok:
                break
            messages += [
                {"role": "assistant", "content": _get(resp, "content")},
                {"role": "user", "content": RETRY.format(reason=res.reason())},
            ]
            continue
        attempts.append(a)
        break
    return {
        "key": req["key"],
        "request": req,
        "model": MODEL,
        "promptVersion": PROMPT_VERSION,
        "promptSha256": prompt_sha256(),
        "attempts": attempts,
        "costUsd": round(sum(a["costUsd"] for a in attempts), 6),
    }


def outcome(req: dict[str, Any], record: dict[str, Any]) -> str:
    """accepted | refused | declined | no-answer, as the build will read the record."""
    n, attempt, res = accepted_attempt(req, record)
    if n is not None:
        return "accepted"
    if res is not None:
        return "refused"
    if attempt is not None and attempt.get("proposal") is not None:
        return "declined"
    return "no-answer"


class _NoError(Exception):
    """Stands for the SDK's errors when the SDK is not installed (a recorded client)."""


def _api_errors() -> tuple[type[BaseException], type[BaseException], type[BaseException]]:
    try:
        import anthropic  # noqa: PLC0415 - an optional dependency
    except ImportError:
        return _NoError, _NoError, _NoError
    return anthropic.AuthenticationError, anthropic.APIStatusError, anthropic.APIConnectionError


@dataclass
class Report:
    requests: int = 0
    cached: int = 0
    asked: int = 0
    skipped_budget: int = 0
    errors: list[str] = field(default_factory=list)
    outcomes: Counter[str] = field(default_factory=Counter)
    by_act: dict[str, Counter[str]] = field(default_factory=dict)
    cost_usd: float = 0.0
    estimate_usd: float = 0.0
    budget_usd: float = 0.0
    dry_run: bool = False

    def count(self, act: str, what: str) -> None:
        self.outcomes[what] += 1
        self.by_act.setdefault(act, Counter())[what] += 1

    def to_json(self) -> dict[str, Any]:
        return {
            "model": MODEL,
            "promptVersion": PROMPT_VERSION,
            "promptSha256": prompt_sha256(),
            "requests": self.requests,
            "cached": self.cached,
            "asked": self.asked,
            "skippedBudget": self.skipped_budget,
            "errors": self.errors,
            "outcomes": dict(sorted(self.outcomes.items())),
            "byAct": {a: dict(sorted(c.items())) for a, c in sorted(self.by_act.items())},
            "costUsd": round(self.cost_usd, 4),
            "estimateUsd": round(self.estimate_usd, 4),
            "budgetUsd": self.budget_usd,
            "dryRun": self.dry_run,
        }

    def markdown(self) -> str:
        lines = [
            f"AI step proposals ({MODEL}, prompt v{PROMPT_VERSION}"
            f"{', dry run' if self.dry_run else ''})",
            "",
            f"- requests: {self.requests}; in the cache already: {self.cached}; asked now: "
            f"{self.asked}; left for the budget: {self.skipped_budget}; errors: "
            f"{len(self.errors)}",
            "- outcomes (as the build reads them): "
            + (", ".join(f"{k} {v}" for k, v in sorted(self.outcomes.items())) or "none"),
            f"- cost: ${self.cost_usd:.2f} of a ${self.budget_usd:.2f} cap"
            + (
                f"; estimate for the requests not cached: ${self.estimate_usd:.2f}"
                if self.estimate_usd
                else ""
            ),
        ]
        if self.by_act:
            lines += ["", "| act | " + " | ".join(sorted(self.outcomes)) + " |",
                      "|---|" + "---:|" * len(self.outcomes)]  # fmt: skip
            for a, c in sorted(self.by_act.items()):
                cells = " | ".join(str(c.get(k, 0)) for k in sorted(self.outcomes))
                lines.append(f"| {a} | {cells} |")
        if self.errors:
            lines += ["", "Errors:", *(f"- {e}" for e in self.errors[:30])]
        return "\n".join(lines)


def run(
    requests: list[dict[str, Any]],
    store: ProposalStore,
    *,
    budget_usd: float,
    dry_run: bool = False,
    workers: int = 6,
    client_factory: Callable[[], Any] | None = None,
    log: Callable[[str], None] = print,
) -> Report:
    """Fill the cache for ``requests``; returns what happened. A request whose file exists is
    never asked again (its outcome is the build's)."""
    rep = Report(requests=len(requests), budget_usd=budget_usd, dry_run=dry_run)
    todo: list[dict[str, Any]] = []
    for req in requests:
        rec = store.get(req["key"])
        if rec is not None:
            rep.cached += 1
            rep.count(req["act"], outcome(req, rec))
        else:
            todo.append(req)
    rep.estimate_usd = sum(estimate(r) for r in todo)
    if dry_run or not todo:
        for r in todo:
            rep.count(r["act"], "pending")
        return rep
    if client_factory is None:
        import anthropic  # noqa: PLC0415 - an optional dependency, for this command only

        def client_factory() -> Any:
            return anthropic.Anthropic(max_retries=4)

    client = client_factory()
    lock = threading.Lock()
    dearest = max(estimate(r) for r in todo)
    stop = threading.Event()

    auth_error, status_error, conn_error = _api_errors()

    def one(req: dict[str, Any]) -> None:
        nonlocal dearest
        try:
            rec = propose_one(client, req)
        except auth_error:
            stop.set()
            with lock:
                rep.errors.append("authentication failed: the API key is missing or invalid")
            return
        except status_error as e:
            with lock:
                code = getattr(e, "status_code", "?")
                rep.errors.append(f"{req['key'][:12]} {req['act']}: HTTP {code}")
            return
        except conn_error:
            with lock:
                rep.errors.append(f"{req['key'][:12]} {req['act']}: connection failed")
            return
        store.put(rec)
        with lock:
            rep.asked += 1
            rep.cost_usd += rec["costUsd"]
            dearest = max(dearest, rec["costUsd"])
            rep.count(req["act"], outcome(req, rec))
            if rep.asked % 25 == 0:
                log(f"ai: {rep.asked} asked, ${rep.cost_usd:.2f}")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        running: set[Future[None]] = set()
        for i, req in enumerate(todo):
            while len(running) >= workers:
                done, running = wait(running, return_when=FIRST_COMPLETED)
                for f in done:
                    f.result()
            with lock:
                # every request in flight may cost as much as the dearest so far
                over = rep.cost_usd + (len(running) + 1) * dearest > budget_usd
            if stop.is_set() or over:
                rep.skipped_budget += len(todo) - i
                for r in todo[i:]:
                    rep.count(r["act"], "pending")
                break
            running.add(pool.submit(one, req))
        done, _ = wait(running)
        for f in done:
            f.result()  # an unexpected error stops the run (what was cached stays)
    return rep
