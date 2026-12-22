// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { ReviewForm } from "@/components/review-form";
import { Link } from "@/i18n/navigation";
import { actShort, findReference, getAllFindings, getFinding, getIndex } from "@/lib/data";
import { opinionsFor } from "@/lib/opinions";
import { nextInQueue, queueActs, reviewQueue } from "@/lib/review-queue";
import { formatDate } from "@/lib/format";
import type { Lang } from "@/lib/trust";
import { submitReview } from "./actions";
import { withSocial } from "@/lib/meta";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "review" });
  return withSocial({ title: t("title"), description: t("lede") }, "/pregled");
}

/** What the reviewer is judging, so they need not leave the page: citing text, target, kind, day. */
async function FindingSummary({ id, lang }: { id: string; lang: Lang }) {
  const f = getFinding(id);
  if (!f) return null;
  const t = await getTranslations("review");
  const tk = await getTranslations("kind");
  const quote = findReference(f.reference)?.quote;
  return (
    <section aria-labelledby="summary" className="mc-panel mt-10 max-w-2xl p-5 text-[14px]">
      <h2 id="summary" className="vx-eyebrow">{t("summary")}</h2>
      <dl className="mt-3 space-y-3">
        <div>
          <dt className="text-text-tertiary">{t("summaryCiting")}</dt>
          <dd className="mt-0.5">
            {f.src.label}
            {quote ? <span className="ml-2 text-text-secondary">„{quote}“</span> : null}
          </dd>
        </div>
        <div>
          <dt className="text-text-tertiary">{t("summaryTarget")}</dt>
          <dd className="mt-0.5">{f.tgt.label}</dd>
        </div>
        <div className="flex flex-wrap gap-x-8 gap-y-3">
          <div>
            <dt className="text-text-tertiary">{t("summaryKind")}</dt>
            <dd className="mt-0.5">{tk(f.kind)}</dd>
          </div>
          <div>
            <dt className="text-text-tertiary">{t("summaryDate")}</dt>
            <dd className="mt-0.5 font-mono tabular">{formatDate(f.asOf, lang)}</dd>
          </div>
        </div>
      </dl>
      <p className="mt-3 text-[13px] text-text-secondary">{f.explanation[lang]}</p>
      <Link href={`/nahodka/${f.id}`} className="mc-link mt-3 inline-block text-[13px]">{t("summaryOpen")}</Link>
    </section>
  );
}

const BUTTON =
  "vx-clamp inline-flex h-10 items-center bg-primary px-5 text-[14px] font-medium text-primary-foreground hover:bg-primary/90";
const SHOWN = 30;

const href = (id: string, act: string) => `/pregled?target=${encodeURIComponent(id)}${act ? `&akt=${act}` : ""}`;

/** The open findings, in the order a reviewer should take them; `act` narrows to one act. */
function queueFor(act: string) {
  const order = getIndex().acts.map((a) => a.slug);
  const all = reviewQueue(getAllFindings(), (id) => opinionsFor(id).opinions.length, order);
  const queue = act ? all.filter((q) => q.finding.act === act) : all;
  return { queue, acts: queueActs(all, order) };
}

/** No finding chosen: where to start, by act, and the first findings of the queue. */
async function Queue({ act }: { act: string }) {
  const t = await getTranslations("review");
  const tk = await getTranslations("kind");
  const tt = await getTranslations("tier");
  const { queue, acts } = queueFor(act);
  const total = acts.reduce((n, a) => n + a.count, 0);
  const chip = (on: boolean) =>
    `rounded-sm border px-2.5 py-1 text-[13px] ${on ? "border-text-primary bg-surface-muted" : "border-border hover:border-text-secondary"}`;
  return (
    <>
      {queue[0] ? (
        <Link href={href(queue[0].finding.id, act)} className={`${BUTTON} mt-8`}>
          {t("start")}
        </Link>
      ) : (
        <p className="mt-8 text-text-secondary">{t("queueEmpty")}</p>
      )}
      <nav aria-label={t("byAct")} className="mt-8 flex flex-wrap gap-2">
        <Link href="/pregled" className={chip(!act)}>
          {t("all")} <span className="tabular text-text-tertiary">{total}</span>
        </Link>
        {acts.map((a) => (
          <Link key={a.act} href={`/pregled?akt=${a.act}`} className={chip(a.act === act)}>
            {actShort(a.act)} <span className="tabular text-text-tertiary">{a.count}</span>
          </Link>
        ))}
      </nav>
      <ol className="mt-6 divide-y divide-border border-y border-border text-[14px]">
        {queue.slice(0, SHOWN).map(({ finding: f, opinions }) => (
          <li key={f.id}>
            <Link href={href(f.id, act)} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 py-2.5 hover:bg-surface-muted">
              <span>{f.src.label}</span>
              <span className="text-text-tertiary">→</span>
              <span>{f.tgt.label}</span>
              <span className="ml-auto text-[12.5px] text-text-secondary">
                {tk(f.kind)} · {tt(f.tier)} · {t("opinionCount", { count: opinions })}
              </span>
            </Link>
          </li>
        ))}
      </ol>
      {queue.length > SHOWN ? <p className="mt-3 text-[13px] text-text-tertiary">{t("more", { count: queue.length - SHOWN })}</p> : null}
    </>
  );
}

export default async function ReviewPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("review");
  const sp = await searchParams;
  const target = typeof sp.target === "string" ? sp.target.slice(0, 200) : "";
  const rawAct = typeof sp.akt === "string" ? sp.akt : "";
  const act = getIndex().acts.some((a) => a.slug === rawAct) ? rawAct : "";
  const known = target ? getFinding(target) : undefined;
  if (!target) {
    return (
      <Container className="py-14">
        <h1 className="text-[length:var(--text-display-sm)]">{t("title")}</h1>
        <p className="mt-3 max-w-2xl text-text-secondary">{t("queueLede")}</p>
        <Queue act={act} />
      </Container>
    );
  }
  const { queue } = queueFor(act);
  const pos = queue.findIndex((q) => q.finding.id === target);
  const next = known ? nextInQueue(queue, target) : undefined;
  return (
    <Container className="py-14">
      <p className="text-[13px] text-text-secondary">
        <Link href={act ? `/pregled?akt=${act}` : "/pregled"} className="mc-link">
          {t("toQueue")}
        </Link>
        {pos >= 0 ? <span className="ml-2 tabular">{t("position", { n: pos + 1, total: queue.length })}</span> : null}
      </p>
      <h1 className="mt-3 text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-text-secondary">{t("lede")}</p>
      {known ? <FindingSummary id={target} lang={locale as Lang} /> : null}
      <div className="mt-10 max-w-2xl">
        <ReviewForm
          action={submitReview}
          target={target}
          fixedTarget={Boolean(known)}
          nextHref={next ? href(next.finding.id, act) : undefined}
        />
      </div>
    </Container>
  );
}
