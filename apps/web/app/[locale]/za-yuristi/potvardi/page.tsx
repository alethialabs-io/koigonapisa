// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { TokenButton } from "@/components/lawyer/token-button";
import { Container } from "@/components/marks";
import { peekEmailToken, peekGrantToken } from "@/lib/lawyer-session";
import { confirmEmail, signInWithGrant } from "../actions";

export const dynamic = "force-dynamic";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("lawyers");
  return { title: t("confirmTitle"), robots: { index: false } };
}

/** The email link lands here; the button (a POST) does the rest (actions.ts confirmEmail). */
export default async function ConfirmPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("lawyers");
  const sp = await searchParams;
  const token = typeof sp.t === "string" ? sp.t.slice(0, 12000) : "";
  const peek = token ? peekEmailToken(token) : undefined;
  // the sign-in link sent after a maintainer's approval
  const grant = typeof sp.g === "string" ? sp.g.slice(0, 2000) : "";
  if (grant) {
    const ok = Boolean(peekGrantToken(grant));
    return (
      <Container className="pt-4 pb-16 md:pt-6">
        <h1 className="t-title tracking-tight">{t("grantTitle")}</h1>
        {ok ? (
          <div className="mt-8 max-w-2xl">
            <TokenButton action={signInWithGrant} token={grant} label={t("grantButton")} kind="confirm" />
          </div>
        ) : (
          <p className="mt-3 max-w-2xl text-text-secondary">{t("confirmExpired")}</p>
        )}
      </Container>
    );
  }
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <h1 className="t-title tracking-tight">{t("confirmTitle")}</h1>
      {peek ? (
        <>
          <p className="mt-3 max-w-2xl text-text-secondary">{t("confirmLede", { name: peek.name })}</p>
          <div className="mt-8 max-w-2xl">
            <TokenButton action={confirmEmail} token={token} label={t("confirmButton")} kind="confirm" />
          </div>
        </>
      ) : (
        <p className="mt-3 max-w-2xl text-text-secondary">{t("confirmExpired")}</p>
      )}
    </Container>
  );
}
