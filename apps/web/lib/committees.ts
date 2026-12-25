// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import raw from "../../../data/registry/committees.json";

/** The committee of the National Assembly that leads the bills amending each act (#70). */
export interface Committees {
  assembly: string;
  committees: Record<string, Committee>;
  acts: Record<string, { committee: string; evidence: string[] }>;
}

export interface Committee {
  name: string;
  url: string;
  /** The National Assembly the committee belongs to. */
  assembly: string;
  /** Whether it is a committee of the current assembly (`Committees.assembly`). */
  current: boolean;
}

interface RawCommittees {
  assembly: string;
  committees: Record<string, { name: string; url: string; assembly?: string }>;
  acts: Committees["acts"];
}

/**
 * Committees of an earlier assembly that the registry still names as an act's lead (#192). The
 * registry records one assembly for all its committees, but its evidence is the bill records of the
 * latest amending laws, and some of those passed before the current assembly was elected: 3621
 * („Комисия по демографската политика, децата и семейството“) is the 51st's; parliament.bg's list
 * of the 52nd's standing committees (GET /api/v1/coll-list/bg/3, 22.12.2026: ids 3793–3816) does
 * not have it. A committee's own `assembly` in the registry, once the pipeline writes one, wins.
 */
export const PAST_COMMITTEES: Record<string, string> = {
  "3621": "51-во Народно събрание",
};

/** The registry as the site reads it: each committee with its assembly and whether it is current. */
export function loadCommittees(r: RawCommittees): Committees {
  const committees = Object.fromEntries(
    Object.entries(r.committees).map(([id, c]) => {
      const assembly = c.assembly ?? PAST_COMMITTEES[id] ?? r.assembly;
      return [id, { name: c.name, url: c.url, assembly, current: assembly === r.assembly }];
    }),
  );
  return { assembly: r.assembly, committees, acts: r.acts };
}

export const COMMITTEES = loadCommittees(raw as unknown as RawCommittees);

/** „51-во Народно събрание“ → „51-во НС“: the mark beside a past committee's name. */
export function assemblyShort(assembly: string): string {
  return assembly.replace("Народно събрание", "НС");
}

/** A committee's name for lists and filters; a past assembly's committee says which. */
export function committeeLabel(c: Pick<Committee, "name" | "assembly" | "current">): string {
  return c.current ? c.name : `${c.name} (${assemblyShort(c.assembly)})`;
}

/** Acts a committee is responsible for, by slug. */
export function actsOfCommittee(id: string): Set<string> {
  return new Set(Object.entries(COMMITTEES.acts).filter(([, a]) => a.committee === id).map(([slug]) => slug));
}
