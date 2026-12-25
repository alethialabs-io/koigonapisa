// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Word-level diff of two provision texts: the longest common subsequence of word tokens
 * (whitespace kept attached), merged into runs. Provision texts are short; above `MAX_CELLS`
 * the diff degrades to "all removed, all added" rather than spend unbounded time.
 */

export type DiffOp = "same" | "del" | "ins";
export interface DiffRun {
  op: DiffOp;
  text: string;
}

const MAX_CELLS = 4_000_000;

/** Words with their trailing whitespace, so joining tokens restores the text exactly. */
export function tokens(s: string): string[] {
  return s.match(/\S+\s*|\s+/gu) ?? [];
}

function push(out: DiffRun[], op: DiffOp, text: string) {
  const last = out[out.length - 1];
  if (last && last.op === op) last.text += text;
  else out.push({ op, text });
}

export function wordDiff(before: string, after: string): DiffRun[] {
  const a = tokens(before);
  const b = tokens(after);
  // Trim the common prefix and suffix: most amendments touch a few words.
  let pre = 0;
  while (pre < a.length && pre < b.length && a[pre] === b[pre]) pre++;
  let suf = 0;
  while (suf < a.length - pre && suf < b.length - pre && a[a.length - 1 - suf] === b[b.length - 1 - suf]) suf++;
  const out: DiffRun[] = [];
  if (pre) push(out, "same", a.slice(0, pre).join(""));
  const x = a.slice(pre, a.length - suf);
  const y = b.slice(pre, b.length - suf);
  const n = x.length;
  const m = y.length;
  if (n * m > MAX_CELLS) {
    if (n) push(out, "del", x.join(""));
    if (m) push(out, "ins", y.join(""));
  } else if (n || m) {
    // LCS lengths from the end: L[i][j] = LCS of x[i..], y[j..].
    const w = m + 1;
    const L = new Uint32Array((n + 1) * w);
    for (let i = n - 1; i >= 0; i--) {
      for (let j = m - 1; j >= 0; j--) {
        L[i * w + j] = x[i] === y[j] ? L[(i + 1) * w + j + 1]! + 1 : Math.max(L[(i + 1) * w + j]!, L[i * w + j + 1]!);
      }
    }
    let i = 0;
    let j = 0;
    while (i < n || j < m) {
      if (i < n && j < m && x[i] === y[j]) {
        push(out, "same", x[i]!);
        i++;
        j++;
      } else if (i < n && (j === m || L[(i + 1) * w + j]! >= L[i * w + j + 1]!)) {
        // Deletions first on a tie, so a replacement reads "old → new".
        push(out, "del", x[i]!);
        i++;
      } else {
        push(out, "ins", y[j]!);
        j++;
      }
    }
  }
  if (suf) push(out, "same", a.slice(a.length - suf).join(""));
  return out;
}
