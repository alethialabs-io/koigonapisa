// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { DecreeReportView } from "@/components/decree-report";
import { Container } from "@/components/marks";
import { ScopedMessages } from "@/components/scoped-messages";
import { getActsLight, getIndex, knownFrom } from "@/lib/data";
import { actNames } from "@/lib/legal/check";
import type { Lang } from "@/lib/trust";

type Params = Promise<{ locale: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "decree" });
  // the check lives in the URL fragment: there is nothing here for a search engine
  return { title: t("reportTitle"), robots: { index: false } };
}

/**
 * A4 paper whatever the theme: black on white, the table header on every page, no row split
 * across pages. Printing from the browser („Запазете като PDF“) gives the court-ready report (#50).
 */
const PRINT_CSS = `
@page { size: A4; margin: 16mm 15mm 18mm; }
@media print {
  html, body { background: #fff !important; }
  body { padding: 0 !important; }
  main > .vx-wrap { max-width: none !important; padding: 0 !important; }
  .np-report { font-size: 10pt; line-height: 1.4; }
  .np-report, .np-report * { color: #000 !important; border-color: #9a9a9a !important; }
  .np-report .np-muted, .np-report .np-muted * { color: #3a3a3a !important; }
  .np-report .np-box { background: #f2f2f2 !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  .np-report .mc-dot { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  .np-report .mc-dot--ok { background: #666 !important; }
  .np-report .mc-dot--defect { border-color: #000 !important; background: transparent !important; }
  .np-report .mc-dot--signal { border-color: #666 !important; }
  .np-report a { text-decoration: none; }
  .np-report thead { display: table-header-group; }
  .np-report tr, .np-report .np-keep { break-inside: avoid; page-break-inside: avoid; }
  .np-report h1 { font-size: 15pt; }
}
`;

/** „Справка за препратките в наказателно постановление“, ready to print or save as PDF. */
export default async function DecreeReportPage({ params }: { params: Params }) {
  const { locale } = await params;
  setRequestLocale(locale);
  return (
    <Container className="pt-6 pb-16 print:py-0">
      <style>{PRINT_CSS}</style>
      <ScopedMessages namespaces={["check", "decree"]}>
        <DecreeReportView
          lang={locale as Lang}
          acts={actNames({ index: getIndex(), acts: getActsLight() })}
          seeds={Object.fromEntries(
            getActsLight().flatMap((a) => {
              const k = knownFrom(a.summary.slug);
              return k ? [[a.summary.slug, k]] : [];
            }),
          )}
        />
      </ScopedMessages>
    </Container>
  );
}
