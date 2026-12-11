// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Printer } from "lucide-react";

/** Opens the browser's print dialog (and „Save as PDF“); hidden in the printout itself. */
export function PrintButton({ label }: { label: string }) {
  return (
    <button
      type="button"
      onClick={() => window.print()}
      className="vx-clamp inline-flex h-10 items-center gap-2 border border-input px-4 text-[13px] font-medium hover:bg-surface-muted print:hidden"
    >
      <Printer className="size-4" aria-hidden="true" />
      {label}
    </button>
  );
}
