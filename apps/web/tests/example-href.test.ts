import { describe, expect, it } from "vitest";
import { exampleHref } from "@/lib/format";

describe("exampleHref (the API examples on /danni)", () => {
  it("encodes spaces and Cyrillic, keeps the query separators", () => {
    const h = exampleHref("/api/v1/check?q=чл. 45 ЗЗД&den=2020-01-01");
    expect(h).not.toMatch(/\s/);
    expect(h).toBe("/api/v1/check?q=%D1%87%D0%BB.%2045%20%D0%97%D0%97%D0%94&den=2020-01-01");
    expect(decodeURI(h)).toBe("/api/v1/check?q=чл. 45 ЗЗД&den=2020-01-01");
    expect(exampleHref("/api/v1/acts?problemi=veroyatno&tip=kodeks,zakon")).toBe("/api/v1/acts?problemi=veroyatno&tip=kodeks,zakon");
  });
});
