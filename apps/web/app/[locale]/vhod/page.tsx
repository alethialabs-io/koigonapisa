// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { PasskeyButton } from "@/components/account/passkey-button";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { accountSession } from "@/lib/accounts";
import { store } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("account");
  return { title: t("signInTitle"), robots: { index: false } };
}

/** Sign in or make an account, with a passkey (lib/accounts.ts). Lawyers go on with a КЕП. */
export default async function SignInPage({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("account");
  if (await accountSession()) redirect("/profil");
  const deleted = (await searchParams).deleted === "1";
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <h1 className="t-title tracking-tight">{t("signInTitle")}</h1>
      <p className="mt-1 max-w-2xl t-label text-text-secondary">{t("signInLede")}</p>
      {deleted ? <p role="status" className="mt-6 max-w-2xl">{t("deleted")}</p> : null}
      {store() ? (
        <div className="mt-8 flex max-w-2xl flex-col gap-6">
          <PasskeyButton kind="login" label={t("login")} next="/profil" primary />
          <div>
            <PasskeyButton kind="create" label={t("create")} next="/profil" />
            <p className="mt-2 text-[13px] text-text-secondary">{t("createHint")}</p>
          </div>
        </div>
      ) : (
        <p className="mt-8 max-w-2xl text-text-secondary">{t("notConfigured")}</p>
      )}
      <p className="mt-10 text-[14px] text-text-secondary">
        {t("lawyerHint")} <Link href="/za-yuristi" className="mc-link">{t("lawyerLink")}</Link>
      </p>
    </Container>
  );
}
