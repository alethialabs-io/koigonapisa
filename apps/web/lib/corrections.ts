// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import raw from "../../../data/registry/corrections.json";

/** Where a reading error was: a finding, the rebuilt text, or the decree reader. */
export type CorrectionArea = "findings" | "consolidation" | "decree-reader";

/** A confirmed reading error, fixed, with the regression test that keeps it fixed (#63). */
export interface Correction {
  id: string;
  date: string;
  area: CorrectionArea;
  /** The act whose finding or text was wrong; null for a reading fixed across acts. */
  act: string | null;
  wrong: string;
  /** Commit(s) with the fix. */
  fix: string;
  /** `path :: test name`. */
  test: string;
}

export const CORRECTIONS: Correction[] = (raw as { corrections: Correction[] }).corrections;

export const commitUrl = (sha: string) => `https://github.com/alethialabs-io/koigonapisa/commit/${sha}`;
export const testUrl = (test: string) => `https://github.com/alethialabs-io/koigonapisa/blob/main/${test.split(" :: ")[0]}`;
