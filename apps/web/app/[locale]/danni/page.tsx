// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container, JsonLd } from "@/components/marks";
import { getIndex } from "@/lib/data";
import { REPO_URL, SITE_URL, localePath } from "@/lib/format";
import type { Lang } from "@/lib/trust";
import { withSocial } from "@/lib/meta";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "pages.data" });
  return withSocial({ title: t("title"), description: t("lede") }, "/danni");
}

export default async function DataPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const t = await getTranslations("pages.data");
  const m = await getTranslations("meta");
  const index = getIndex();
  const files: { href: string; label: string; pattern?: string }[] = [
    { href: "/api/v1/index.json", label: t("index") },
    { href: `/api/v1/acts/${index.acts[0]?.slug ?? "zzd"}.json`, label: t("act"), pattern: "/api/v1/acts/{slug}.json" },
    { href: "/api/v1/graph.json", label: t("graph") },
    { href: "/api/v1/schema.json", label: t("schema") },
    { href: "/api/openapi.json", label: t("openapi") },
  ];
  const ta = await getTranslations("pages.ai");
  const blocks = [
    { title: ta("mcp"), text: ta("mcpText"), code: JSON.stringify({ mcpServers: { koigonapisa: { url: `${SITE_URL}/mcp` } } }, null, 2) },
    {
      title: ta("validate"),
      text: ta("validateText"),
      code: JSON.stringify({ method: "tools/call", params: { name: "validate_citations", arguments: { text: "… съгласно чл. 78а от ГПК …", date: "2025-01-15" } } }, null, 2),
    },
    { title: ta("llms"), text: ta("llmsText"), code: `${SITE_URL}/llms.txt\n${SITE_URL}/llms-full.txt` },
    { title: ta("md"), text: ta("mdText"), code: `${SITE_URL}/akt/zpp.md\n${SITE_URL}/akt/zpp/chl-9.md` },
    { title: ta("limits"), text: ta("limitsText"), code: "check         60 / min\ncheck-decree  20 / min\nsearch       120 / min\n/mcp          60 / min\n\nHTTP 429 + Retry-After" },
  ];
  const dataset = {
    "@context": "https://schema.org",
    "@type": "Dataset",
    name: `${m("title")} — ${lang === "bg" ? "препратки и проблеми" : "references and findings"}`,
    description: index.demo ? `${m("description")} DEMO: synthetic data about fictional acts.` : m("description"),
    url: `${SITE_URL}${localePath(lang, "/danni")}`,
    license: "https://creativecommons.org/publicdomain/zero/1.0/",
    isAccessibleForFree: true,
    creator: { "@type": "Organization", name: "Alethia Labs", url: "https://alethialabs.io" },
    dateModified: index.generatedAt,
    temporalCoverage: `../${index.asOf}`,
    spatialCoverage: { "@type": "Country", name: "Bulgaria" },
    inLanguage: ["bg", "en"],
    distribution: files.map((f) => ({ "@type": "DataDownload", encodingFormat: "application/json", contentUrl: `${SITE_URL}${f.href}`, name: f.label })),
  };
  return (
    <Container className="py-14">
      <JsonLd data={dataset} />
      <h1 className="text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-text-secondary">{t("lede")}</p>

      <h2 className="mt-12 text-xl tracking-tight">{t("releases")}</h2>
      <p className="mt-2 max-w-2xl text-text-secondary">
        {t("releasesNote")}{" "}
        <a href={`${REPO_URL}/releases`} className="mc-link">GitHub Releases</a>
      </p>

      <h2 className="mt-12 text-xl tracking-tight">{t("files")}</h2>
      <ul className="mt-4 max-w-3xl divide-y divide-border border-y border-border">
        {files.map((f) => (
          <li key={f.href} className="flex flex-wrap items-center justify-between gap-2 py-3 text-[14px]">
            <span>{f.label}</span>
            <a href={f.href} className="mc-link font-mono text-[12.5px]">{f.pattern ?? f.href}</a>
          </li>
        ))}
      </ul>

      <h2 id="ai" className="mt-14 scroll-mt-20 text-xl tracking-tight">{ta("title")}</h2>
      <p className="mt-2 max-w-2xl text-text-secondary">{ta("lede")}</p>
      <div className="mt-6 grid max-w-5xl gap-6 md:grid-cols-2">
        {blocks.map((b) => (
          <section key={b.title} className="mc-panel p-6">
            <h3 className="text-[16px] tracking-tight">{b.title}</h3>
            <p className="mt-2 text-[14px] text-text-secondary">{b.text}</p>
            <pre className="mc-code mt-4"><code>{b.code}</code></pre>
          </section>
        ))}
      </div>
      <p className="mt-8 max-w-3xl text-[14px] text-text-secondary">{ta("ruleText")}</p>
    </Container>
  );
}
