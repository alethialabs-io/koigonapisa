// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";

type Kind = "create" | "login" | "add";

const toBytes = (s: string) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(s.length / 4) * 4, "=")), (c) => c.charCodeAt(0));
const toB64u = (b: ArrayBuffer | null | undefined) =>
  b ? btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "") : null;

async function post(body: unknown): Promise<{ ok: boolean; reason?: string; options?: Record<string, unknown> }> {
  const res = await fetch("/api/account/passkey", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), credentials: "same-origin" });
  return res.json();
}

/** Runs one passkey ceremony in the browser. */
async function ceremony(kind: Kind): Promise<{ ok: boolean; reason?: string }> {
  if (!window.PublicKeyCredential) return { ok: false, reason: "unsupported" };
  const start = await post({ step: "options", kind });
  if (!start.ok || !start.options) return start;
  const o = start.options as Record<string, unknown> & { challenge: string };
  if (kind === "login") {
    const cred = (await navigator.credentials.get({
      publicKey: { challenge: toBytes(o.challenge), rpId: o.rpId as string, userVerification: "preferred", timeout: o.timeout as number },
    })) as PublicKeyCredential | null;
    if (!cred) return { ok: false, reason: "cancelled" };
    const r = cred.response as AuthenticatorAssertionResponse;
    return post({
      step: "login",
      credential: { id: cred.id, clientDataJSON: toB64u(r.clientDataJSON), authenticatorData: toB64u(r.authenticatorData), signature: toB64u(r.signature), userHandle: toB64u(r.userHandle) },
    });
  }
  const user = o.user as { id: string; name: string; displayName: string };
  const cred = (await navigator.credentials.create({
    publicKey: {
      challenge: toBytes(o.challenge),
      rp: o.rp as PublicKeyCredentialRpEntity,
      user: { ...user, id: toBytes(user.id) },
      pubKeyCredParams: o.pubKeyCredParams as PublicKeyCredentialParameters[],
      authenticatorSelection: o.authenticatorSelection as AuthenticatorSelectionCriteria,
      attestation: "none",
      excludeCredentials: ((o.excludeCredentials as { id: string }[]) ?? []).map((c) => ({ type: "public-key" as const, id: toBytes(c.id) })),
      timeout: o.timeout as number,
    },
  })) as PublicKeyCredential | null;
  if (!cred) return { ok: false, reason: "cancelled" };
  const r = cred.response as AuthenticatorAttestationResponse;
  return post({ step: "create", kind, credential: { id: cred.id, clientDataJSON: toB64u(r.clientDataJSON), attestationObject: toB64u(r.attestationObject) } });
}

/** „Влезте с ключ за достъп“ / „Създайте профил“ / „Добавете ключ“; then `onDone`, or a load of `next`. */
export function PasskeyButton({ kind, label, next, onDone, primary = false }: { kind: Kind; label: string; next?: string; onDone?: () => void; primary?: boolean }) {
  const t = useTranslations("account");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | undefined>();
  return (
    <div>
      <button
        type="button"
        disabled={busy}
        className={`ui-btn ${primary ? "ui-btn--primary" : "ui-btn--secondary"} ui-btn--lg disabled:opacity-50`}
        onClick={async () => {
          setBusy(true);
          setError(undefined);
          try {
            const r = await ceremony(kind);
            if (r.ok) {
              if (onDone) {
                setBusy(false);
                onDone();
              } else window.location.assign(next ?? window.location.pathname);
              return;
            }
            setError(r.reason ?? "failed");
          } catch {
            // the browser's own dialog was closed, or no authenticator answered
            setError("cancelled");
          }
          setBusy(false);
        }}
      >
        {busy ? t("waiting") : label}
      </button>
      {error ? (
        <p role="alert" className="mt-2 text-[13px] text-text-secondary">
          {t.has(`errors.${error}`) ? t(`errors.${error}` as "errors.failed") : t("errors.failed")}
        </p>
      ) : null}
    </div>
  );
}
