// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType, ReactNode } from "react";
import type { FindingOpinions } from "@/lib/opinions";

export interface OpinionLabels {
  title: string;
  counts: string;
  none: string;
  give: string;
  note: string;
  method: string;
  issue: (n: number) => string;
  verdict: (v: "confirm" | "dispute" | "unclear") => string;
  role: (r: string) => string;
  conflict: string;
}

type LinkLike = ComponentType<{ href: string; className?: string; children: ReactNode }>;

const Anchor: LinkLike = ({ href, className, children }) => (
  <a href={href} className={className}>
    {children}
  </a>
);

/**
 * „Мнения на юристи“ on a finding: the open-form opinions as given, with counts and a link to
 * each public issue. Says plainly that opinions do not promote a finding. Pure; the page passes
 * the labels and its locale-aware Link.
 */
export function FindingOpinionsSection({
  data,
  labels,
  reviewHref,
  methodHref = "/metodologia",
  Link = Anchor,
}: {
  data: FindingOpinions;
  labels: OpinionLabels;
  reviewHref: string;
  methodHref?: string;
  Link?: LinkLike;
}) {
  const total = data.opinions.length;
  return (
    <section aria-labelledby="opinions" className="mt-12">
      <h2 id="opinions" className="text-xl tracking-tight">{labels.title}</h2>
      {total === 0 ? (
        <p className="mt-2 text-[14px] text-text-secondary">
          {labels.none} <Link href={reviewHref} className="mc-link">{labels.give}</Link>
        </p>
      ) : (
        <>
          <p className="mt-2 font-mono text-[13px] tabular">{labels.counts}</p>
          <ul className="mt-3 space-y-1 text-[14px]">
            {data.opinions.map((o) => (
              <li key={o.issue}>
                <a href={o.url} className="mc-link" rel="noopener">{labels.issue(o.issue)}</a>
                <span className="text-text-secondary">
                  {" "}· {labels.verdict(o.verdict)} · {labels.role(o.role)}
                  {o.conflict ? ` · ${labels.conflict}` : ""}
                </span>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-[14px]">
            <Link href={reviewHref} className="mc-link">{labels.give}</Link>
          </p>
        </>
      )}
      <p className="mt-3 max-w-3xl text-[13px] text-text-tertiary">
        {labels.note} <Link href={methodHref} className="mc-link">{labels.method}</Link>
      </p>
    </section>
  );
}
