// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CheckTabs } from "@/components/check-tabs";
import { ScopedMessages } from "@/components/scoped-messages";
import { DecreeBox } from "@/components/decree-box";
import { Container } from "@/components/marks";
import { getActsLight, getIndex, knownFrom } from "@/lib/data";
import { actNames } from "@/lib/legal/check";
import { pageMeta } from "@/lib/meta";
import type { Lang } from "@/lib/trust";

type Params = Promise<{ locale: string }>;

export async function generateMetadata({
  params,
}: {
  params: Params;
}): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "decree" });
  return pageMeta({ title: t("title"), description: t("lede"), path: "/proveri/np" });
}

/** „Провери наказателно постановление“: paste a decree, check every provision it cites. */
export default async function DecreePage({ params }: { params: Params }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("decree");
  const tc = await getTranslations("check");
  return (
    <Container className="pt-4 pb-16 md:pt-6 print:py-0">
      <h1 id="decree-h" className="t-title print:hidden">{tc("pageTitle")}</h1>
      <CheckTabs current="/proveri/np" />
      <p className="mt-4 max-w-3xl t-label text-text-secondary print:hidden">{t("lede")}</p>
      <div className="mt-3 max-w-3xl">
        <ScopedMessages namespaces={["check", "decree"]}>
        <DecreeBox
          lang={locale as Lang}
          demo={getIndex().demo}
          acts={actNames({ index: getIndex(), acts: getActsLight() })}
          seeds={Object.fromEntries(
            getActsLight().flatMap((a) => {
              const k = knownFrom(a.summary.slug);
              return k ? [[a.summary.slug, k]] : [];
            }),
          )}
        />
        </ScopedMessages>
      </div>
    </Container>
  );
}
