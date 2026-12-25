// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Label } from "@alethialabs/ui/label";
import { useTranslations } from "next-intl";
import { useActionState, useEffect, useRef } from "react";
import type { KepState } from "@/app/[locale]/za-yuristi/actions";
import { Link } from "@/i18n/navigation";
import { KEP_MAX_BYTES } from "@/lib/lawyer";

/** Sends the signed file to the upload route (app/api/lawyer/kep/route.ts). */
async function upload(_prev: KepState, form: FormData): Promise<KepState> {
  const file = form.get("file");
  if (!(file instanceof File) || file.size === 0) return { status: "refused", reason: "no-file" };
  if (file.size > KEP_MAX_BYTES) return { status: "refused", reason: "too-large" };
  try {
    const res = await fetch("/api/lawyer/kep", { method: "POST", body: form, credentials: "same-origin" });
    return (await res.json()) as KepState;
  } catch {
    return { status: "upstream-error" };
  }
}

const BUTTON = "ui-btn ui-btn--primary ui-btn--lg disabled:opacity-50";
const SECONDARY = "ui-btn ui-btn--secondary";

function download(name: string, type: string, bytes: Uint8Array | string) {
  const url = URL.createObjectURL(new Blob([bytes as BlobPart], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

const fromBase64 = (b64: string) => Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));

/**
 * Step 2 of a КЕП sign-in: download the statement (PDF, or text for a separate .p7s), sign it
 * with the КЕП, upload the signed file. The server checks it (lib/lawyer-kep.ts) and files the
 * answer that was waiting.
 */
export function KepStep({
  token,
  statement,
  pdf,
  code,
  nextHref,
}: {
  token: string;
  statement: string;
  pdf: string;
  code: string;
  nextHref?: string;
}) {
  const t = useTranslations("lawyers.kep");
  const [state, formAction, pending] = useActionState(upload, { status: "idle" } as KepState);
  // the step replaces the form further down the page: bring it into view and say where we are
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    const el = title.current;
    if (!el) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.scrollIntoView({ block: "start", behavior: still ? "auto" : "smooth" });
    el.focus({ preventScroll: true });
  }, []);

  if (state.status === "filed") {
    return (
      <div role="status" className="mc-panel p-6">
        <p>{t("done", { id: state.id })}</p>
        <p className="mt-2 text-[14px] text-text-secondary">{t("doneVerified")}</p>
        <div className="mt-4 flex flex-wrap items-center gap-4">
          {nextHref ? <Link href={nextHref} className={BUTTON}>{t("next")}</Link> : null}
          {state.url ? <a href={state.url} className="mc-link">{t("filedLink")}</a> : null}
        </div>
      </div>
    );
  }

  if (state.status === "pending") {
    return (
      <div role="status" className="mc-panel p-6">
        <p>{t("pending")}</p>
        <p className="mt-2 text-[14px] text-text-secondary">{state.email ? t("pendingEmail") : t("pendingNoEmail")}</p>
      </div>
    );
  }

  const restart = state.status === "expired" || (state.status === "refused" && (state.reason === "time" || state.reason === "replay"));
  return (
    <div className="mc-panel scroll-mt-20 space-y-6 p-6">
      <div>
        <h3 ref={title} tabIndex={-1} className="scroll-mt-20 text-[17px] font-medium focus:outline-none">{t("title")}</h3>
        <p className="mt-1 text-[14px] text-text-secondary">{t("lede")}</p>
        <p className="mt-1 text-[14px] font-medium">{t("noEmail")}</p>
        <p className="mt-2 font-mono text-[13px]">{t("code", { code })}</p>
      </div>

      {state.status !== "idle" ? (
        <div role="alert" className="rounded-[var(--radius-md)] border border-border-strong bg-surface-sunken p-4 text-[14px]">
          {state.status === "refused" ? t(`refused.${state.reason}`) : t(`errors.${state.status}`)}
          {restart ? <span className="block mt-1">{t("restart")}</span> : null}
        </div>
      ) : null}

      <ol className="list-decimal space-y-5 pl-5 text-[15px]">
        <li>
          <p>{t("step1")}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <button type="button" className={SECONDARY} onClick={() => download("koigonapisa-vhod.pdf", "application/pdf", fromBase64(pdf))}>
              {t("downloadPdf")}
            </button>
            <button type="button" className={SECONDARY} onClick={() => download("koigonapisa-vhod.txt", "text/plain;charset=utf-8", statement)}>
              {t("downloadTxt")}
            </button>
          </div>
          <p className="mt-1 text-[12.5px] text-text-tertiary">{t("formats")}</p>
        </li>
        <li>
          <p>{t("step2")}</p>
          <Link href="/za-yuristi#podpis" target="_blank" rel="noopener" className="mc-link text-[13px]">{t("howLink")}</Link>
        </li>
        <li>
          <form action={formAction} className="space-y-3" encType="multipart/form-data">
            <input type="hidden" name="t" value={token} />
            <Label htmlFor="kep-file">{t("step3")}</Label>
            <input id="kep-file" name="file" type="file" required accept=".pdf,.p7s,.p7m,.txt,application/pdf,application/pkcs7-signature" className="block text-[14px]" />
            <button type="submit" disabled={pending} className={BUTTON}>
              {pending ? t("checking") : t("submit")}
            </button>
          </form>
        </li>
      </ol>
      <p className="text-[12.5px] text-text-tertiary">{t("privacy")}</p>
    </div>
  );
}
