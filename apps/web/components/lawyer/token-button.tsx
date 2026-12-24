// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useTranslations } from "next-intl";
import { useActionState } from "react";
import type { ApproveState } from "@/app/[locale]/za-yuristi/actions";

/**
 * The maintainer's approval: one button that sends the emailed token back. A POST, so link
 * scanners in mail clients that open every link change nothing.
 */
export function TokenButton({
  action,
  token,
  label,
}: {
  action: (prev: ApproveState, form: FormData) => Promise<ApproveState>;
  token: string;
  label: string;
}) {
  const t = useTranslations("lawyers");
  const [state, formAction, pending] = useActionState(action, { status: "idle" } as ApproveState);
  if (state.status === "approved") {
    return (
      <div role="status" className="mc-panel p-6">
        <p>{t("approveDone", { id: state.id })}</p>
        <a className="mc-link mt-2 inline-block" href={state.url}>{t("filedLink")}</a>
      </div>
    );
  }
  return (
    <form action={formAction} className="space-y-4">
      {state.status === "expired" ? <p role="alert">{t("confirmExpired")}</p> : null}
      {state.status === "upstream-error" ? <p role="alert">{t("errorUpstream")}</p> : null}
      <input type="hidden" name="t" value={token} />
      <button type="submit" disabled={pending} className="ui-btn ui-btn--primary ui-btn--lg disabled:opacity-50">
        {pending ? t("submitting") : label}
      </button>
    </form>
  );
}
