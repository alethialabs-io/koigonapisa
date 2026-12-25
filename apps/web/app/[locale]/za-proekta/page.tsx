// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { AlethiaLockup } from "@alethialabs/brand/lockup";
import type { Metadata } from "next";
import { Link } from "@/i18n/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CopyButton } from "@/components/copy-button";
import { Container } from "@/components/marks";
import { REPO_URL } from "@/lib/format";
import { pageMeta } from "@/lib/meta";
import { supportEnabled } from "@/lib/support";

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

export default async function About({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("pages.about");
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
              ["/vklyuchete-se", "helpCode"],
              ["/podkrepa", "helpMoney"],
            ] as const
          )
            .filter(([href]) => href !== "/podkrepa" || supportEnabled())
            .map(([href, k]) => (
              <Link key={href} href={href} className="block rounded-lg border border-border bg-surface p-4 hover:bg-surface-muted">
                <h3 className="t-body font-medium">{t(k)}</h3>
                <p className="mt-2 text-[14px] text-text-secondary">{t(`${k}Text`)}</p>
              </Link>
            ))}
        </div>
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
