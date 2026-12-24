// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { PasskeyButton } from "@/components/account/passkey-button";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { accountSession, currentAccount } from "@/lib/accounts";
import { deleteMyAccount, dropPasskey, saveName, signOutAccount } from "./actions";
import { forumOn } from "@/lib/forum";

export const dynamic = "force-dynamic";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("account");
  return { title: t("title"), robots: { index: false } };
}

/** The signed-in account: who, lawyer or not, passkeys, sign out, delete. */
export default async function ProfilePage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("account");
  const session = await accountSession();
  if (!session) redirect("/vhod");
  const account = await currentAccount();
  const keys = account?.passkeys.length ?? 0;
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <h1 className="t-title tracking-tight">{t("title")}</h1>
      <div className="mt-6 max-w-2xl space-y-3">
        {session.a ? <p>{t("you", { id: session.a })}</p> : null}
        {session.l ? (
          <p>{t("lawyer", { id: session.l })}</p>
        ) : (
          <p className="text-text-secondary">
            {t("notLawyer")} <Link href="/za-yuristi" className="mc-link">{t("lawyerLink")}</Link>
          </p>
        )}
      </div>

      {session.a ? (
        <section className="mt-10 max-w-2xl">
          <p className="text-[14px] text-text-secondary">{keys ? t("passkeys", { count: keys }) : t("noPasskey")}</p>
          {keys ? (
            <ul className="mt-2 space-y-1 text-[14px]">
              {account!.passkeys.map((p) => (
                <li key={p.id} className="flex items-center gap-3">
                  <span>{t("passkeyItem", { date: p.created.split("-").reverse().join(".") })}</span>
                  <span className="font-mono text-[12px] text-text-tertiary">{p.id.slice(0, 8)}</span>
                  <form action={dropPasskey}>
                    <input type="hidden" name="id" value={p.id} />
                    <button type="submit" className="mc-link text-[13px]">{t("passkeyRemove")}</button>
                  </form>
                </li>
              ))}
            </ul>
          ) : null}
          <div className="mt-3">
            <PasskeyButton kind="add" label={t("add")} next="/profil" />
          </div>
        </section>
      ) : null}

      {session.a && forumOn() ? (
        <section className="mt-10 max-w-2xl">
          <h2 className="text-[15px] font-medium">{t("nameTitle")}</h2>
          <p className="mt-1 text-[13px] text-text-secondary">{t("nameLede", { id: session.a })}</p>
          <form action={saveName} className="mt-3 flex flex-wrap items-center gap-2">
            <input name="name" defaultValue={account?.name ?? ""} maxLength={40} aria-label={t("nameTitle")} className="h-9 w-64 rounded-md border border-input bg-transparent px-3 text-[14px]" />
            <button type="submit" className="ui-btn ui-btn--secondary">{t("nameSave")}</button>
            {account?.name ? (
              <button type="submit" name="remove" value="1" className="mc-link text-[13px]">{t("nameRemove")}</button>
            ) : null}
          </form>
        </section>
      ) : null}

      <form action={signOutAccount} className="mt-10">
        <button type="submit" className="ui-btn ui-btn--secondary">{t("signOut")}</button>
      </form>

      {session.a ? (
        <section aria-labelledby="delete-h" className="mt-14 max-w-2xl border-t border-border pt-6">
          <h2 id="delete-h" className="text-[15px] font-medium">{t("deleteTitle")}</h2>
          <p className="mt-1 text-[13px] text-text-secondary">{t("deleteLede")}</p>
          <form action={deleteMyAccount} className="mt-3 space-y-3">
            <label className="flex items-center gap-2 text-[14px]">
              <input type="checkbox" name="confirm" required className="accent-[var(--ink)]" />
              {t("deleteConfirm")}
            </label>
            <button type="submit" className="ui-btn ui-btn--secondary">{t("delete")}</button>
          </form>
        </section>
      ) : null}
    </Container>
  );
}
