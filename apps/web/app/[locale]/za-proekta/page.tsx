// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { AlethiaLockup } from "@alethialabs/brand/lockup";
import type { Metadata } from "next";
import { Link } from "@/i18n/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CopyButton } from "@/components/copy-button";
import { Container } from "@/components/marks";
import { OpenWork } from "@/components/open-work";
import { REPO_URL, SITE_URL } from "@/lib/format";
import { pageMeta } from "@/lib/meta";
import { supportEnabled } from "@/lib/support";

/** The open tasks (#zadachi) are read from GitHub at most once an hour. */
export const revalidate = 3600;

/** Screenshots of the live site, taken by .github/workflows/screenshots.yml (#72). */
const SHOTS = ["home", "act", "ranking", "reader", "decree-check"] as const;
/** Public addresses; Cloudflare Email Routing forwards them to the maintainer (docs/ACCOUNTS.md „Mail“). */
const CONTACTS = [
  ["contactGeneral", "inquiry@koigonapisa.bg"],
  ["contactPrivacy", "privacy@koigonapisa.bg"],
  ["contactSecurity", "security@koigonapisa.bg"],
] as const;
const LOGOS = ["lockup-dark", "lockup-light", "mark-dark", "mark-light"] as const;

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "pages.about" });
  return pageMeta({ title: t("title"), description: t("p1"), path: "/za-proekta" });
}

/**
 * „За проекта“: what it is, how to help (it took in /vklyuchete-se and /prinos on 26.12: the open
 * tasks from GitHub and the line for an agent, under #zadachi), who makes it, contact, press.
 */
