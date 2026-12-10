// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Input } from "@alethialabs/ui/input";
import { Label } from "@alethialabs/ui/label";
import { Textarea } from "@alethialabs/ui/textarea";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useActionState } from "react";
import type { ReviewState } from "@/app/[locale]/pregled/actions";
import { REPO_URL } from "@/lib/format";
import { LIMITS, VERDICTS } from "@/lib/review";

type Action = (prev: ReviewState, form: FormData) => Promise<ReviewState>;

/** The form with `?target=` prefilled. Render inside a Suspense boundary. */
export function ReviewFormFromUrl({ action }: { action: Action }) {
  const params = useSearchParams();
  return <ReviewForm action={action} target={params.get("target") ?? ""} />;
}

/** The „Оспори / потвърди“ form. Validation is repeated on the server. */
export function ReviewForm({ action, target = "" }: { action: Action; target?: string }) {
  const t = useTranslations("review");
  const [state, formAction, pending] = useActionState(action, { status: "idle" } as ReviewState);
  const errors = state.status === "invalid" ? state.errors : {};
  const err = (k: keyof typeof errors) =>
    errors[k] ? (
      <p id={`${k}-err`} className="mt-1 text-[12.5px] font-medium text-text-primary">
        {errors[k] === "too_small" && k !== "reasoning" ? t("fieldRequired") : t("fieldInvalid")}
      </p>
    ) : null;

  if (state.status === "ok" && state.number > 0) {
    return (
      <div role="status" className="mc-panel p-6">
        <p>{t("success", { number: state.number })}</p>
        <a href={state.url} className="mc-link mt-3 inline-block">{t("successLink")}</a>
      </div>
    );
  }

  return (
    <form action={formAction} className="space-y-6" noValidate>
      {state.status !== "idle" && state.status !== "ok" ? (
        <div role="alert" className="rounded-[var(--radius-md)] border border-border-strong bg-surface-sunken p-4 text-[14px]">
          {state.status === "invalid" && t("errorInvalid")}
          {state.status === "rate-limited" && t("errorRate")}
          {state.status === "upstream-error" && t("errorUpstream")}
          {state.status === "not-configured" && (
            <>
              {t("errorNotConfigured")}{" "}
              <a className="mc-link" href={`${REPO_URL}/issues/new?labels=legal-review`}>{t("openIssue")}</a>
            </>
          )}
        </div>
      ) : null}

      <fieldset>
        <legend className="vx-eyebrow">{t("verdict")}</legend>
        <div className="mt-2 flex flex-wrap gap-2">
          {VERDICTS.map((v, i) => (
            <label key={v} className="flex cursor-pointer items-center gap-2 rounded-sm border border-input px-3 py-2 text-[14px] has-[:checked]:border-text-primary has-[:checked]:bg-surface-muted">
              <input type="radio" name="verdict" value={v} defaultChecked={i === 0} className="accent-[var(--ink)]" />
              {t(v)}
            </label>
          ))}
        </div>
      </fieldset>

      <div>
        <Label htmlFor="target">{t("target")}</Label>
        <Input id="target" name="target" defaultValue={target} key={target} required maxLength={LIMITS.target} aria-describedby="target-hint target-err" aria-invalid={Boolean(errors.target)} className="mt-1.5 font-mono" />
        <p id="target-hint" className="mt-1 text-[12.5px] text-text-tertiary">{t("targetHint")}</p>
        {err("target")}
      </div>

      <div>
        <Label htmlFor="reasoning">{t("reasoning")}</Label>
        <Textarea id="reasoning" name="reasoning" required minLength={LIMITS.reasoningMin} maxLength={LIMITS.reasoning} rows={8} aria-describedby="reasoning-hint reasoning-err" aria-invalid={Boolean(errors.reasoning)} className="mt-1.5" />
        <p id="reasoning-hint" className="mt-1 text-[12.5px] text-text-tertiary">{t("reasoningHint")}</p>
        {err("reasoning")}
      </div>

      <div>
        <Label htmlFor="sources">{t("sources")}</Label>
        <Textarea id="sources" name="sources" maxLength={LIMITS.sources} rows={3} aria-describedby="sources-hint" className="mt-1.5" />
        <p id="sources-hint" className="mt-1 text-[12.5px] text-text-tertiary">{t("sourcesHint")}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <Label htmlFor="name">{t("name")}</Label>
          <Input id="name" name="name" maxLength={LIMITS.name} autoComplete="name" className="mt-1.5" />
        </div>
        <div>
          <Label htmlFor="role">{t("role")}</Label>
          <Input id="role" name="role" maxLength={LIMITS.role} placeholder={t("rolePlaceholder")} className="mt-1.5" />
        </div>
      </div>

      <div>
        <Label htmlFor="email">{t("email")}</Label>
        <Input id="email" name="email" type="email" maxLength={LIMITS.email} autoComplete="email" aria-describedby="email-hint email-err" aria-invalid={Boolean(errors.email)} className="mt-1.5" />
        <p id="email-hint" className="mt-1 text-[12.5px] text-text-tertiary">{t("emailHint")}</p>
        {err("email")}
      </div>

      <div aria-hidden="true" className="absolute -left-[10000px] h-0 w-0 overflow-hidden">
        <label htmlFor="website">{t("honeypot")}</label>
        <input id="website" name="website" type="text" tabIndex={-1} autoComplete="off" />
      </div>

      <button type="submit" disabled={pending} className="vx-clamp inline-flex h-10 items-center bg-primary px-5 text-[14px] font-medium text-primary-foreground hover:bg-primary/90 disabled:opacity-50">
        {pending ? t("submitting") : t("submit")}
      </button>
    </form>
  );
}
