// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { LawyerDossier } from "@/components/lawyer/dossier";
import { LawyerVerifyForm } from "@/components/lawyer/verify-form";
import { Container, TierMark } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { getFinding } from "@/lib/data";
import { adjudicating } from "@/lib/lawyer";
import { buildDossier } from "@/lib/lawyer-dossier";
import { REGISTRY, decisionFor, queue, verdictsFor } from "@/lib/lawyer-data";
import { currentSession } from "@/lib/lawyer-session";
import { accountSession } from "@/lib/accounts";
import { gatewayOrigin, gatewaySecret } from "@/lib/kep-tls";
import { signOut, submitVerdict } from "../../actions";

// Per request: the form depends on the lawyer's session cookie.
export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ locale: string; id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const f = getFinding(id);
  const t = await getTranslations("lawyers");
  return { title: f ? `${t("action")}: ${f.src.label} → ${f.tgt.label}` : t("title"), robots: { index: false } };
}

export default async function VerifyPage({ params }: { params: Promise<{ locale: string; id: string }> }) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  const f = getFinding(id);
  if (!f) notFound();
  const t = await getTranslations("lawyers");
  const tt = await getTranslations("tier");
  const tk = await getTranslations("kind");
  const session = await currentSession();
  const account = session ? undefined : (await accountSession())?.a;
  const d = decisionFor(f.id);
  const q = queue();
  const pos = q.findIndex((x) => x.finding.id === f.id);
  const next = pos >= 0 ? q[pos + 1] : q[0];
  // a dissent waiting for a third lawyer: show both sides to anyone new to the finding
  const third = adjudicating(d, session?.id);
  const others = third ? d.counted : [];
  const lines = verdictsFor(f.id);
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <p className="text-[13px] text-text-secondary">
        <Link href="/za-yuristi" className="mc-link">{t("back")}</Link>
        {pos >= 0 ? <span className="ml-2 font-mono tabular">{t("position", { n: pos + 1, total: q.length })}</span> : null}
      </p>
      <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-[14px]">
        <TierMark tier={f.tier} label={tt(f.tier)} />
        <span className="text-text-secondary">{tk(f.kind)}</span>
        <Link href={`/nahodka/${f.id}`} className="mc-link">{t("openFinding")}</Link>
        <span className="font-mono text-[11.5px] text-text-tertiary">{f.id}</span>
      </div>

      <div className="mt-8">
        <LawyerDossier d={buildDossier(f)} />
      </div>

      {lines.length ? (
        <p className="mt-10 text-[13px] text-text-secondary">
          {t("statusLine", { confirm: d.confirm.length, dispute: d.dispute.length, unclear: d.unclear.length })}
        </p>
      ) : null}

      {others.length ? (
        <section aria-labelledby="dissent" className="mt-8 max-w-3xl border-l-2 border-text-primary pl-5">
          <h2 id="dissent" className="text-[17px] font-medium">{t("dissentTitle")}</h2>
          <p className="mt-1 text-[14px] text-text-secondary">{t("dissentLede")}</p>
          <ul className="mt-4 space-y-4 text-[14px]">
            {others.map((v) => (
              <li key={v.issue}>
                <p>
                  <strong className="font-medium">{t(`verdict.${v.verdict}`)}</strong>
                  <span className="ml-2 font-mono text-[12px] text-text-tertiary">{v.reviewer}</span>
                  {v.classification ? <span className="ml-2 text-text-secondary">· {t(`classifications.${v.classification}` as "classifications.other")}</span> : null}
                </p>
                {v.note ? <p className="mt-1 whitespace-pre-line text-text-secondary">{v.note}</p> : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <section aria-labelledby="answer" className="mt-10 max-w-3xl border-t border-border pt-8">
        <h2 id="answer" className="sr-only">{t("answerTitle")}</h2>
        <LawyerVerifyForm
          action={submitVerdict}
          finding={f.id}
          signedIn={session ? { id: session.id, verified: Boolean(REGISTRY[session.id]) } : undefined}
          nextHref={next && next.finding.id !== f.id ? `/za-yuristi/proverka/${next.finding.id}` : undefined}
          card={Boolean(gatewayOrigin() && gatewaySecret())}
          account={account}
        />
        {session ? (
          <form action={signOut} className="mt-4">
            <button type="submit" className="mc-link text-[13px]">{t("signOut")}</button>
          </form>
        ) : null}
      </section>
    </Container>
  );
}