export default async function About({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("pages.about");
  const agentLine = `Прочети ${SITE_URL}/join.txt и го следвай.`;
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <h1 className="t-title">{t("title")}</h1>
      <div className="vx-prose mt-3 max-w-3xl">
        <p>{t("p1")}</p>
        <p>{t("p2")}</p>
        <p>{t("p3")}</p>
      </div>
      <section id="pomognete" aria-labelledby="help-h" className="mt-12 max-w-5xl scroll-mt-20">
        <h2 id="help-h" className="t-heading">{t("helpTitle")}</h2>
        <div className={`mt-5 grid gap-4 ${supportEnabled() ? "md:grid-cols-3" : "md:grid-cols-2"}`}>
          {(
            [
              ["/pregled", "helpLawyer"],
              ["#zadachi", "helpCode"],
              ["/podkrepa", "helpMoney"],
            ] as const
          )
            .filter(([href]) => href !== "/podkrepa" || supportEnabled())
            .map(([href, k]) => {
              const body = (
                <>
                  <h3 className="t-body font-medium">{t(k)}</h3>
                  <p className="mt-2 text-[14px] text-text-secondary">{t(`${k}Text`)}</p>
                </>
              );
              const card = "block rounded-lg border border-border bg-surface p-4 hover:bg-surface-muted";
              return href.startsWith("#") ? (
                <a key={href} href={href} className={card}>{body}</a>
              ) : (
                <Link key={href} href={href} className={card}>{body}</Link>
              );
            })}
        </div>
      </section>
      <section id="zadachi" aria-labelledby="tasks-h" className="mt-12 scroll-mt-20">
        <h2 id="tasks-h" className="t-heading">{t("tasksTitle")}</h2>
        <div className="mt-3 max-w-3xl rounded-lg border border-border bg-surface-sunken p-4">
          <p className="text-[14px] text-text-secondary">{t("agentLine")}</p>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <code className="break-all font-mono text-[14px]">{agentLine}</code>
            <CopyButton text={agentLine} label={t("pressCopy")} done={t("pressCopied")} failed={t("pressCopyFailed")} />
          </div>
        </div>
        <OpenWork />
        <p className="mt-6 text-[14px]">
          <a href={`${REPO_URL}/blob/main/CONTRIBUTING.md`} className="mc-link" rel="noopener">{t("rules")}</a>
        </p>
      </section>
      <section className="mt-10 max-w-3xl rounded-lg border border-border bg-surface p-5" aria-labelledby="alethia-h">
        <h2 id="alethia-h" className="text-[15px] font-medium">{t("builtBy")}</h2>
        <p className="mt-4 text-text-secondary">{t("builtByText")}</p>
        <a href="https://alethialabs.io" className="mt-5 inline-block text-text-primary hover:opacity-80" aria-label="Alethia Labs">
          <AlethiaLockup tag="labs" size={40} />
        </a>
        <p className="mt-3 text-[13px] text-text-tertiary">{t("license")}</p>
        <p className="mt-5">
          <a href={REPO_URL} className="mc-link text-[14px]">
            {t("source")}
          </a>
        </p>
      </section>
      <section id="kontakt" className="mt-6 max-w-3xl scroll-mt-20 rounded-lg border border-border bg-surface p-5" aria-labelledby="contact-h">
        <h2 id="contact-h" className="text-[15px] font-medium">{t("contactTitle")}</h2>
        <dl className="mt-4 grid grid-cols-1 gap-x-6 gap-y-2 text-[14px] sm:grid-cols-[auto_1fr]">
          {CONTACTS.map(([k, address]) => (
            <div key={k} className="contents">
              <dt className="text-text-secondary">{t(k)}</dt>
              <dd>
                <a className="mc-link" href={`mailto:${address}`}>{address}</a>
              </dd>
            </div>
          ))}
        </dl>
      </section>
      <section id="press" className="mt-6 max-w-3xl rounded-lg border border-border bg-surface p-5" aria-labelledby="press-h">
        <h2 id="press-h" className="text-[15px] font-medium">{t("press")}</h2>
        <p className="mt-4 text-text-secondary">{t("pressText")}</p>
        <h3 className="mt-6 text-[14px] font-medium">{t("pressLogos")}</h3>
        <ul className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-[14px]">
          {LOGOS.map((l) => (
            <li key={l}>
              <a className="mc-link font-mono text-[13px]" href={`/press/koigonapisa-${l}.svg`} download>
                koigonapisa-{l}.svg
              </a>
            </li>
          ))}
        </ul>
        <h3 className="mt-6 text-[14px] font-medium">{t("pressCards")}</h3>
        <ul className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-[14px]">
          <li>
            <a className="mc-link" href={`/${locale}/opengraph-image`}>{t("pressCardHome")}</a>
          </li>
          <li>
            <a className="mc-link" href={`/${locale}/akt/gpk/opengraph-image`}>{t("pressCardAct")}</a>
          </li>
        </ul>
        <h3 className="mt-6 text-[14px] font-medium">{t("pressShots")}</h3>
        <ul className="mt-2 grid grid-cols-1 gap-y-1 text-[14px] sm:grid-cols-2">
          {SHOTS.map((name) => (
            <li key={name}>
              {t(`shot.${name}`)}:{" "}
              {(["desktop", "phone"] as const).map((size, i) => (
                <span key={size}>
                  {i ? " · " : ""}
                  <a className="mc-link" href={`/press/koigonapisa-${name}-${size}.png`} download>{t(`shotSize.${size}`)}</a>
                </span>
              ))}
            </li>
          ))}
        </ul>
        <h3 className="mt-6 text-[14px] font-medium">{t("pressOneLiner")}</h3>
        {(["oneLinerBg", "oneLinerEn"] as const).map((k) => (
          <div key={k} className="mt-3 flex items-start justify-between gap-4 border-t border-border-faint pt-3">
            <p className="text-[14px]" lang={k === "oneLinerBg" ? "bg" : "en"}>{t(k)}</p>
            <CopyButton text={t(k)} label={t("pressCopy")} done={t("pressCopied")} failed={t("pressCopyFailed")} />
          </div>
        ))}
      </section>
    </Container>
  );
}
