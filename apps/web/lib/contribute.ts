// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Open work and who did what (#98), read from GitHub. The pure part (classification, claims,
 * linked pull requests) is tested; `loadContribute` only fetches. No database.
 */

export type WorkKind = "act" | "review" | "pipeline" | "first";

export interface GhIssue {
  number: number;
  title: string;
  html_url: string;
  labels: { name: string }[];
  assignees?: { login: string }[];
  comments: number;
  pull_request?: unknown;
  state?: string;
  state_reason?: string | null;
  body?: string | null;
}
export interface GhPull {
  number: number;
  html_url: string;
  body: string | null;
  user: { login: string } | null;
  merged_at?: string | null;
}
export interface GhComment {
  body: string;
  created_at: string;
  user: { login: string } | null;
}
export interface GhContributor {
  login: string;
  contributions: number;
  html_url: string;
  type: string;
}

export type Status = { kind: "free" } | { kind: "claimed"; by: string } | { kind: "review"; pr: number; url: string };

export interface WorkItem {
  number: number;
  title: string;
  url: string;
  kind: WorkKind;
  status: Status;
}

export const CLAIM_DAYS = 7;

export function kindOf(issue: GhIssue): WorkKind | null {
  const labels = new Set(issue.labels.map((l) => l.name));
  if (issue.pull_request || labels.has("epic")) return null;
  if (/^Ingest & certify/i.test(issue.title)) return "act";
  if (labels.has("needs-lawyer")) return "review";
  if (labels.has("good first issue")) return "first";
  if (labels.has("area:pipeline")) return "pipeline";
  return null;
}

/** Issue numbers an open pull request says it closes. */
export function closesIssues(body: string | null): number[] {
  const out = new Set<number>();
  for (const m of (body ?? "").matchAll(/\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)/gi)) out.add(Number(m[1]));
  return [...out];
}

/** Who holds the latest "/claim" comment that is still fresh, if anyone. */
export function claimant(comments: GhComment[], now: Date, days = CLAIM_DAYS): string | null {
  const cutoff = now.getTime() - days * 86_400_000;
  for (let i = comments.length - 1; i >= 0; i--) {
    const c = comments[i]!;
    if (/^\s*\/claim\b/i.test(c.body) && Date.parse(c.created_at) >= cutoff) return c.user?.login ?? null;
  }
  return null;
}

export function workItems(issues: GhIssue[], pulls: GhPull[], claims: Map<number, string>): WorkItem[] {
  const inReview = new Map<number, GhPull>();
  for (const p of pulls) for (const n of closesIssues(p.body)) if (!inReview.has(n)) inReview.set(n, p);
  const out: WorkItem[] = [];
  for (const i of issues) {
    const kind = kindOf(i);
    if (!kind) continue;
    const pr = inReview.get(i.number);
    const by = i.assignees?.[0]?.login ?? claims.get(i.number);
    const status: Status = pr ? { kind: "review", pr: pr.number, url: pr.html_url } : by ? { kind: "claimed", by } : { kind: "free" };
    out.push({ number: i.number, title: i.title, url: i.html_url, kind, status });
  }
  return out.sort((a, b) => a.number - b.number);
}

export interface Reviewer {
  name: string;
  reviews: number;
}

/**
 * Lawyers credited by the name they typed into the review form (the form says the name is
 * published); anonymous reviews are counted but not named. A review closed as not planned
 * (a test, spam or a withdrawn submission) is neither.
 */
export function reviewers(reviewIssues: GhIssue[]): { named: Reviewer[]; anonymous: number } {
  const counts = new Map<string, number>();
  let anonymous = 0;
  for (const i of reviewIssues) {
    if (i.state_reason === "not_planned") continue;
    const m = /\*\*Рецензент \/ Reviewer:\*\*\s*(.+)/.exec(i.body ?? "");
    const who = m?.[1]?.trim() ?? "";
    if (!who || /^анонимен/.test(who)) anonymous++;
    else {
      const name = who.replace(/`/g, "").split(",")[0]!.trim();
      counts.set(name, (counts.get(name) ?? 0) + 1);
    }
  }
  const named = [...counts].map(([name, reviews]) => ({ name, reviews })).sort((a, b) => b.reviews - a.reviews || a.name.localeCompare(b.name, "bg"));
  return { named, anonymous };
}

export interface Contribute {
  items: WorkItem[];
  people: { login: string; url: string; commits: number; bot: boolean }[];
  reviewers: { named: Reviewer[]; anonymous: number };
  ok: boolean;
}

export async function loadContribute(repo: string, now = new Date()): Promise<Contribute> {
  const token = process.env.GITHUB_REVIEW_TOKEN;
  const headers: Record<string, string> = { Accept: "application/vnd.github+json", "User-Agent": "koigonapisa-site" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const get = async <T,>(path: string): Promise<T> => {
    const r = await fetch(`https://api.github.com/repos/${repo}${path}`, { headers, next: { revalidate: 3600 } });
    if (!r.ok) throw new Error(`${path}: ${r.status}`);
    return (await r.json()) as T;
  };
  try {
    const [issues, pulls, people, reviewIssues] = await Promise.all([
      get<GhIssue[]>("/issues?state=open&per_page=100"),
      get<GhPull[]>("/pulls?state=open&per_page=100"),
      get<GhContributor[]>("/contributors?per_page=100"),
      get<GhIssue[]>("/issues?state=all&labels=legal-review&per_page=100"),
    ]);
    const claims = new Map<number, string>();
    // Claims need each issue's comments; only with a token, to stay inside the rate limit.
    if (token) {
      const asked = issues.filter((i) => kindOf(i) && i.comments > 0 && !i.assignees?.length);
      await Promise.all(
        asked.map(async (i) => {
          const by = claimant(await get<GhComment[]>(`/issues/${i.number}/comments?per_page=100`), now);
          if (by) claims.set(i.number, by);
        }),
      );
    }
    return {
      items: workItems(issues, pulls, claims),
      people: people.map((p) => ({ login: p.login, url: p.html_url, commits: p.contributions, bot: p.type === "Bot" || p.login.endsWith("[bot]") })),
      reviewers: reviewers(reviewIssues.filter((i) => !i.pull_request)),
      ok: true,
    };
  } catch {
    return { items: [], people: [], reviewers: { named: [], anonymous: 0 }, ok: false };
  }
}
