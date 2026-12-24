// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { CORRECTIONS } from "@/lib/corrections";
import { REPO } from "./helpers";

/** Every confirmed reading error names a regression test; the test must still exist (#63). */
describe("corrections log", () => {
  it("has unique ids, newest first", () => {
    const ids = CORRECTIONS.map((c) => c.id);
    expect(new Set(ids).size).toBe(ids.length);
    const dates = CORRECTIONS.map((c) => c.date);
    expect([...dates].sort().reverse()).toEqual(dates);
  });

  for (const c of CORRECTIONS) {
    it(`${c.id}: its regression test exists`, () => {
      const [file, name] = c.test.split(" :: ") as [string, string];
      const full = path.join(REPO, file);
      expect(existsSync(full), file).toBe(true);
      const src = readFileSync(full, "utf8");
      // pytest: `def name(`; vitest: the name inside a test title.
      expect(file.endsWith(".py") ? src.includes(`def ${name}(`) : src.includes(name), `${name} in ${file}`).toBe(true);
      for (const sha of c.fix.split(/,\s*/)) expect(sha).toMatch(/^[0-9a-f]{7,40}$/);
    });
  }
});
