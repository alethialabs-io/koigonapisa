// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: Apache-2.0
// Refuse to start a heavy step when the disk is nearly full. Shared machines run several
// sessions at once; a build that fills the disk breaks all of them.
// Usage: node scripts/disk-guard.mjs [minGiB]   (default MURTVI_MIN_FREE_GB or 5)
import { statfsSync } from "node:fs";

// Build machines (Vercel, GitHub Actions) are throwaway: the guard protects shared laptops.
if (process.env.VERCEL || process.env.CI) process.exit(0);

const min = Number(process.argv[2] ?? process.env.MURTVI_MIN_FREE_GB ?? 5);
const s = statfsSync(process.cwd());
const free = (s.bavail * s.bsize) / 2 ** 30;
if (free < min) {
  console.error(`disk-guard: only ${free.toFixed(1)} GiB free (< ${min} GiB). Free space before building.`);
  process.exit(1);
}
console.error(`disk-guard: ${free.toFixed(1)} GiB free`);
