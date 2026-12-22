// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { DecreeBox } from "@/components/decree-box";
import { Container } from "@/components/marks";
import { getActsLight, getIndex, knownFrom } from "@/lib/data";
import { actNames } from "@/lib/legal/check";
import { localePath } from "@/lib/format";
import type { Lang } from "@/lib/trust";
import { withSocial } from "@/lib/meta";

type Params = Promise<{ locale: string }>;

export async function generateMetadata({
  params,
}: {
  params: Params;
}): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "decree" });
  return withSocial({
    title: t("title"),
    description: t("lede"),
    alternates: { canonical: localePath(locale as Lang, "/proveri/np") },
  });
}

/** „Провери наказателно постановление“: paste a decree, check every provision it cites. */
export default async function DecreePage({ params }: { params: Params }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("decree");
  return (
    <Container className="py-14 print:py-0">
      <h1
        id="decree-h"
        className="text-[length:var(--text-display-sm)] print:hidden"
      >
        {t("title")}
      </h1>
      <p className="mt-3 max-w-2xl text-text-secondary print:hidden">
        {t("lede")}
      </p>
      <div className="mt-8 max-w-3xl">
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
      </div>
    </Container>
  );
}
