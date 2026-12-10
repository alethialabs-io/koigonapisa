// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";

/** Copies `text` to the clipboard and announces the result. */
export function CopyButton({ text, label, done, failed }: { text: string; label: string; done: string; failed: string }) {
  const [state, setState] = useState<"idle" | "done" | "failed">("idle");
  const onClick = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setState("done");
    } catch {
      setState("failed");
    }
    window.setTimeout(() => setState("idle"), 2000);
  };
  return (
    <button
      type="button"
      onClick={onClick}
      className="vx-clamp inline-flex h-9 items-center gap-2 border border-input px-3.5 text-[13px] font-medium hover:bg-surface-muted"
    >
      {state === "done" ? <Check className="size-4" aria-hidden="true" /> : <Copy className="size-4" aria-hidden="true" />}
      <span>{label}</span>
      <span aria-live="polite" className="sr-only">
        {state === "done" ? done : state === "failed" ? failed : ""}
      </span>
      {state !== "idle" ? <span className="font-mono text-[11px] text-text-tertiary" aria-hidden="true">{state === "done" ? done : failed}</span> : null}
    </button>
  );
}
