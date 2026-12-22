// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { AlethiaLockup } from "@alethialabs/brand/lockup";
import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { REPO_URL } from "@/lib/format";

export async function SiteFooter() {
  const t = await getTranslations("footer");
  const nav = await getTranslations("nav");
  const m = await getTranslations("meta");
  return (
    <footer className="mt-24 border-t border-border print:hidden">
      <div className="vx-wrap grid gap-8 py-10 md:grid-cols-[1fr_auto]">
        <div>
          <p className="text-[15px] font-semibold tracking-[-0.02em]">{m("title")}</p>
          <p className="vx-eyebrow mt-1">{m("tagline")}</p>
          <p className="mt-6 flex items-center gap-2 text-[13px] text-text-secondary">
            <span>{t("builtBy")}</span>
            <a href="https://alethialabs.io" className="footer-lockup text-text-primary hover:opacity-80" rel="noopener">
              <AlethiaLockup tag="labs" size={22} />
            </a>
          </p>
          <p className="mt-3 font-mono text-[11px] text-text-tertiary">{t("license")}</p>
        </div>
        <nav aria-label={nav("label")} className="grid grid-cols-2 gap-x-8 gap-y-2 text-[13px] text-text-secondary">
          <Link href="/aktove" className="hover:text-text-primary">{nav("acts")}</Link>
          <Link href="/metodologia" className="hover:text-text-primary">{nav("method")}</Link>
          <Link href="/danni" className="hover:text-text-primary">{nav("data")}</Link>
          <Link href="/pokritie" className="hover:text-text-primary">{nav("coverage")}</Link>
          <Link href="/popravki" className="hover:text-text-primary">{nav("corrections")}</Link>
          <Link href="/komisii" className="hover:text-text-primary">{nav("committees")}</Link>
          <Link href="/za-ai" className="hover:text-text-primary">{nav("ai")}</Link>
          <Link href="/za-yuristi" className="hover:text-text-primary">{nav("lawyers")}</Link>
          <Link href="/pregled" className="hover:text-text-primary">{nav("review")}</Link>
          <Link href="/vklyuchete-se" className="hover:text-text-primary">{nav("join")}</Link>
          <Link href="/prinos" className="hover:text-text-primary">{nav("contribute")}</Link>
          <Link href="/podkrepa" className="hover:text-text-primary">{nav("support")}</Link>
          <Link href="/za-proekta" className="hover:text-text-primary">{nav("about")}</Link>
          <a href={REPO_URL} className="hover:text-text-primary">{t("source")}</a>
        </nav>
      </div>
    </footer>
  );
}
