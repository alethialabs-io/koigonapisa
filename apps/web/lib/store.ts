// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import "server-only";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";

/**
 * A small key–value store with no database (docs/ACCOUNTS.md): JSON files in a **private**
 * GitHub repository (ACCOUNTS_REPO, e.g. alethialabs-io/koigonapisa-accounts), read and written
 * through the contents API with a token limited to that repository (ACCOUNTS_TOKEN, Contents:
 * read and write). A write names the version it replaces (the file's sha), so two instances
 * can't overwrite each other: the loser gets `conflict` and retries. Reads by path are direct
 * lookups (no search index, no lag).
 *
 * ACCOUNTS_DIR=<dir> (tests, previews, local runs; never production) keeps the files in a folder.
 *
 * What is kept is not secret (passkeys' public keys, pseudonyms, keyed hashes) but it is personal
 * data, so it never goes to the public repository.
 */

export interface Stored<T> {
  data: T;
  /** The version a write must name to replace it. */
  sha: string;
}

export class StoreConflict extends Error {
  constructor() {
    super("store: conflict");
  }
}

export interface Store {
  get<T>(key: string): Promise<Stored<T> | undefined>;
  /** Writes `data`; `sha` is the version read (absent: the key must not exist yet). */
  put<T>(key: string, data: T, sha: string | undefined, message: string): Promise<string>;
  /** Removes the key (the version read must be named). */
  del(key: string, sha: string, message: string): Promise<void>;
}

/** Keys are a few fixed folders and safe ids: nothing a client can steer outside them. */
export function safeKey(key: string): boolean {
  return /^(accounts|holders|forum)\/[A-Za-z0-9_-]{1,80}\.json$/.test(key);
}

function dirStore(dir: string): Store {
  return {
    async get<T>(key: string) {
      if (!safeKey(key)) throw new Error("store: key");
      const file = path.join(dir, key);
      if (!existsSync(file)) return undefined;
      const raw = readFileSync(file, "utf8");
      return { data: JSON.parse(raw) as T, sha: createHash("sha1").update(raw).digest("hex") };
    },
    async put<T>(key: string, data: T, sha: string | undefined) {
      if (!safeKey(key)) throw new Error("store: key");
      const cur = await this.get(key);
      if (cur?.sha !== sha) throw new StoreConflict();
      const file = path.join(dir, key);
      mkdirSync(path.dirname(file), { recursive: true });
      writeFileSync(file, JSON.stringify(data, null, 2));
      return (await this.get(key))!.sha;
    },
    async del(key: string, sha: string) {
      if (!safeKey(key)) throw new Error("store: key");
      if ((await this.get(key))?.sha !== sha) throw new StoreConflict();
      rmSync(path.join(dir, key));
    },
  };
}

function githubStore(repo: string, token: string, fetcher: typeof fetch = fetch): Store {
  const url = (key: string) => `https://api.github.com/repos/${repo}/contents/${key}`;
  const headers = {
    Accept: "application/vnd.github+json",
    Authorization: `Bearer ${token}`,
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "koigonapisa-accounts",
  };
  return {
    async get<T>(key: string) {
      if (!safeKey(key)) throw new Error("store: key");
      const res = await fetcher(url(key), { headers, cache: "no-store", signal: AbortSignal.timeout(10_000) });
      if (res.status === 404) return undefined;
      if (!res.ok) throw new Error(`store: GitHub ${res.status}`);
      const j = (await res.json()) as { content?: string; sha: string; encoding?: string };
      if (j.encoding !== "base64" || typeof j.content !== "string") throw new Error("store: encoding");
      return { data: JSON.parse(Buffer.from(j.content, "base64").toString("utf8")) as T, sha: j.sha };
    },
    async put<T>(key: string, data: T, sha: string | undefined, message: string) {
      if (!safeKey(key)) throw new Error("store: key");
      const res = await fetcher(url(key), {
        method: "PUT",
        headers: { ...headers, "Content-Type": "application/json" },
        body: JSON.stringify({ message, content: Buffer.from(JSON.stringify(data, null, 2)).toString("base64"), ...(sha ? { sha } : {}) }),
        cache: "no-store",
        signal: AbortSignal.timeout(15_000),
      });
      // a stale sha, or a file created meanwhile when none was named
      if (res.status === 409 || res.status === 422) throw new StoreConflict();
      if (!res.ok) throw new Error(`store: GitHub ${res.status}`);
      return ((await res.json()) as { content: { sha: string } }).content.sha;
    },
    async del(key: string, sha: string, message: string) {
      if (!safeKey(key)) throw new Error("store: key");
      const res = await fetcher(url(key), {
        method: "DELETE",
        headers: { ...headers, "Content-Type": "application/json" },
        body: JSON.stringify({ message, sha }),
        cache: "no-store",
        signal: AbortSignal.timeout(15_000),
      });
      if (res.status === 409 || res.status === 422) throw new StoreConflict();
      if (!res.ok && res.status !== 404) throw new Error(`store: GitHub ${res.status}`);
    },
  };
}

let cached: Store | undefined | null = null;

/** The configured store, or undefined when accounts are not set up on this server. */
export function store(env: NodeJS.ProcessEnv = process.env): Store | undefined {
  if (env !== process.env) return makeStore(env);
  if (cached === null) cached = makeStore(env);
  return cached;
}

function makeStore(env: NodeJS.ProcessEnv): Store | undefined {
  if (env.ACCOUNTS_DIR) return dirStore(env.ACCOUNTS_DIR);
  const repo = env.ACCOUNTS_REPO;
  const token = env.ACCOUNTS_TOKEN;
  if (repo && token && /^[\w.-]+\/[\w.-]+$/.test(repo)) return githubStore(repo, token);
  return undefined;
}

/** For the tests: forget the configured store (env changed). */
export function resetStore(): void {
  cached = null;
}

/**
 * Read, change, write; on a conflict read again and retry (a few times). `change` returns the new
 * value, or undefined to leave the key as it is.
 */
export async function update<T>(s: Store, key: string, change: (cur: T | undefined) => T | undefined, message: string): Promise<T | undefined> {
  for (let i = 0; i < 4; i++) {
    const cur = await s.get<T>(key);
    const next = change(cur?.data);
    if (next === undefined) return cur?.data;
    try {
      await s.put(key, next, cur?.sha, message);
      return next;
    } catch (e) {
      if (!(e instanceof StoreConflict)) throw e;
    }
  }
  throw new StoreConflict();
}

export { githubStore as _githubStore, dirStore as _dirStore };
