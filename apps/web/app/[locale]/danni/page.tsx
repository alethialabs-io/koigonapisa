// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container, JsonLd } from "@/components/marks";
import { getIndex } from "@/lib/data";
import { REPO_URL, SITE_URL, localePath } from "@/lib/format";
import type { Lang } from "@/lib/trust";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "pages.data" });
  return { title: t("title"), description: t("lede") };
}

export default async function DataPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const t = await getTranslations("pages.data");
  const m = await getTranslations("meta");
  const index = getIndex();
  const files = [
    { href: "/api/v1/index.json", label: t("index") },
    ...index.acts.map((a) => ({ href: `/api/v1/acts/${a.slug}.json`, label: `${t("act")} · ${a.short}` })),
    { href: "/api/v1/graph.json", label: t("graph") },
    { href: "/api/v1/schema.json", label: t("schema") },
    { href: "/api/openapi.json", label: t("openapi") },
  ];
  const dataset = {
    "@context": "https://schema.org",
    "@type": "Dataset",
    name: `${m("title")} — ${lang === "bg" ? "препратки и находки" : "references and findings"}`,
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
      <p className="vx-eyebrow">{t("eyebrow")}</p>
      <h1 className="mt-2 text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-text-secondary">{t("lede")}</p>
      <h2 className="mt-12 text-xl tracking-tight">{t("files")}</h2>
      <ul className="mt-4 max-w-3xl divide-y divide-border border-y border-border">
        {files.map((f) => (
          <li key={f.href} className="flex flex-wrap items-center justify-between gap-2 py-3 text-[14px]">
            <span>{f.label}</span>
            <a href={f.href} className="mc-link font-mono text-[12.5px]">
              {f.href}
            </a>
          </li>
        ))}
      </ul>
      <h2 className="mt-12 text-xl tracking-tight">{t("releases")}</h2>
      <p className="mt-2 max-w-2xl text-text-secondary">
        {t("releasesNote")}{" "}
        <a href={`${REPO_URL}/releases`} className="mc-link">
          GitHub Releases
        </a>
      </p>
      <p className="vx-eyebrow mt-8">{t("license")}</p>
    </Container>
  );
}
