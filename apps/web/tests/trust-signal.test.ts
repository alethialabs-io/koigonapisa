// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";
import { trustBoundary } from "@/lib/trust";

describe("trust boundary of a signal", () => {
  it("without a proof says Lean proves nothing", () => {
    expect(trustBoundary("repealed", "signal", "bg").proves).toContain("нищо");
  });
  it("with a proof says what the kernel checked, and why it is still a signal", () => {
    const tb = trustBoundary("repealed", "signal", "bg", true);
    expect(tb.proves).toContain("за тази разпоредба от диапазона");
    expect(tb.doesNotProve).toContain("диапазонът още води до действащи разпоредби");
    expect(trustBoundary("repealed", "signal", "en", true).proves).toContain("member of the range");
  });
  it("a proved finding of another tier is unchanged", () => {
    expect(trustBoundary("repealed", "probable", "bg", true)).toEqual(trustBoundary("repealed", "probable", "bg"));
  });
});
