// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { SITE_URL } from "@/lib/format";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "pages.ai" });
  return { title: t("title"), description: t("lede") };
}

const MCP_CONFIG = (url: string) => JSON.stringify({ mcpServers: { murtvichlenove: { url: `${url}/mcp` } } }, null, 2);

export default async function ForAI({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("pages.ai");
  const blocks = [
    { title: t("mcp"), text: t("mcpText"), code: MCP_CONFIG(SITE_URL) },
    {
      title: t("validate"),
      text: t("validateText"),
      code: JSON.stringify({ method: "tools/call", params: { name: "validate_citations", arguments: { text: "… съгласно чл. 78а от ГПК …", date: "2025-01-15" } } }, null, 2),
    },
    { title: t("llms"), text: t("llmsText"), code: `${SITE_URL}/llms.txt\n${SITE_URL}/llms-full.txt` },
    { title: t("md"), text: t("mdText"), code: `${SITE_URL}/akt/zpp.md\n${SITE_URL}/akt/zpp/chl-9.md\n${SITE_URL}/nahodka/kdp-chl-14--r1.md` },
    { title: t("limits"), text: t("limitsText"), code: "check         60 / min\ncheck-decree  20 / min\nsearch       120 / min\n/mcp          60 / min\n\nHTTP 429 + Retry-After\nRateLimit-Limit, RateLimit-Remaining, RateLimit-Reset" },
    { title: t("api"), text: t("apiText"), code: `${SITE_URL}/api/v1/index.json\n${SITE_URL}/api/v1/acts/{slug}.json\n${SITE_URL}/api/v1/findings/{id}.json\n${SITE_URL}/api/v1/graph.json\n${SITE_URL}/api/openapi.json` },
  ];
  return (
    <Container className="py-14">
      <p className="vx-eyebrow">{t("eyebrow")}</p>
      <h1 className="mt-2 text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-[17px] text-text-secondary">{t("lede")}</p>
      <div className="mt-12 grid max-w-5xl gap-6 md:grid-cols-2">
        {blocks.map((b) => (
          <section key={b.title} className="mc-panel p-6">
            <h2 className="text-[17px] tracking-tight">{b.title}</h2>
            <p className="mt-2 text-[14px] text-text-secondary">{b.text}</p>
            <pre className="mc-code mt-4">
              <code>{b.code}</code>
            </pre>
          </section>
        ))}
      </div>
      <section className="mt-12 max-w-3xl rounded-[var(--radius-md)] border border-border-strong bg-surface-sunken p-6">
        <h2 className="vx-eyebrow">{t("rule")}</h2>
        <p className="mt-2">{t("ruleText")}</p>
      </section>
    </Container>
  );
}
