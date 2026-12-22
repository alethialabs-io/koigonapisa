// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container, JsonLd } from "@/components/marks";
import { getIndex } from "@/lib/data";
import { REPO_URL, SITE_URL, localePath } from "@/lib/format";
import type { Lang } from "@/lib/trust";
import { pageMeta } from "@/lib/meta";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "pages.data" });
  return pageMeta({ title: t("title"), description: t("lede"), path: "/danni" });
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
  const example = index.acts[0]?.slug ?? "zzd";
  const endpoints: [string, string, string][] = [
    ["GET", "/api/v1/acts?problemi=veroyatno&tip=kodeks,zakon", t("ep.acts")],
    ["GET", `/api/v1/acts/${example}.json`, t("ep.act")],
    ["GET", "/api/v1/findings?problemi=veroyatno&defekt=repealed&ot=2015", t("ep.findings")],
    ["GET", "/api/v1/findings/{id}.json", t("ep.finding")],
    ["GET", "/api/v1/search?q=срок за обжалване", t("ep.search")],
    ["GET", "/api/v1/check?q=чл. 45 ЗЗД&den=2020-01-01", t("ep.check")],
    ["POST", "/api/v1/check-decree", t("ep.decree")],
    ["GET", "/api/v1/digest?committee={id}", t("ep.digest")],
    ["GET", "/api/v1/index.json", t("ep.index")],
    ["GET", "/api/v1/graph.json", t("ep.graph")],
  ];
  const blocks = {
    mcp: JSON.stringify({ mcpServers: { koigonapisa: { url: `${SITE_URL}/mcp` } } }, null, 2),
    validate: JSON.stringify({ method: "tools/call", params: { name: "validate_citations", arguments: { text: "… съгласно чл. 78а от ГПК …", date: "2025-01-15" } } }, null, 2),
    limits: "check         60 / min\ncheck-decree  20 / min\nsearch       120 / min\nacts, findings 120 / min\n/mcp          60 / min\n\nHTTP 429 + Retry-After",
  };
  const toc: [string, string][] = [
    ["izteglyane", t("toc.files")],
    ["api", "API"],
    ["mcp", "MCP"],
    ["ai", t("toc.ai")],
    ["tsitirane", t("toc.cite")],
    ["limiti", ta("limits")],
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
    <Container className="pt-4 pb-16 md:pt-6">
      <JsonLd data={dataset} />
      <h1 className="t-title">{t("title")}</h1>
      <div className="mt-4 grid gap-10 lg:grid-cols-[11rem_minmax(0,1fr)]">
        <nav aria-label={t("toc.label")} className="hidden lg:block">
          <ul className="sticky top-16 space-y-1 t-label">
            {toc.map(([id, label]) => (
              <li key={id}>
                <a href={`#${id}`} className="block rounded-[2px] px-2 py-1 text-text-secondary hover:bg-surface-muted hover:text-text-primary">{label}</a>
              </li>
            ))}
          </ul>
        </nav>
        <div className="min-w-0 max-w-4xl">
          <p className="t-label text-text-secondary">{t("lede")}</p>

          <section id="izteglyane" aria-labelledby="files-h" className="mt-8 scroll-mt-20">
            <h2 id="files-h" className="t-heading">{t("toc.files")}</h2>
            <table className="ui-table mt-2">
              <tbody>
                {files.map((f) => (
                  <tr key={f.href}>
                    <td>{f.label}</td>
                    <td className="text-right"><a href={f.href} className="mc-link font-mono text-[12.5px]">{f.pattern ?? f.href}</a></td>
                  </tr>
                ))}
                <tr>
                  <td>{t("releases")}</td>
                  <td className="text-right"><a href={`${REPO_URL}/releases`} className="mc-link font-mono text-[12.5px]">GitHub Releases</a></td>
                </tr>
              </tbody>
            </table>
          </section>

          <section id="api" aria-labelledby="api-h" className="mt-10 scroll-mt-20">
            <h2 id="api-h" className="t-heading">API</h2>
            <p className="mt-1 t-label text-text-secondary">
              {t("apiText")} <a href="/api/openapi.json" className="mc-link">OpenAPI 3.1</a>
            </p>
            <div className="mt-2 overflow-x-auto">
              <table className="ui-table min-w-[640px]">
                <tbody>
                  {endpoints.map(([method, path, what]) => (
                    <tr key={path}>
                      <td className="w-14 font-mono text-[11.5px] text-text-tertiary">{method}</td>
                      <td className="font-mono text-[12.5px]">
                        {method === "GET" && !path.includes("{") ? <a href={path} className="hover:underline">{path}</a> : path}
                      </td>
                      <td className="t-label text-text-secondary">{what}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-2 t-meta text-text-tertiary">{t("apiFilters")}</p>
          </section>

          <section id="mcp" aria-labelledby="mcp-h" className="mt-10 scroll-mt-20">
            <h2 id="mcp-h" className="t-heading">{ta("mcp")}</h2>
            <p className="mt-1 t-label text-text-secondary">{ta("mcpText")}</p>
            <pre className="mc-code mt-3"><code>{blocks.mcp}</code></pre>
            <h3 className="mt-5 t-label font-medium">{ta("validate")}</h3>
            <p className="mt-1 t-label text-text-secondary">{ta("validateText")}</p>
            <pre className="mc-code mt-3"><code>{blocks.validate}</code></pre>
          </section>

          <section id="ai" aria-labelledby="ai-h" className="mt-10 scroll-mt-20">
            <h2 id="ai-h" className="t-heading">{t("toc.ai")}</h2>
            <dl className="mt-2 grid gap-x-6 gap-y-3 sm:grid-cols-[10rem_1fr]">
              <dt className="t-label font-medium">{ta("llms")}</dt>
              <dd className="t-label text-text-secondary">
                {ta("llmsText")}{" "}
                <a href="/llms.txt" className="mc-link font-mono">/llms.txt</a> · <a href="/llms-full.txt" className="mc-link font-mono">/llms-full.txt</a>
              </dd>
              <dt className="t-label font-medium">{ta("md")}</dt>
              <dd className="t-label text-text-secondary">
                {ta("mdText")} <a href={`/akt/${example}.md`} className="mc-link font-mono">/akt/{example}.md</a>
              </dd>
              <dt className="t-label font-medium">JSON-LD</dt>
              <dd className="t-label text-text-secondary">{t("jsonld")}</dd>
            </dl>
          </section>

          <section id="tsitirane" aria-labelledby="cite-h" className="mt-10 scroll-mt-20">
            <h2 id="cite-h" className="t-heading">{t("toc.cite")}</h2>
            <p className="mt-1 t-label text-text-secondary">{ta("ruleText")}</p>
          </section>

          <section id="limiti" aria-labelledby="limits-h" className="mt-10 scroll-mt-20">
            <h2 id="limits-h" className="t-heading">{ta("limits")}</h2>
            <p className="mt-1 t-label text-text-secondary">{ta("limitsText")}</p>
            <pre className="mc-code mt-3"><code>{blocks.limits}</code></pre>
          </section>
        </div>
      </div>
    </Container>
  );
}
