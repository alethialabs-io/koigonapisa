// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Input } from "@alethialabs/ui/input";
import { Label } from "@alethialabs/ui/label";
import { Textarea } from "@alethialabs/ui/textarea";
import { useTranslations } from "next-intl";
import { useActionState, useState, type ReactNode } from "react";
import type { ReviewState } from "@/app/[locale]/pregled/actions";
import { Link } from "@/i18n/navigation";
import { REPO_URL } from "@/lib/format";
import { ANSWERS, LIMITS, ROLES, VERDICTS } from "@/lib/review";

type Action = (prev: ReviewState, form: FormData) => Promise<ReviewState>;

/** Fields where any error means nothing (valid) was chosen. */
const CHOICES = new Set<string>(["reading", "facts", "verdict", "role", "conflictNote"]);

const hint = "mt-1 text-[12.5px] text-text-tertiary";
const choice =
  "flex cursor-pointer items-center gap-2 rounded-sm border border-input px-3 py-2 text-[14px] has-[:checked]:border-text-primary has-[:checked]:bg-surface-muted";

/**
 * The „Оспори / потвърди“ form: the three protocol questions (review/README.md §2), a reason,
 * sources, a conflict-of-interest declaration and an optional identity. Validation is repeated
 * on the server; after an invalid submission the answers come back and are kept.
 */
