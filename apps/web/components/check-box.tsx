// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useTranslations } from "next-intl";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { localePath } from "@/lib/format";
import type { CheckResult } from "@/lib/legal/check";
import type { Lang } from "@/lib/trust";
import { CheckResultView } from "./check-result";

interface Props {
  lang: Lang;
  demo: boolean;
  /** Prefilled values and the server's answer, on /proveri (also the no-JS path). */
  initialQuery?: string;
  initialDate?: string;
  initialResult?: CheckResult;
  /** Id of the heading that labels the form. */
  headingId?: string;
  /** A citation of a covered act, offered as a one-click example. */
  example?: string;
}

/**
 * „Провери препратка“. A plain GET form to /proveri that works without JavaScript; with it,
 * answers appear as you type from /api/v1/check, and submitting stays on the page.
 */
export function CheckBox({ lang, demo, initialQuery = "", initialDate = "", initialResult, headingId, example }: Props) {
  const t = useTranslations("check");
  const [query, setQuery] = useState(initialQuery);
  const [date, setDate] = useState(initialDate);
  const [result, setResult] = useState<CheckResult | undefined>(initialResult);
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);
  const last = useRef(`${initialQuery}|${initialDate}`);
  const abort = useRef<AbortController | null>(null);

  async function run(q: string, d: string) {
    const key = `${q}|${d}`;
    if (key === last.current && result) return;
    last.current = key;
    abort.current?.abort();
    if (!q.trim()) {
      setResult(undefined);
      return;
    }
    const ctrl = new AbortController();
    abort.current = ctrl;
    setPending(true);
    try {
      const params = new URLSearchParams({ q });
      if (d) params.set("date", d);
      const res = await fetch(`/api/v1/check?${params}`, { signal: ctrl.signal });
      if (!res.ok) throw new Error(String(res.status));
      const body = (await res.json()) as { result: CheckResult };
      setResult(body.result);
      setFailed(false);
      const url = new URL(window.location.href);
      if (url.pathname.endsWith("/proveri")) {
        url.searchParams.set("q", q);
        if (d) url.searchParams.set("den", d);
        else url.searchParams.delete("den");
        window.history.replaceState(null, "", url);
      }
    } catch (e) {
      if ((e as Error).name !== "AbortError") setFailed(true);
    } finally {
      if (abort.current === ctrl) setPending(false);
    }
  }

  // Instant answers: re-check shortly after typing stops.
  useEffect(() => {
    const id = window.setTimeout(() => void run(query, date), 250);
    return () => window.clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query, date]);

  function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    last.current = "";
    void run(query, date);
  }

  return (
    <div>
      <form action={localePath(lang, "/proveri")} method="get" onSubmit={onSubmit} aria-labelledby={headingId} role="search">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <label className="flex-1">
            <span className="vx-eyebrow">{t("label")}</span>
            <input
              name="q"
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t("placeholder")}
              autoComplete="off"
              spellCheck={false}
              maxLength={300}
              className="vx-clamp mt-1.5 block h-11 w-full border border-input bg-background px-3 text-[15px] outline-none focus-visible:border-text-primary"
            />
          </label>
          <label className="sm:w-44">
            <span className="vx-eyebrow">{t("dateLabel")}</span>
            <input
              name="den"
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
              aria-describedby="check-date-hint"
              className="vx-clamp mt-1.5 block h-11 w-full border border-input bg-background px-3 font-mono text-[13px] tabular outline-none focus-visible:border-text-primary"
            />
          </label>
          <button type="submit" className="vx-clamp inline-flex h-11 items-center justify-center bg-primary px-5 text-[14px] font-medium text-primary-foreground hover:bg-primary/90">
            {t("submit")}
          </button>
        </div>
        <p id="check-date-hint" className="mt-1.5 text-[12px] text-text-tertiary">
          {t("dateHint")}
          {example ? (
            <>
              {" · "}
              {t("examples")}{" "}
              <button type="button" className="mc-link" onClick={() => setQuery(example)}>
                {example}
              </button>
            </>
          ) : null}
        </p>
      </form>
      <div className="mt-4" aria-live="polite" aria-busy={pending}>
        {failed ? <p className="text-[13px] text-text-secondary" role="alert">{t("error")}</p> : null}
        {result ? (
          <div className={pending ? "opacity-60 transition-opacity" : undefined}>
            <CheckResultView result={result} lang={lang} demo={demo} />
          </div>
        ) : pending ? (
          <p className="text-[13px] text-text-tertiary">{t("checking")}</p>
        ) : null}
      </div>
    </div>
  );
}
