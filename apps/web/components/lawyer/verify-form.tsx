// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Input } from "@alethialabs/ui/input";
import { Label } from "@alethialabs/ui/label";
import { Textarea } from "@alethialabs/ui/textarea";
import { useTranslations } from "next-intl";
import { AlertCircle } from "lucide-react";
import { useActionState, useEffect, useState, type FormEvent } from "react";
import type { VerdictState } from "@/app/[locale]/za-yuristi/actions";
import { Link } from "@/i18n/navigation";
import { CLASSIFICATIONS, FIELD_ORDER, LAWYER_LIMITS, LAWYER_VERDICTS, ROUTES, emailNeeded, firstInvalid, parseLawyerForm, type LawyerErrors, type Proof } from "@/lib/lawyer";
import { KepStep } from "./kep-step";

const FIELD_ORDER_INDEX: Partial<Record<string, number>> = Object.fromEntries(FIELD_ORDER.map((k, i) => [k, i]));

type Action = (prev: VerdictState, form: FormData) => Promise<VerdictState>;

const hint = "mt-1 text-[12.5px] text-text-tertiary";
const choice =
  "flex cursor-pointer items-center gap-2 rounded-sm border border-input px-4 py-2.5 text-[15px] has-[:checked]:border-text-primary has-[:checked]:bg-surface-muted";
const BUTTON =
  "ui-btn ui-btn--primary ui-btn--lg disabled:opacity-50";

/**
 * „Вярно / Невярно / Не мога да преценя“ with an optional note and legal reading. Without a
 * session (`signedIn` unset) it also asks who the lawyer is; they prove it with a КЕП-signed
 * statement (step 2, KepStep), or, behind „Нямате КЕП?“, with the email link; the answer waits
 * for either. The form checks itself before sending (the same parser as the server): nothing is
 * sent while a field is wrong, a summary at the top lists what to fix and the first wrong field
 * takes the focus. The server checks again and decides whether the answer is a third reviewer's.
 */
export function LawyerVerifyForm({
  action,
  finding,
  signedIn,
  nextHref,
  card = false,
}: {
  action: Action;
  finding: string;
  /** The pseudonym of the signed-in lawyer, and whether the register check is done. */
  signedIn?: { id: string; verified: boolean };
  nextHref?: string;
  /** Whether the card route (the КЕП gateway, lib/kep-tls.ts) is configured. */
  card?: boolean;
}) {
  const t = useTranslations("lawyers");
  const [state, formAction, pending] = useActionState(action, { status: "idle" } as VerdictState);
  const errors = state.status === "invalid" ? state.errors : {};
  const values: Record<string, string> = state.status === "invalid" ? state.values : {};
  const key = state.status === "invalid" ? JSON.stringify(values) : "fresh";
  // the card route: on to the gateway, which asks the browser for the certificate
  const cardUrl = state.status === "card" ? state.url : undefined;
  useEffect(() => {
    if (cardUrl) window.location.assign(cardUrl);
  }, [cardUrl]);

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
  if (state.status === "card") {
    return (
      <div role="status" className="mc-panel p-6">
        <p>{t("proofHints.card")}</p>
      </div>
    );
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
    <VerdictFields
      key={key}
      formAction={formAction}
      pending={pending}
      finding={finding}
      signedIn={signedIn}
      card={card}
      values={values}
      serverErrors={errors}
      notice={
        state.status === "rate-limited" ? t("errorRate") : state.status === "upstream-error" ? t("errorUpstream") : state.status === "not-configured" ? t("errorNotConfigured") : undefined
      }
    />
  );
}

const FIELD_ID: Partial<Record<keyof LawyerErrors, string>> = { verdict: "verdict-confirm" };
const fieldId = (k: keyof LawyerErrors) => FIELD_ID[k] ?? k;

/** Focus a field and bring it to the middle of the screen (no smooth scroll under reduced motion). */
function focusField(k: keyof LawyerErrors | undefined) {
  if (!k) return;
  const el = document.getElementById(fieldId(k));
  if (!el) return;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  el.scrollIntoView({ block: "center", behavior: still ? "auto" : "smooth" });
  el.focus({ preventScroll: true });
}

