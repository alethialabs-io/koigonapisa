// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { SupportForm } from "@/components/support-form";
import { loadSupporters, stripeReady, TIERS } from "@/lib/support";

/** Rendered per request so "payments open" follows the key; Stripe reads are still cached hourly. */
export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "pages.support" });
  return { title: t("title"), description: t("lede") };
}

const TIER_KEYS = ["supporter", "sponsor", "principal"] as const;
const PAYS = ["pays1", "pays2", "pays3", "pays4", "pays5"] as const;
const NOT = ["not1", "not2", "not3", "not4"] as const;

export default async function Support({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("pages.support");
  const open = stripeReady();
  const supporters = await loadSupporters();
  const eur = (n: number) => `${n.toLocaleString("bg-BG")} €`;

  return (
    <Container className="py-14">
      <p className="vx-eyebrow">{t("eyebrow")}</p>
      <h1 className="mt-2 max-w-3xl text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-[17px] text-text-secondary">{t("lede")}</p>

      <div className="mt-12 grid max-w-5xl gap-10 md:grid-cols-[1.1fr_1fr]">
        <section aria-labelledby="people-h">
          <h2 id="people-h" className="vx-eyebrow">{t("peopleEyebrow")}</h2>
          <p className="mt-2 mb-5 text-xl tracking-tight">{t("peopleTitle")}</p>
          <SupportForm
            open={open}
            labels={{
              once: t("once"),
              monthly: t("monthly"),
              amount: t("amount"),
              other: t("other"),
              give: t("give"),
              giveMonthly: t("giveMonthly"),
              busy: t("busy"),
              errorAmount: t("errorAmount"),
              errorStripe: t("errorStripe"),
              closed: t("closed"),
              choose: t("choose"),
            }}
          />
          <p className="mt-3 text-[12.5px] text-text-tertiary">{t("stripeNote")}</p>
        </section>

        <section aria-labelledby="pays-h">
          <h2 id="pays-h" className="vx-eyebrow">{t("paysEyebrow")}</h2>
          <ul className="mt-4 space-y-2.5 text-[14px]">
            {PAYS.map((k) => (
              <li key={k} className="flex gap-3">
                <span aria-hidden="true" className="text-text-tertiary">—</span>
                <span>{t(k)}</span>
              </li>
            ))}
          </ul>
          <div className="mt-8 rounded-[var(--radius-md)] border border-border-strong bg-surface-sunken p-5">
            <h2 className="vx-eyebrow">{t("notEyebrow")}</h2>
            <ul className="mt-3 space-y-2 text-[14px]">
              {NOT.map((k) => (
                <li key={k}>{t(k)}</li>
              ))}
            </ul>
          </div>
        </section>
      </div>

      <section className="mt-20 max-w-5xl" aria-labelledby="org-h">
        <h2 id="org-h" className="vx-eyebrow">{t("orgEyebrow")}</h2>
        <p className="mt-2 text-xl tracking-tight">{t("orgTitle")}</p>
        <div className="mt-6 grid gap-4 md:grid-cols-3">
          {TIER_KEYS.map((k) => (
            <article key={k} className={`mc-panel flex flex-col p-6 ${k === "principal" ? "border-[var(--ink)]" : ""}`}>
              <h3 className="text-[17px] tracking-tight">{t(`${k}Name`)}</h3>
              <p className="mt-2 font-mono text-[22px] tabular">
                {eur(TIERS[k].eur)}
                <span className="ml-1.5 text-[13px] text-text-tertiary">{TIERS[k].yearly ? t("perYear") : t("onceOff")}</span>
              </p>
              <ul className="mt-4 flex-1 space-y-2 text-[13.5px] text-text-secondary">
                {(t.raw(`${k}Gets`) as string[]).map((g) => (
                  <li key={g} className="flex gap-2">
                    <span aria-hidden="true">·</span>
                    <span>{g}</span>
                  </li>
                ))}
              </ul>
              <div className="mt-6">
                <a
                  href={`https://github.com/alethialabs-io/koigonapisa/issues/new?title=${encodeURIComponent(`Организация: ${t(`${k}Name`)}`)}`}
                  className="vx-clamp inline-flex h-10 items-center border border-input px-4 text-[13px] font-medium hover:bg-surface-muted"
                  rel="noopener"
                >
                  {t("tierPay")}
                </a>
              </div>
            </article>
          ))}
        </div>
        <p className="mt-4 max-w-3xl text-[13px] text-text-secondary">{t("invoice")}</p>
      </section>

      <section className="mt-20 max-w-5xl" aria-labelledby="thanks-h">
        <h2 id="thanks-h" className="vx-eyebrow">{t("thanksEyebrow")}</h2>
        {supporters.length === 0 ? (
          <p className="mt-3 text-[14px] text-text-secondary">{t("thanksEmpty")}</p>
        ) : (
          <ul className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-[15px]">
            {supporters.map((s) => (
              <li key={s.name} className={s.plan === "sponsor" || s.plan === "principal" ? "font-medium" : ""}>
                {s.name}
              </li>
            ))}
          </ul>
        )}
        <p className="mt-3 text-[12.5px] text-text-tertiary">{t("thanksNote")}</p>
      </section>
    </Container>
  );
}
