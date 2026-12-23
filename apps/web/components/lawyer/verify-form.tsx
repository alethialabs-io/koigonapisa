// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Input } from "@alethialabs/ui/input";
import { Label } from "@alethialabs/ui/label";
import { Textarea } from "@alethialabs/ui/textarea";
import { useTranslations } from "next-intl";
import { useActionState } from "react";
import type { VerdictState } from "@/app/[locale]/za-yuristi/actions";
import { Link } from "@/i18n/navigation";
import { CLASSIFICATIONS, LAWYER_LIMITS, LAWYER_VERDICTS, ROUTES } from "@/lib/lawyer";
import { KepStep } from "./kep-step";

type Action = (prev: VerdictState, form: FormData) => Promise<VerdictState>;

const hint = "mt-1 text-[12.5px] text-text-tertiary";
const choice =
  "flex cursor-pointer items-center gap-2 rounded-sm border border-input px-4 py-2.5 text-[15px] has-[:checked]:border-text-primary has-[:checked]:bg-surface-muted";
const BUTTON =
  "ui-btn ui-btn--primary ui-btn--lg disabled:opacity-50";

/**
 * „Вярно / Невярно / Не мога да преценя“ with an optional note and legal reading. Without a
 * session (`signedIn` unset) it also asks who the lawyer is and how they prove it: a КЕП-signed
 * statement (step 2, KepStep) or the email link; the answer waits for either. Validation is
 * repeated on the server, which also decides whether the answer is a third reviewer's.
 */
