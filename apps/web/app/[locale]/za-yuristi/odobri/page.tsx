// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { TokenButton } from "@/components/lawyer/token-button";
import { Container } from "@/components/marks";
import { ROUTE_REGISTER_BG } from "@/lib/lawyer";
import { peekApproveToken } from "@/lib/lawyer-session";
import { approveLawyer } from "../actions";

export const dynamic = "force-dynamic";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("lawyers");
  return { title: t("approveTitle"), robots: { index: false } };
}

/**
 * A maintainer's approval link, from the team's private email: after looking the lawyer up in
 * the public register, one button records the pseudonym as checked (actions.ts approveLawyer).
 */
export default async function ApprovePage({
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
  const token = typeof sp.t === "string" ? sp.t.slice(0, 4000) : "";
  const peek = token ? peekApproveToken(token) : undefined;
  return (
    <Container className="py-14">
      <h1 className="text-[length:var(--text-display-sm)] tracking-tight">{t("approveTitle")}</h1>
      {peek ? (
        <>
          <p className="mt-3 max-w-2xl text-text-secondary">{t("approveLede")}</p>
          <p className="mt-4 font-mono text-[14px]">
            {peek.id} · {ROUTE_REGISTER_BG[peek.route]}
            {peek.name ? ` · ${peek.name}` : ""}
          </p>
          <div className="mt-8 max-w-2xl">
            <TokenButton action={approveLawyer} token={token} label={t("approveButton")} kind="approve" />
          </div>
        </>
      ) : (
        <p className="mt-3 max-w-2xl text-text-secondary">{t("confirmExpired")}</p>
      )}
    </Container>
  );
}
