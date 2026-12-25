// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { securityTxt } from "@/lib/security-txt";

describe("security.txt", () => {
  it("names the security address, expires a year out and is canonical on koigonapisa.bg", () => {
    const txt = securityTxt(new Date("2026-12-25T15:30:00Z"));
    expect(txt).toContain("Contact: mailto:security@koigonapisa.bg\n");
    expect(txt).toContain("Expires: 2027-12-25T00:00:00Z\n");
    expect(txt).toContain("Preferred-Languages: bg, en\n");
    expect(txt).toContain("Canonical: https://koigonapisa.bg/.well-known/security.txt\n");
  });
});