export function ReviewForm({
  action,
  target = "",
  fixedTarget = false,
  nextHref,
}: {
  action: Action;
  target?: string;
  /** The page already shows the finding: send its id without asking for it. */
  fixedTarget?: boolean;
  /** Where „Следващ проблем“ leads after a review is sent. */
  nextHref?: string;
}) {
  const t = useTranslations("review");
  const [state, formAction, pending] = useActionState(action, { status: "idle" } as ReviewState);
  const errors = state.status === "invalid" ? state.errors : {};
  const values: Record<string, string> = state.status === "invalid" ? state.values : {};
  // Remount the fields with the returned values after each invalid submission.
  const key = state.status === "invalid" ? JSON.stringify(values) : "fresh";
  const err = (k: keyof typeof errors) =>
    errors[k] ? (
      <p id={`${k}-err`} className="mt-1 text-[12.5px] font-medium text-text-primary">
        {errors[k] === "reasonRequired"
          ? t("reasonRequired")
          : CHOICES.has(k) || errors[k] === "required" || errors[k] === "too_small"
            ? t("fieldRequired")
            : t("fieldInvalid")}
      </p>
    ) : null;

  if (state.status === "ok" && state.number > 0) {
    return (
      <div role="status" className="mc-panel p-6">
        <p>{t("success", { number: state.number })}</p>
        <div className="mt-4 flex flex-wrap items-center gap-4">
          {nextHref ? (
            <Link href={nextHref} className="vx-clamp inline-flex h-10 items-center bg-primary px-5 text-[14px] font-medium text-primary-foreground hover:bg-primary/90">
              {t("next")}
            </Link>
          ) : null}
          <a href={state.url} className="mc-link">{t("successLink")}</a>
        </div>
      </div>
    );
  }

  const question = (name: "reading" | "facts" | "verdict", options: readonly string[]) => (
    <fieldset aria-describedby={`${name}-hint ${name}-err`}>
      <legend className="text-[15px] font-medium">{t(name)}</legend>
      <p id={`${name}-hint`} className={hint}>{t(`${name}Hint`)}</p>
      <div className="mt-2 flex flex-wrap gap-2">
        {options.map((v) => (
          <label key={v} className={choice}>
            <input type="radio" name={name} value={v} defaultChecked={values[name] === v} required className="accent-[var(--ink)]" />
            {t(v)}
          </label>
        ))}
      </div>
      {err(name)}
    </fieldset>
  );

  return (
    <form action={formAction} className="space-y-6" noValidate key={key}>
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

      {fixedTarget ? (
        <input type="hidden" name="target" value={target} />
      ) : (
      <div>
        <Label htmlFor="target">{t("target")}</Label>
        <Input id="target" name="target" defaultValue={values.target ?? target} key={target} required maxLength={LIMITS.target} aria-describedby="target-hint target-err" aria-invalid={Boolean(errors.target)} className="mt-1.5 font-mono" />
        <p id="target-hint" className={hint}>{t("targetHint")}</p>
        {err("target")}
      </div>
      )}

      {question("reading", ANSWERS)}
      {question("facts", ANSWERS)}
      {question("verdict", VERDICTS)}

      <div>
        <Label htmlFor="reasoning">{t("reasoning")}</Label>
        <Textarea id="reasoning" name="reasoning" defaultValue={values.reasoning} maxLength={LIMITS.reasoning} rows={7} aria-describedby="reasoning-hint reasoning-err" aria-invalid={Boolean(errors.reasoning)} className="mt-1.5" />
        <p id="reasoning-hint" className={hint}>{t("reasoningHint")}</p>
        {err("reasoning")}
      </div>

      <div>
        <Label htmlFor="sources">{t("sources")}</Label>
        <Textarea id="sources" name="sources" defaultValue={values.sources} maxLength={LIMITS.sources} rows={3} aria-describedby="sources-hint" className="mt-1.5" />
        <p id="sources-hint" className={hint}>{t("sourcesHint")}</p>
      </div>

      <ConflictField initial={values.conflict === "on"} note={values.conflictNote} error={err("conflictNote")} invalid={Boolean(errors.conflictNote)} />

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <Label htmlFor="name">{t("name")}</Label>
          <Input id="name" name="name" defaultValue={values.name} maxLength={LIMITS.name} autoComplete="name" aria-describedby="name-hint" className="mt-1.5" />
          <p id="name-hint" className={hint}>{t("nameHint")}</p>
        </div>
        <div>
          <Label htmlFor="role">{t("role")}</Label>
          <select
            id="role"
            name="role"
            defaultValue={values.role ?? ""}
            required
            aria-describedby="role-err"
            aria-invalid={Boolean(errors.role)}
            className="mt-1.5 h-9 w-full rounded-md border border-input bg-transparent px-3 text-[14px]"
          >
            <option value="" disabled>{t("roleChoose")}</option>
            {ROLES.map((r) => (
              <option key={r} value={r}>{t(`roles.${r}`)}</option>
            ))}
          </select>
          {err("role")}
        </div>
      </div>

      <div>
        <Label htmlFor="email">{t("email")}</Label>
        <Input id="email" name="email" type="email" defaultValue={values.email} maxLength={LIMITS.email} autoComplete="email" aria-describedby="email-hint email-err" aria-invalid={Boolean(errors.email)} className="mt-1.5" />
        <p id="email-hint" className={hint}>{t("emailHint")}</p>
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

/** The conflict-of-interest declaration (README §1): a box, and a short note once it is ticked. */
function ConflictField({ initial, note, error, invalid }: { initial: boolean; note?: string; error: ReactNode; invalid: boolean }) {
  const t = useTranslations("review");
  const [on, setOn] = useState(initial);
  return (
    <div>
      <label className="flex cursor-pointer items-start gap-2 text-[14px]">
        <input
          type="checkbox"
          name="conflict"
          checked={on}
          onChange={(e) => setOn(e.currentTarget.checked)}
          aria-describedby="conflict-hint"
          aria-controls="conflictNote"
          className="mt-1 accent-[var(--ink)]"
        />
        <span>{t("conflict")}</span>
      </label>
      <p id="conflict-hint" className={hint}>{t("conflictHint")}</p>
      {on ? (
        <div className="mt-3">
          <Label htmlFor="conflictNote">{t("conflictNote")}</Label>
          <Input id="conflictNote" name="conflictNote" defaultValue={note} maxLength={LIMITS.conflictNote} required aria-describedby="conflictNote-hint conflictNote-err" aria-invalid={invalid} className="mt-1.5" />
          <p id="conflictNote-hint" className={hint}>{t("conflictNoteHint")}</p>
          {error}
        </div>
      ) : null}
    </div>
  );
}
