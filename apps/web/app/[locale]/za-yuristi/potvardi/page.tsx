// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { TokenButton } from "@/components/lawyer/token-button";
import { Container } from "@/components/marks";
import { peekEmailToken } from "@/lib/lawyer-session";
import { confirmEmail } from "../actions";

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
  return (
    <Container className="py-14">
      <h1 className="text-[length:var(--text-display-sm)] tracking-tight">{t("confirmTitle")}</h1>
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