export function LawyerVerifyForm({
  action,
  finding,
  signedIn,
  nextHref,
}: {
  action: Action;
  finding: string;
  /** The pseudonym of the signed-in lawyer, and whether the register check is done. */
  signedIn?: { id: string; verified: boolean };
  nextHref?: string;
}) {
  const t = useTranslations("lawyers");
  const [state, formAction, pending] = useActionState(action, { status: "idle" } as VerdictState);
  const errors = state.status === "invalid" ? state.errors : {};
  const values: Record<string, string> = state.status === "invalid" ? state.values : {};
  const key = state.status === "invalid" ? JSON.stringify(values) : "fresh";
  const err = (k: keyof typeof errors) =>
    errors[k] ? (
      <p id={`${k}-err`} className="mt-1 text-[12.5px] font-medium text-text-primary">
        {["invalid_value", "too_small", "invalid_type"].includes(errors[k]!) ? t("fieldRequired") : t("fieldInvalid")}
      </p>
    ) : null;

  if (state.status === "filed" && state.number > 0) {
    return (
      <div role="status" className="mc-panel p-6">
        <p>{t("filed", { number: state.number })}</p>
        <div className="mt-4 flex flex-wrap items-center gap-4">
          {nextHref ? <Link href={nextHref} className={BUTTON}>{t("next")}</Link> : null}
          <a href={state.url} className="mc-link">{t("filedLink")}</a>
        </div>
      </div>
    );
  }
  if (state.status === "kep") {
    return <KepStep token={state.token} statement={state.statement} pdf={state.pdf} code={state.code} nextHref={nextHref} />;
  }
  if (state.status === "use-kep") {
    return (
      <div role="status" className="mc-panel p-6">
        <p>{t("useKep")}</p>
      </div>
    );
  }
  if (state.status === "check-email") {
    return (
      <div role="status" className="mc-panel p-6">
        <p>{t("checkEmail", { email: state.email })}</p>
      </div>
    );
  }

  return (
    <form action={formAction} className="space-y-7" noValidate key={key}>
      {state.status !== "idle" && state.status !== "filed" ? (
        <div role="alert" className="rounded-[var(--radius-md)] border border-border-strong bg-surface-sunken p-4 text-[14px]">
          {state.status === "invalid" && t("errorInvalid")}
          {state.status === "rate-limited" && t("errorRate")}
          {state.status === "upstream-error" && t("errorUpstream")}
          {state.status === "not-configured" && t("errorNotConfigured")}
        </div>
      ) : null}
      <input type="hidden" name="finding" value={finding} />

      <fieldset aria-describedby="verdict-err">
        <legend className="text-[15px] font-medium">{t("answerTitle")}</legend>
        <div className="mt-3 flex flex-wrap gap-2">
          {LAWYER_VERDICTS.map((v) => (
            <label key={v} className={choice}>
              <input type="radio" name="verdict" value={v} defaultChecked={values.verdict === v} required className="accent-[var(--ink)]" />
              {t(`verdict.${v}`)}
            </label>
          ))}
        </div>
        {err("verdict")}
      </fieldset>

      <div className="grid gap-5 sm:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <div>
          <Label htmlFor="classification">{t("classification")}</Label>
          <select
            id="classification"
            name="classification"
            defaultValue={values.classification ?? ""}
            className="mt-1.5 h-9 w-full rounded-md border border-input bg-transparent px-3 text-[14px]"
          >
            <option value="">{t("classificationNone")}</option>
            {CLASSIFICATIONS.map((c) => (
              <option key={c} value={c}>{t(`classifications.${c}`)}</option>
            ))}
          </select>
        </div>
        <div>
          <Label htmlFor="note">{t("note")}</Label>
          <Textarea id="note" name="note" defaultValue={values.note} maxLength={LAWYER_LIMITS.note} rows={3} aria-describedby="note-hint" className="mt-1.5" />
          <p id="note-hint" className={hint}>{t("noteHint")}</p>
        </div>
      </div>

      <label className="flex cursor-pointer items-start gap-2 text-[14px]">
        <input type="checkbox" name="conflict" defaultChecked={values.conflict === "on"} aria-describedby="conflict-hint" className="mt-1 accent-[var(--ink)]" />
        <span>
          {t("conflict")}
          <span id="conflict-hint" className="block text-[12.5px] text-text-tertiary">{t("conflictHint")}</span>
        </span>
      </label>

      {signedIn ? (
        <p className="text-[13px] text-text-secondary">
          {t("signedIn", { id: signedIn.id })} {signedIn.verified ? null : t("notVerified")}
        </p>
      ) : (
        <fieldset className="space-y-4 border-t border-border pt-6">
          <legend className="sr-only">{t("identityTitle")}</legend>
          <div>
            <p className="text-[15px] font-medium">{t("identityTitle")}</p>
            <p className={hint}>{t("identityLede")}</p>
          </div>
          <fieldset>
            <legend className="text-[14px]">{t("proof")}</legend>
            <div className="mt-2 flex flex-wrap gap-2">
              <label className={choice}>
                <input type="radio" name="how" value="kep" defaultChecked={values.how !== "email"} className="accent-[var(--ink)]" />
                {t("proofKep")}
              </label>
              <label className={choice}>
                <input type="radio" name="how" value="email" defaultChecked={values.how === "email"} className="accent-[var(--ink)]" />
                {t("proofEmail")}
              </label>
            </div>
            <p className={hint}>{t("proofHint")}</p>
          </fieldset>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <Label htmlFor="name">{t("name")}</Label>
              <Input id="name" name="name" defaultValue={values.name} maxLength={LAWYER_LIMITS.name} autoComplete="name" required aria-invalid={Boolean(errors.name)} aria-describedby="name-err" className="mt-1.5" />
              {err("name")}
            </div>
            <div>
              <Label htmlFor="route">{t("route")}</Label>
              <select
                id="route"
                name="route"
                defaultValue={values.route ?? ""}
                required
                aria-invalid={Boolean(errors.route)}
                aria-describedby="route-err"
                className="mt-1.5 h-9 w-full rounded-md border border-input bg-transparent px-3 text-[14px]"
              >
                <option value="" disabled>{t("routeChoose")}</option>
                {ROUTES.map((r) => (
                  <option key={r} value={r}>{t(`routes.${r}`)}</option>
                ))}
              </select>
              {err("route")}
            </div>
            <div>
              <Label htmlFor="number">{t("number")}</Label>
              <Input id="number" name="number" defaultValue={values.number} maxLength={LAWYER_LIMITS.number} required aria-invalid={Boolean(errors.number)} aria-describedby="number-hint number-err" className="mt-1.5 font-mono" />
              <p id="number-hint" className={hint}>{t("numberHint")}</p>
              {err("number")}
            </div>
            <div>
              <Label htmlFor="email">{t("email")}</Label>
              <Input id="email" name="email" type="email" defaultValue={values.email} maxLength={LAWYER_LIMITS.email} autoComplete="email" aria-invalid={Boolean(errors.email)} aria-describedby="email-hint email-err" className="mt-1.5" />
              <p id="email-hint" className={hint}>{t("emailHint")}</p>
              {err("email")}
            </div>
          </div>
          <label className="flex cursor-pointer items-start gap-2 text-[14px]">
            <input type="checkbox" name="publicName" defaultChecked={values.publicName === "on"} className="mt-1 accent-[var(--ink)]" />
            <span>
              {t("publicName")}
              <span className="block text-[12.5px] text-text-tertiary">{t("publicNameHint")}</span>
            </span>
          </label>
          <label className="flex cursor-pointer items-start gap-2 text-[14px]">
            <input type="checkbox" name="consent" defaultChecked={values.consent === "on"} required aria-describedby="consent-err" className="mt-1 accent-[var(--ink)]" />
            <span>
              {t("consent")}{" "}
              <Link href="/za-yuristi#danni" className="mc-link">{t("privacyLink")}</Link>
            </span>
          </label>
          {err("consent")}
        </fieldset>
      )}

      <div aria-hidden="true" className="absolute -left-[10000px] h-0 w-0 overflow-hidden">
        <label htmlFor="website">{t("honeypot")}</label>
        <input id="website" name="website" type="text" tabIndex={-1} autoComplete="off" />
      </div>

      <button type="submit" disabled={pending} className={BUTTON}>
        {pending ? t("submitting") : t("submit")}
      </button>
    </form>
  );
}
