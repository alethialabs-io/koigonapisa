// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useTranslations } from "next-intl";
import { useActionState } from "react";
import type { ApproveState, ConfirmState } from "@/app/[locale]/za-yuristi/actions";
import { Link } from "@/i18n/navigation";

type State = ConfirmState | ApproveState;

/**
 * One button that sends an emailed token back (the lawyer's confirmation, a maintainer's
 * approval). A POST, so link scanners in mail clients that open every link change nothing.
 */
export function TokenButton({
  action,
  token,
  label,
  kind,
}: {
  action: ((prev: ConfirmState, form: FormData) => Promise<ConfirmState>) | ((prev: ApproveState, form: FormData) => Promise<ApproveState>);
  token: string;
  label: string;
  kind: "confirm" | "approve";
}) {
  const t = useTranslations("lawyers");
  const [state, formAction, pending] = useActionState(action as unknown as (prev: State, form: FormData) => Promise<State>, { status: "idle" } as State);
  if (state.status === "approved") {
    return (
      <div role="status" className="mc-panel p-6">
        <p>{t("approveDone", { id: state.id })}</p>
        <a className="mc-link mt-2 inline-block" href={state.url}>{t("filedLink")}</a>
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
  if (state.status === "pending") {
    return (
      <div role="status" className="mc-panel p-6">
        <p>{t("confirmPending")}</p>
        <Link className="mc-link mt-4 inline-block" href="/za-yuristi">
          {t("back")}
        </Link>
      </div>
    );
  }
  if (state.status === "done") {
    return (
      <div role="status" className="mc-panel p-6">
        <p>{t("confirmDone", { id: state.id })}</p>
        {state.issueUrl ? (
          <p className="mt-2">
            {t("confirmDoneVerdict")} <a className="mc-link" href={state.issueUrl}>{t("filedLink")}</a>
          </p>
        ) : null}
        <Link className="mc-link mt-4 inline-block" href="/za-yuristi">
          {t("back")}
        </Link>
      </div>
    );
  }
  return (
    <form action={formAction} className="space-y-4">
      {state.status === "expired" ? <p role="alert">{t("confirmExpired")}</p> : null}
      {state.status === "not-configured" ? <p role="alert">{t("errorNotConfigured")}</p> : null}
      {state.status === "upstream-error" ? <p role="alert">{t("errorUpstream")}</p> : null}
      <input type="hidden" name="t" value={token} />
      {kind === "approve" ? (
        <div>
          <label htmlFor="approve-email" className="text-[14px] font-medium">{t("approveEmail")}</label>
          <input
            id="approve-email"
            name="email"
            type="email"
            autoComplete="off"
            maxLength={254}
            aria-describedby="approve-email-hint"
            className="mt-1.5 h-9 w-full rounded-md border border-input bg-transparent px-3 text-[14px]"
          />
          <p id="approve-email-hint" className="mt-1 text-[12.5px] text-text-tertiary">{t("approveEmailHint")}</p>
        </div>
      ) : null}
      <button
        type="submit"
        disabled={pending}
        data-kind={kind}
        className="ui-btn ui-btn--primary ui-btn--lg disabled:opacity-50"
      >
        {pending ? t("submitting") : label}
      </button>
    </form>
  );
}