function VerdictFields({
  formAction,
  pending,
  finding,
  signedIn,
  card,
  values,
  serverErrors,
  notice,
}: {
  formAction: (form: FormData) => void;
  pending: boolean;
  finding: string;
  signedIn?: { id: string; verified: boolean };
  card: boolean;
  values: Record<string, string>;
  serverErrors: LawyerErrors;
  notice?: string;
}) {
  const t = useTranslations("lawyers");
  const [errors, setErrors] = useState<LawyerErrors>(serverErrors);
  const [how, setHow] = useState<Proof>(
    values.how === "email" ? "email" : values.how === "kep" || !card ? "kep" : "card",
  );
  const [route, setRoute] = useState(values.route ?? "");
  const showEmail = emailNeeded(how, route);

  // back from the server with errors: the first wrong field takes the focus
  const first = firstInvalid(serverErrors);
  useEffect(() => focusField(first), [first]);

  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    const r = parseLawyerForm(new FormData(e.currentTarget), !signedIn);
    if (r.ok) {
      setErrors({});
      return;
    }
    // nothing is sent while a field is wrong (React skips the action of a prevented submit)
    e.preventDefault();
    setErrors(r.errors);
    requestAnimationFrame(() => focusField(firstInvalid(r.errors)));
  };
  // a field the reader changes is no longer marked
  const onChange = (e: FormEvent<HTMLFormElement>) => {
    const name = (e.target as HTMLInputElement).name as keyof LawyerErrors;
    if (errors[name])
      setErrors((prev) => {
        const next = { ...prev };
        delete next[name];
        return next;
      });
  };

  const message = (k: keyof LawyerErrors) => {
    const code = errors[k];
    if (!code) return "";
    const required = ["invalid_value", "too_small", "invalid_type", "invalid_union"].includes(code);
    return required && t.has(`fieldErrors.${k}`) ? t(`fieldErrors.${k}` as "fieldErrors.verdict") : t("fieldInvalid");
  };
  const err = (k: keyof LawyerErrors) =>
    errors[k] ? (
      <p id={`${k}-err`} className="ui-field-error">
        <AlertCircle className="size-3.5 flex-none" aria-hidden="true" />
        {message(k)}
      </p>
    ) : null;
  // an email the form no longer asks for (another register, or back to the КЕП) is not wrong
  const wrong = (Object.keys(errors) as (keyof LawyerErrors)[]).filter((k) => k !== "email" || showEmail).sort((a, b) => (FIELD_ORDER_INDEX[a] ?? 99) - (FIELD_ORDER_INDEX[b] ?? 99));

  return (
    <form action={formAction} onSubmit={onSubmit} onChange={onChange} className="space-y-7" noValidate>
      {wrong.length ? (
        <div role="alert" className="rounded-[var(--radius-md)] border-2 border-text-primary bg-surface p-4 text-[14px]">
          <p className="flex items-center gap-2 font-medium">
            <AlertCircle className="size-4 flex-none" aria-hidden="true" />
            {t("errorInvalid")}
          </p>
          <ul className="mt-2 list-disc space-y-1 pl-6">
            {wrong.map((k) => (
              <li key={k}>
                <a
                  href={`#${fieldId(k)}`}
                  className="mc-link"
                  onClick={(e) => {
                    e.preventDefault();
                    focusField(k);
                  }}
                >
                  {k === "finding" ? t("errorUpstream") : message(k)}
                </a>
              </li>
            ))}
          </ul>
        </div>
      ) : notice ? (
        <div role="alert" className="rounded-[var(--radius-md)] border border-border-strong bg-surface-sunken p-4 text-[14px]">{notice}</div>
      ) : null}
      <input type="hidden" name="finding" value={finding} />

      <fieldset aria-describedby={errors.verdict ? "verdict-err" : undefined} className="ui-field-group" data-invalid={Boolean(errors.verdict)}>
        <legend className="text-[15px] font-medium">{t("answerTitle")}</legend>
        <div className="mt-3 flex flex-wrap gap-2">
          {LAWYER_VERDICTS.map((v) => (
            <label key={v} className={choice}>
              <input id={`verdict-${v}`} type="radio" name="verdict" value={v} defaultChecked={values.verdict === v} required className="accent-[var(--ink)]" />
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
          <input type="hidden" name="how" value={how} />
          {card && how !== "email" ? (
            <fieldset>
              <legend className="text-[14px] font-medium">{t("proofTitle")}</legend>
              <div className="mt-2 grid gap-2 sm:grid-cols-2">
                {(["card", "kep"] as const).map((p) => (
                  <label key={p} className={`${choice} items-start`}>
                    <input type="radio" name="proof" value={p} checked={how === p} onChange={() => setHow(p)} className="mt-1 accent-[var(--ink)]" />
                    <span>
                      {t(`proofs.${p}`)}
                      <span className="block text-[12.5px] text-text-tertiary">{t(`proofHints.${p}`)}</span>
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>
          ) : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <Label htmlFor="name">{t("name")}</Label>
              <Input id="name" name="name" defaultValue={values.name} maxLength={LAWYER_LIMITS.name} autoComplete="name" required aria-invalid={errors.name ? true : undefined} aria-describedby={errors.name ? "name-err" : undefined} className="mt-1.5" />
              {err("name")}
            </div>
            <div>
              <Label htmlFor="route">{t("route")}</Label>
              <select
                id="route"
                name="route"
                defaultValue={values.route ?? ""}
                onChange={(e) => setRoute(e.target.value)}
                required
                aria-invalid={errors.route ? true : undefined}
                aria-describedby={errors.route ? "route-err" : undefined}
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
              <Input id="number" name="number" defaultValue={values.number} maxLength={LAWYER_LIMITS.number} required aria-invalid={errors.number ? true : undefined} aria-describedby={`number-hint${errors.number ? " number-err" : ""}`} className="mt-1.5 font-mono" />
              <p id="number-hint" className={hint}>{t("numberHint")}</p>
              {err("number")}
            </div>
            {showEmail ? (
              <div>
                <Label htmlFor="email">{t("email")}</Label>
                <Input id="email" name="email" type="email" defaultValue={values.email} maxLength={LAWYER_LIMITS.email} autoComplete="email" required aria-invalid={errors.email ? true : undefined} aria-describedby={`email-hint${errors.email ? " email-err" : ""}`} className="mt-1.5" />
                <p id="email-hint" className={hint}>{how === "email" ? t("emailHintLink") : t("emailHint")}</p>
                {err("email")}
              </div>
            ) : null}
          </div>
          <label className="flex cursor-pointer items-start gap-2 text-[14px]">
            <input type="checkbox" name="publicName" defaultChecked={values.publicName === "on"} className="mt-1 accent-[var(--ink)]" />
            <span>
              {t("publicName")}
              <span className="block text-[12.5px] text-text-tertiary">{t("publicNameHint")}</span>
            </span>
          </label>
          <div className="ui-field-group" data-invalid={Boolean(errors.consent)}>
            <label className="flex cursor-pointer items-start gap-2 text-[14px]">
              <input id="consent" type="checkbox" name="consent" defaultChecked={values.consent === "on"} required aria-invalid={errors.consent ? true : undefined} aria-describedby={errors.consent ? "consent-err" : undefined} className="mt-1 accent-[var(--ink)]" />
              <span>
                {t("consent")}{" "}
                <Link href="/za-yuristi#danni" className="mc-link">{t("privacyLink")}</Link>
              </span>
            </label>
            {err("consent")}
          </div>
        </fieldset>
      )}

      <div aria-hidden="true" className="absolute -left-[10000px] h-0 w-0 overflow-hidden">
        <label htmlFor="website">{t("honeypot")}</label>
        <input id="website" name="website" type="text" tabIndex={-1} autoComplete="off" />
      </div>

      <div>
        {signedIn || how === "card" ? null : <p className="mb-3 text-[13px] text-text-secondary">{how === "kep" ? t("kepNext") : t("emailNext")}</p>}
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
          <button type="submit" disabled={pending} className={BUTTON}>
            {pending ? t("submitting") : signedIn || how === "email" ? t("submit") : how === "card" ? t("submitCard") : t("submitKep")}
          </button>
          {signedIn ? null : (
            <button type="button" onClick={() => setHow(how === "email" ? (card ? "card" : "kep") : "email")} className="mc-link text-[13px] text-text-secondary hover:text-text-primary">
              {how === "email" ? t("withKep") : t("noKep")}
            </button>
          )}
        </div>
      </div>
    </form>
  );
}
