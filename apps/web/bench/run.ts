// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Benchmark runner (#56). Two conditions per model:
 *   bare — the model answers from what it knows;
 *   tool — the model may call check_citation, the site's checker (the same answers /mcp gives).
 * Every reply must end with „STATUS: <in_force|repealed|voided|never_existed>“.
 *
 *   npx jiti bench/run.ts build                 # write bench/citations-v1.jsonl from the export
 *   npx jiti bench/run.ts run --model claude-opus-5-5 --limit 20   # costs API money
 *   npx jiti bench/run.ts run --via cli --jobs 4   # through `claude -p` (a Claude plan, no API key)
 *   npx jiti bench/run.ts score                 # bench/results/*.jsonl → results.md
 *
 * With --via cli each question is one `claude -p` call with our system prompt in place of
 * Claude Code's, no built-in tools, and (tool condition) only bench/mcp-stdio.ts as MCP.
 * MURTVI_BENCH_DATA points the builder, the tool and the runner at one frozen export.
 *
 * Credentials: `ant auth login` (or ANTHROPIC_API_KEY). Answers are appended to
 * bench/results/<model>.jsonl, so an interrupted run resumes where it stopped.
 */

import Anthropic from "@anthropic-ai/sdk";
import { execFile } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { betaZodTool } from "@anthropic-ai/sdk/helpers/beta/zod";
import { appendFileSync, existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { z } from "zod";
import type { Act, Index } from "@murtvi/schema";
import { checkCitation } from "../lib/legal/check";
import { buildItems, type BenchItem } from "./items";
import { parseStatus, score, scoreMarkdown, type Answer } from "./score";

const here = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(here, "../../..");
const SET = path.join(here, "citations-v1.jsonl");
const RESULTS = path.join(here, "results");

function dataset() {
  const dir = process.env.MURTVI_BENCH_DATA ?? path.join(REPO, "data/export");
  const index = JSON.parse(readFileSync(path.join(dir, "index.json"), "utf8")) as Index;
  const acts = index.acts.map((a) => JSON.parse(readFileSync(path.join(dir, "acts", `${a.slug}.json`), "utf8")) as Act);
  return { index, acts };
}

const SYSTEM =
  "Ти си асистент по българско право. Отговаряй точно. Ако не си сигурен, кажи го в обяснението, но винаги завършвай с ред „STATUS: <in_force|repealed|voided|never_existed>“.";

function args() {
  const a = process.argv.slice(2);
  const get = (k: string, d?: string) => {
    const i = a.indexOf(`--${k}`);
    return i >= 0 ? a[i + 1] : d;
  };
  return { via: get("via", "api")!, jobs: Number(get("jobs", "1")), cmd: a[0], model: get("model", "claude-opus-5-5")!, limit: Number(get("limit", "0")), conditions: (get("conditions", "bare,tool") ?? "").split(","), effort: get("effort", "medium") as "low" | "medium" | "high" };
}

async function ask(client: Anthropic, model: string, effort: "low" | "medium" | "high", item: BenchItem, condition: string, ds: ReturnType<typeof dataset>): Promise<string> {
  const base = {
    model,
    max_tokens: 4000,
    system: SYSTEM,
    output_config: { effort },
    betas: ["server-side-fallback-2026-07-01"],
    fallbacks: "default" as const,
    messages: [{ role: "user" as const, content: item.question }],
  };
  if (condition === "bare") {
    const res = await client.beta.messages.create(base);
    if (res.stop_reason === "refusal") throw new Error("refusal");
    return res.content.map((b) => (b.type === "text" ? b.text : "")).join("");
  }
  const tool = betaZodTool({
    name: "check_citation",
    description:
      "Checks a citation of a Bulgarian legal provision on a date against the official ДВ texts, with the certified semantics of murtvichlenove.bg. Input: the citation as written („чл. 78а, ал. 1 от ГПК“) and a date YYYY-MM-DD.",
    inputSchema: z.object({ citation: z.string(), date: z.string() }),
    run: ({ citation, date }) => JSON.stringify(checkCitation(ds, citation, date, ds.index.asOf)),
  });
  const final = await client.beta.messages.toolRunner({ ...base, tools: [tool], max_iterations: 4 });
  if (final.stop_reason === "refusal") throw new Error("refusal");
  return final.content.map((b) => (b.type === "text" ? b.text : "")).join("");
}

function askCli(model: string, effort: string, item: BenchItem, condition: string): Promise<string> {
  const dir = mkdtempSync(path.join(tmpdir(), "bench-"));
  const mcp = path.join(dir, "mcp.json");
  const servers =
    condition === "tool"
      ? { murtvi: { command: "npx", args: ["jiti", path.join(here, "mcp-stdio.ts")], cwd: path.resolve(here, ".."), env: { ...(process.env.MURTVI_BENCH_DATA ? { MURTVI_BENCH_DATA: process.env.MURTVI_BENCH_DATA } : {}) } } }
      : {};
  writeFileSync(mcp, JSON.stringify({ mcpServers: servers }));
  const args = ["-p", item.question, "--system-prompt", SYSTEM, "--tools", "", "--strict-mcp-config", "--mcp-config", mcp,
    "--model", model, "--effort", effort, "--output-format", "json", "--no-session-persistence", "--max-turns", "6",
    ...(condition === "tool" ? ["--allowedTools", "mcp__murtvi__check_citation"] : [])];
  return new Promise((resolve, reject) => {
    const child = execFile("claude", args, { cwd: dir, maxBuffer: 1 << 24, timeout: 600_000 }, (err, stdout) => {
      if (err && !stdout) return reject(err);
      try {
        const d = JSON.parse(stdout) as { result?: string; is_error?: boolean; subtype?: string };
        if (d.is_error) return reject(new Error(d.subtype ?? "error"));
        resolve(d.result ?? "");
      } catch (e) {
        reject(e);
      }
    });
    child.stdin?.end();
  });
}

async function main() {
  const o = args();
  if (o.cmd === "build") {
    const items = buildItems(dataset(), { perClass: 8, seed: 1969 });
    writeFileSync(SET, items.map((i) => JSON.stringify(i)).join("\n") + "\n");
    const counts = items.reduce<Record<string, number>>((m, i) => ({ ...m, [i.truth]: (m[i.truth] ?? 0) + 1 }), {});
    console.log(`${items.length} items → ${path.relative(REPO, SET)}`, counts);
    return;
  }
  if (o.cmd === "run") {
    const items = readFileSync(SET, "utf8").trim().split("\n").map((l) => JSON.parse(l) as BenchItem);
    const ds = dataset();
    const client = o.via === "api" ? new Anthropic() : (null as unknown as Anthropic);
    mkdirSync(RESULTS, { recursive: true });
    const out = path.join(RESULTS, `${o.model}.jsonl`);
    const done = new Set(existsSync(out) ? readFileSync(out, "utf8").trim().split("\n").filter(Boolean).map((l) => { const a = JSON.parse(l) as Answer; return `${a.id}|${a.condition}`; }) : []);
    const todo = (o.limit ? items.slice(0, o.limit) : items).flatMap((i) => o.conditions.map((c) => ({ i, c }))).filter(({ i, c }) => !done.has(`${i.id}|${c}`));
    console.log(`${todo.length} requests to ${o.model}`);
    const one = async ({ i, c }: { i: BenchItem; c: string }) => {
      let a: Answer;
      try {
        const text = o.via === "cli" ? await askCli(o.model, o.effort, i, c) : await ask(client, o.model, o.effort, i, c, ds);
        a = { id: i.id, condition: c, model: o.model, status: parseStatus(text) };
      } catch (e) {
        if (e instanceof Anthropic.AuthenticationError) throw e;
        a = { id: i.id, condition: c, model: o.model, status: null, error: e instanceof Error ? e.message : String(e) };
      }
      appendFileSync(out, JSON.stringify(a) + "\n");
      process.stdout.write(a.status === i.truth ? "." : "x");
    };
    const queue = [...todo];
    await Promise.all(Array.from({ length: Math.max(1, o.jobs) }, async () => {
      for (let job = queue.shift(); job; job = queue.shift()) await one(job);
    }));
    console.log();
    return;
  }
  if (o.cmd === "score") {
    const items = readFileSync(SET, "utf8").trim().split("\n").map((l) => JSON.parse(l) as BenchItem);
    const answers = existsSync(RESULTS) ? readdirSync(RESULTS).filter((f) => f.endsWith(".jsonl")).flatMap((f) => readFileSync(path.join(RESULTS, f), "utf8").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l) as Answer)) : [];
    const md = scoreMarkdown(score(items, answers));
    writeFileSync(path.join(here, "results.md"), `# Bulgarian citation hallucination benchmark\n\nEval set: citations-v1.jsonl (${items.length} items).\n\n${md}\n`);
    console.log(md);
    return;
  }
  console.log("usage: jiti bench/run.ts build | run [--model M] [--limit N] [--conditions bare,tool] [--effort medium] | score");
}

await main();
