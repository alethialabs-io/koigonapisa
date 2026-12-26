// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { UserRound, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "@/i18n/navigation";
import { avatarLetter, bgDate, opensAccount, type AccountView } from "@/lib/account-view";
import { PasskeyButton } from "./passkey-button";

async function send(body: unknown): Promise<{ ok: boolean; reason?: string; view?: AccountView }> {
  const res = await fetch("/api/account", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), credentials: "same-origin" });
  return res.json();
}

/** Who is signed in (GET /api/account); undefined when offline or the server does not answer. */
async function fetchView(): Promise<AccountView | undefined> {
  try {
    const res = await fetch("/api/account", { credentials: "same-origin", cache: "no-store" });
    return res.ok ? ((await res.json()) as AccountView) : undefined;
  } catch {
    return undefined;
  }
}

/**
 * The profile in the top bar (docs/DESIGN.md „Navigation“): an avatar that opens a modal
 * <dialog> with everything /profil and /vhod had: sign in or make an account with a passkey, the
 * lawyer link, passkeys, the forum name, sign out, delete. A link to `#profil` on any page opens
 * it too (the old URLs redirect to `/#profil`). Who is signed in comes from /api/account after
 * load, so no page reads the session cookie and pages stay cacheable.
 */
export function AccountMenu() {
  const t = useTranslations("account");
  const router = useRouter();
  const [view, setView] = useState<AccountView>();
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState<string>();
  const [busy, setBusy] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const button = useRef<HTMLButtonElement>(null);

  const load = useCallback(async () => {
    const next = await fetchView();
    if (next) setView(next);
  }, []);

  // who is signed in: asked once after load, answered off the effect's own turn
  useEffect(() => {
    let live = true;
    void fetchView().then((next) => {
      if (live && next) setView(next);
    });
    return () => {
      live = false;
    };
  }, []);

  // `#profil` (and the old `#vhod`) opens the dialog, on arrival and on a click on such a link
  useEffect(() => {
    const check = () => {
      if (!opensAccount(window.location.hash)) return;
      window.history.replaceState(null, "", window.location.pathname + window.location.search);
      setOpen(true);
    };
    // on arrival too, but off the effect's own turn
    void Promise.resolve().then(check);
    window.addEventListener("hashchange", check);
    return () => window.removeEventListener("hashchange", check);
  }, []);

  useEffect(() => {
    if (open && dialog.current && !dialog.current.open) dialog.current.showModal();
  }, [open]);

  const close = () => dialog.current?.close();

  /** After a sign-in, a sign-out or a change: the new state here, and the page's server parts redrawn. */
  const changed = async (next?: AccountView) => {
    if (next) setView(next);
    else await load();
    router.refresh();
  };

  const act = async (body: Record<string, unknown>, done?: string) => {
    setBusy(true);
    setNote(undefined);
    try {
      const r = await send(body);
      if (r.ok) {
        await changed(r.view);
        if (done) setNote(done);
      } else {
        if (r.view) setView(r.view);
        setNote(r.reason === "name" ? t("nameError") : t("errors.failed"));
      }
    } catch {
      setNote(t("errors.failed"));
    }
    setBusy(false);
  };

  const signedIn = view?.signedIn === true;
  const letter = avatarLetter(view);
  const label = signedIn ? t("title") : t("signInTitle");

  return (
    <>
      <button
        ref={button}
        type="button"
        onClick={() => setOpen(true)}
        aria-haspopup="dialog"
        aria-label={label}
        title={label}
        className={`inline-flex size-8 flex-none items-center justify-center rounded-full border text-[13px] font-medium transition-colors ${signedIn ? "border-text-primary bg-text-primary text-background hover:opacity-85" : "border-border text-text-secondary hover:bg-surface-muted hover:text-text-primary"}`}
      >
        {letter ?? <UserRound className="size-4" aria-hidden="true" />}
      </button>
      {open ? (
        <dialog
          ref={dialog}
          aria-labelledby="account-h"
          onClose={() => {
            setOpen(false);
            setNote(undefined);
            button.current?.focus();
          }}
          onClick={(e) => {
            if (e.target === dialog.current) close();
          }}
          className="ui-pop mx-auto mt-[12vh] max-h-[80vh] w-[min(26rem,calc(100vw-1.5rem))] overflow-y-auto rounded-xl p-0 text-text-primary backdrop:bg-[var(--scrim,oklch(0.09_0_0/0.4))]"
        >
          <div className="flex items-center justify-between border-b border-border px-4 py-3">
            <h2 id="account-h" className="text-[15px] font-medium">{label}</h2>
            <button type="button" onClick={close} className="ui-btn ui-btn--ghost w-8 px-0" aria-label={t("close")}>
              <X className="size-4" aria-hidden="true" />
            </button>
          </div>
          <div className="space-y-5 px-4 py-4 text-[14px]">
            {note ? <p role="status" className="text-text-secondary">{note}</p> : null}
            {!view?.signedIn ? (
              <>
                <p className="text-text-secondary">{t("signInLede")}</p>
                {view && !view.configured ? (
                  <p className="text-text-secondary">{t("notConfigured")}</p>
                ) : (
                  <div className="flex flex-col gap-4">
                    <PasskeyButton kind="login" label={t("login")} primary onDone={() => void changed()} />
                    <div>
                      <PasskeyButton kind="create" label={t("create")} onDone={() => void changed()} />
                      <p className="mt-2 text-[13px] text-text-secondary">{t("createHint")}</p>
                    </div>
                  </div>
                )}
                <p className="border-t border-border-faint pt-4 text-text-secondary">
                  {t("lawyerHint")}{" "}
                  <Link href="/za-yuristi" className="mc-link" onClick={close}>{t("lawyerLink")}</Link>
                </p>
              </>
            ) : (
              <>
                <div className="space-y-1">
                  {view.id ? <p>{t("you", { id: view.name ? `${view.name} (${view.id})` : view.id })}</p> : null}
                  {view.lawyer ? (
                    <p>{t("lawyer", { id: view.lawyer })}</p>
                  ) : (
                    <p className="text-text-secondary">
                      {t("notLawyer")} <Link href="/za-yuristi" className="mc-link" onClick={close}>{t("lawyerLink")}</Link>
                    </p>
                  )}
                </div>

                {view.id ? (
                  <section aria-label={t("passkeys", { count: view.passkeys.length })}>
                    <p className="text-text-secondary">{view.passkeys.length ? t("passkeys", { count: view.passkeys.length }) : t("noPasskey")}</p>
                    {view.passkeys.length ? (
                      <ul className="mt-2 space-y-1">
                        {view.passkeys.map((p) => (
                          <li key={p.id} className="flex items-center gap-3">
                            <span>{t("passkeyItem", { date: bgDate(p.created) })}</span>
                            <span className="font-mono text-[12px] text-text-tertiary">{p.id.slice(0, 8)}</span>
                            <button type="button" disabled={busy} onClick={() => void act({ op: "drop-passkey", id: p.id })} className="mc-link ml-auto text-[13px]">
                              {t("passkeyRemove")}
                            </button>
                          </li>
                        ))}
                      </ul>
                    ) : null}
                    <div className="mt-3">
                      <PasskeyButton kind="add" label={t("add")} onDone={() => void changed()} />
                    </div>
                  </section>
                ) : null}

                {view.forum ? (
                  <form
                    className="space-y-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      void act({ op: "name", name: String(new FormData(e.currentTarget).get("name") ?? "") });
                    }}
                  >
                    <label htmlFor="account-name" className="block font-medium">{t("nameTitle")}</label>
                    <div className="flex flex-wrap items-center gap-2">
                      <input id="account-name" name="name" defaultValue={view.name ?? ""} maxLength={40} className="h-9 min-w-0 flex-1 rounded-md border border-input bg-transparent px-3 text-[14px]" />
                      <button type="submit" disabled={busy} className="ui-btn ui-btn--secondary">{t("nameSave")}</button>
                    </div>
                    {view.name ? (
                      <button type="button" disabled={busy} onClick={() => void act({ op: "name", name: "" })} className="mc-link text-[13px]">{t("nameRemove")}</button>
                    ) : null}
                  </form>
                ) : null}

                <button type="button" disabled={busy} onClick={() => void act({ op: "sign-out" })} className="ui-btn ui-btn--secondary">
                  {t("signOut")}
                </button>

                {view.id ? (
                  <details className="border-t border-border pt-4">
                    <summary className="cursor-pointer text-text-secondary">{t("deleteTitle")}</summary>
                    <form
                      className="mt-3 space-y-3"
                      onSubmit={(e) => {
                        e.preventDefault();
                        void act({ op: "delete", confirm: true }, t("deleted"));
                      }}
                    >
                      <p className="text-[13px] text-text-secondary">{t("deleteLede")}</p>
                      <label className="flex items-center gap-2">
                        <input type="checkbox" name="confirm" required className="accent-[var(--ink)]" />
                        {t("deleteConfirm")}
                      </label>
                      <button type="submit" disabled={busy} className="ui-btn ui-btn--secondary">{t("delete")}</button>
                    </form>
                  </details>
                ) : null}
              </>
            )}
          </div>
        </dialog>
      ) : null}
    </>
  );
}
