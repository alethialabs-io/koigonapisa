// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Legal Bug Cards: the share image of a finding (opengraph-image / twitter-image and the
 * „Свали карта“ download). Grayscale Alethia brand, Bulgarian claim, tier mark, ДВ blame,
 * permalink, credit. Demo findings always carry the demo label.
 *
 * Satori needs TTF/OTF and the brand package ships only Latin woff2, so Geist and Geist Mono
 * with Cyrillic are committed under assets/og (SIL OFL 1.1, see assets/og/OFL.txt).
 */

import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { RAMP_THEME } from "@alethialabs/brand/ramp-srgb";
import type { Finding, Tier } from "@murtvi/schema";
import { ImageResponse } from "next/og";
import bg from "../messages/bg.json";
import { findRepoRoot, getFinding, getIndex } from "./data";
import { SITE_URL, formatDate, formatDv } from "./format";
import { plainFinding } from "./plain";
import { TIER_LABEL } from "./trust";

export const CARD_SIZE = { width: 1200, height: 630 };

const C = RAMP_THEME.dark;

function fontDir(): string {
  const local = path.join(/* turbopackIgnore: true */ process.cwd(), "assets", "og");
  if (existsSync(path.join(local, "Geist-Regular.ttf"))) return local;
  return path.join(/* turbopackIgnore: true */ findRepoRoot(), "apps", "web", "assets", "og");
}

let fonts: Promise<{ name: string; data: Buffer; weight: 400 | 600; style: "normal" }[]> | undefined;

function loadFonts() {
  fonts ??= (async () => {
    const dir = fontDir();
    const [regular, semibold, mono] = await Promise.all(
      ["Geist-Regular.ttf", "Geist-SemiBold.ttf", "GeistMono-Regular.ttf"].map((f) => readFile(path.join(/* turbopackIgnore: true */ dir, f))),
    );
    return [
      { name: "Geist", data: regular!, weight: 400 as const, style: "normal" as const },
      { name: "Geist", data: semibold!, weight: 600 as const, style: "normal" as const },
      { name: "Geist Mono", data: mono!, weight: 400 as const, style: "normal" as const },
    ];
  })();
  return fonts;
}

const MARK = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" fill="none"><path d="M11 6 H6.5 V26 H11" stroke="${C.textPrimary}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><path d="M21 6 H25.5 V26 H21" stroke="${C.textPrimary}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="16" cy="16" r="2.9" fill="${C.textPrimary}"/></svg>`;

/** The tier dot, drawn as on the site: proven solid, probable haloed, signal a ring. */
function TierDot({ tier }: { tier: Tier }) {
  const base = { width: 16, height: 16, borderRadius: 9999, display: "flex" } as const;
  if (tier === "proven") return <div style={{ ...base, background: C.textPrimary }} />;
  if (tier === "probable") return <div style={{ ...base, background: C.textSecondary, boxShadow: `0 0 0 6px ${C.borderStrong}` }} />;
  return <div style={{ ...base, border: `3px solid ${C.textTertiary}` }} />;
}

/** Everything the card says, computed apart from the drawing so it can be tested. */
export function cardContent(f: Finding, demo: boolean) {
  // Keep „чл. 19“, „ал. 1“, „§ 9“ on one line.
  const claim = plainFinding(f, "bg").what.replace(/(^|\s)(чл\.|ал\.|т\.|б\.|§) /g, "$1$2\u00a0");
  const dv = f.brokenSince?.cause?.dv;
  const blame = dv ? `Счупено от ${formatDv(dv, "bg")}` : f.brokenSince ? `Счупено от ${formatDate(f.brokenSince.date, "bg")}` : undefined;
  const kind = bg.kind[f.kind];
  const permalink = `${SITE_URL.replace(/^https?:\/\//, "")}/nahodka/${f.id}`;
  return { claim, blame, kind, tier: f.tier, tierLabel: TIER_LABEL[f.tier].bg, permalink, demo };
}


function claimSize(text: string): number {
  if (text.length <= 70) return 60;
  if (text.length <= 110) return 52;
  if (text.length <= 160) return 44;
  return 38;
}

export async function findingCard(id: string): Promise<Response> {
  const f = getFinding(id);
  if (!f) return new Response("Not found", { status: 404 });
  const c = cardContent(f, getIndex().demo);
  const mono = { fontFamily: "Geist Mono", fontSize: 22, letterSpacing: "0.06em", textTransform: "uppercase" as const, color: C.textSecondary };
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", background: C.background, color: C.textPrimary, fontFamily: "Geist", padding: "56px 64px" }}>
        <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between" }}>
          <div style={{ display: "flex", flexDirection: "column" }}>
            <div style={{ ...mono, fontSize: 18, color: C.textTertiary }}>Къде води законът?</div>
            <div style={{ fontSize: 40, fontWeight: 600, letterSpacing: "-0.03em", marginTop: 6 }}>Мъртви членове</div>
          </div>
          {c.demo ? (
            <div style={{ ...mono, fontSize: 20, color: C.textPrimary, border: `2px solid ${C.textPrimary}`, padding: "10px 16px", display: "flex" }}>
              Демо · измислени данни
            </div>
          ) : null}
        </div>

        <div style={{ display: "flex", flexDirection: "column", flexGrow: 1, justifyContent: "center" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
            <TierDot tier={c.tier} />
            <div style={{ ...mono, color: C.textPrimary }}>{c.tierLabel}</div>
            <div style={{ ...mono, color: C.textTertiary }}>·</div>
            <div style={mono}>{c.kind}</div>
          </div>
          <div style={{ display: "flex", fontSize: claimSize(c.claim), fontWeight: 600, lineHeight: 1.12, letterSpacing: "-0.025em", marginTop: 26, maxWidth: 1072 }}>
            {c.claim}
          </div>
          {c.blame ? <div style={{ display: "flex", fontSize: 28, color: C.textSecondary, marginTop: 26 }}>{c.blame}</div> : null}
        </div>

        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", borderTop: `1px solid ${C.borderStrong}`, paddingTop: 24 }}>
          <div style={{ fontFamily: "Geist Mono", fontSize: 22, color: C.textSecondary }}>{c.permalink}</div>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            {/* eslint-disable-next-line @next/next/no-img-element, jsx-a11y/alt-text */}
            <img width={34} height={34} src={`data:image/svg+xml;utf8,${encodeURIComponent(MARK)}`} />
            <div style={{ fontSize: 24, fontWeight: 600, letterSpacing: "-0.02em" }}>Alethia Labs</div>
          </div>
        </div>
      </div>
    ),
    { ...CARD_SIZE, fonts: await loadFonts(), headers: { "Cache-Control": "public, max-age=3600" } },
  );
}
