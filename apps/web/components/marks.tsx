// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Tier } from "@murtvi/schema";
import type { ReactNode } from "react";
import type { RefState } from "@/lib/legal/timeline";

const LABEL_CLASS = "inline-flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-[0.08em] text-text-secondary";

/** Tier by dot shape + mono label: proven = solid, probable = haloed, signal = ring. */
export function TierMark({ tier, label, className = "" }: { tier: Tier; label: ReactNode; className?: string }) {
  return (
    <span className={`${LABEL_CLASS} ${className}`} data-tier={tier}>
      <span className={`mc-dot mc-dot--${tier}`} aria-hidden="true" />
      {label}
    </span>
  );
}

/** Reference state: ok = small solid, defect = hollow centre, signal = ring. */
export function StateMark({ state, label, className = "" }: { state: RefState; label: ReactNode; className?: string }) {
  return (
    <span className={`${LABEL_CLASS} ${className}`} data-state={state}>
      <span className={`mc-dot mc-dot--${state}`} aria-hidden="true" />
      {label}
    </span>
  );
}

export function Eyebrow({ children, as: As = "p", className = "" }: { children: ReactNode; as?: "p" | "h2" | "h3" | "span"; className?: string }) {
  return <As className={`vx-eyebrow ${className}`}>{children}</As>;
}

/** Section heading with a mono eyebrow above sentence-case title. */
export function SectionTitle({ eyebrow, title, id }: { eyebrow?: ReactNode; title: ReactNode; id?: string }) {
  return (
    <div className="mb-4">
      {eyebrow ? <Eyebrow>{eyebrow}</Eyebrow> : null}
      <h2 id={id} className="mt-1 text-xl tracking-tight">
        {title}
      </h2>
    </div>
  );
}

export function Container({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`vx-wrap ${className}`}>{children}</div>;
}

/** JSON-LD script, with `<` escaped as the Next docs recommend. */
export function JsonLd({ data }: { data: unknown }) {
  return <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(data).replace(/</g, "\\u003c") }} />;
}
