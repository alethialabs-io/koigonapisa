// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import raw from "../../../data/registry/committees.json";

/** The committee of the National Assembly that leads the bills amending each act (#70). */
export interface Committees {
  assembly: string;
  committees: Record<string, { name: string; url: string }>;
  acts: Record<string, { committee: string; evidence: string[] }>;
}

export const COMMITTEES = raw as unknown as Committees;

/** Acts a committee is responsible for, by slug. */
export function actsOfCommittee(id: string): Set<string> {
  return new Set(Object.entries(COMMITTEES.acts).filter(([, a]) => a.committee === id).map(([slug]) => slug));
}
