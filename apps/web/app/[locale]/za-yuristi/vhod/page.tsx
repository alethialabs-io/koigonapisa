// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { lawyerSecret, unseal } from "@/lib/lawyer-crypto";
import type { KepState } from "@/lib/lawyer-flow";

export const dynamic = "force-dynamic";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("lawyers.kep");
  return { title: t("cardTitle"), robots: { index: false } };
}

const BUTTON = "ui-btn ui-btn--primary ui-btn--lg";
const ERRORS = new Set(["expired", "rate-limited", "not-configured", "upstream-error"]);

/**
 * Where a card sign-in lands (app/api/lawyer/kep-tls/route.ts): the outcome, sealed in `k` so the
 * page shows only what the server decided. `e` is a start that failed before the gateway.
 */
export default async function CardOutcomePage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("lawyers.kep");
  const sp = await searchParams;
  const secret = lawyerSecret();
  const k = typeof sp.k === "string" ? sp.k.slice(0, 8000) : "";
  const e = typeof sp.e === "string" && ERRORS.has(sp.e) ? (sp.e as "expired") : undefined;
  const state: KepState = (k && secret ? unseal<KepState>(k, "kep-result", secret) : undefined) ?? (e ? { status: e } : { status: "expired" });

  let text: string;
  let sub: string | undefined;
  if (state.status === "filed") {
    text = t("signedIn", { id: state.id });
    sub = state.url ? t("doneVerified") : undefined;
  } else if (state.status === "pending") {
    text = t("pending");
    sub = state.email ? t("pendingEmail") : t("pendingNoEmail");
  } else if (state.status === "unknown") text = t("unknown");
  else if (state.status === "refused") text = t(`refused.${state.reason}`);
  else if (state.status === "idle") text = t("errors.expired");
  else text = t(`errors.${state.status}`);

  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <h1 className="t-title tracking-tight">{t("cardTitle")}</h1>
      <div role="status" className="mc-panel mt-8 max-w-2xl p-6">
        <p>{text}</p>
        {sub ? <p className="mt-2 text-[14px] text-text-secondary">{sub}</p> : null}
        <div className="mt-4 flex flex-wrap items-center gap-4">
          <Link href="/za-yuristi#queue" className={BUTTON}>{t("toQueue")}</Link>
          {state.status === "filed" && state.url ? <a href={state.url} className="mc-link">{t("filedLink")}</a> : null}
        </div>
      </div>
    </Container>
  );
}
