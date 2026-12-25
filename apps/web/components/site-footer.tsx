// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { AlethiaLockup } from "@alethialabs/brand/lockup";
import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { REPO_URL } from "@/lib/format";
import { places } from "@/lib/nav";

/**
 * The footer (docs/DESIGN.md „Navigation“): the notice that this is not an official site (#99), one
 * row of the secondary places, the API and the source, and the credit: the maker, then the partner's Alethia Labs lockup.
 */
export async function SiteFooter() {
  const t = await getTranslations("footer");
  const nav = await getTranslations("nav");
  const m = await getTranslations("meta");
  const link = "text-text-secondary hover:text-text-primary";
  return (
    <footer className="mt-16 border-t border-border print:hidden">
      <div className="vx-wrap py-6">
        <p role="note" className="t-meta text-text-secondary">
          {m("notOfficial")}{" "}
          <a href="https://dv.parliament.bg" className="mc-link" rel="noopener">
            {m("notOfficialSource")}
          </a>
          .
        </p>
        <nav aria-label={t("label")} className="mt-4 flex flex-wrap gap-x-5 gap-y-2 t-label">
          {places((p) => !p.primary).map((p) => (
            <Link key={p.href} href={p.href} className={link}>{nav(p.key)}</Link>
          ))}
          <Link href="/danni#api" className={link}>API</Link>
          <Link href="/danni#ai" className={link}>{nav("ai")}</Link>
          <a href={REPO_URL} className={link}>{t("source")}</a>
          <Link href="/za-proekta#kontakt" className={link}>{t("contact")}</Link>
        </nav>
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
          <p className="flex items-center gap-2 t-label text-text-secondary">
            <span>{t("builtBy")}</span>
            <a href="https://alethialabs.io" className="footer-lockup text-text-primary hover:opacity-80" rel="noopener">
              <AlethiaLockup tag="labs" size={20} />
            </a>
          </p>
          <p className="font-mono text-[11px] text-text-tertiary">{t("license")}</p>
        </div>
      </div>
    </footer>
  );
}
