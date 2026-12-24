// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: Apache-2.0

/**
 * Zod mirror of `murtvi.schema.json`, the export contract between pipeline, kernel and web.
 * The JSON Schema is the source of truth; this file must stay structurally identical to it
 * (every object is `.strict()` because every JSON Schema object sets
 * `additionalProperties: false`). `apps/web/tests/schema.test.ts` validates the demo data
 * against both, so a drift between the two surfaces as a test failure.
 */

import { z } from "zod";

/**
 * Module specifier of the JSON Schema file (exported by this package's `exports` map), e.g.
 * `createRequire(import.meta.url).resolve(JSON_SCHEMA_PATH)` or a JSON import. A specifier rather
 * than a `new URL(…, import.meta.url)` so bundlers never try to emit the file as an asset.
 */
export const JSON_SCHEMA_PATH = "@murtvi/schema/murtvi.schema.json";
export const JSON_SCHEMA_ID =
  "https://github.com/alethialabs-io/koigonapisa/packages/schema/murtvi.schema.json";

export const DateStr = z.string().regex(/^\d{4}-\d{2}-\d{2}$/);
export const Sha256 = z.string().regex(/^[0-9a-f]{64}$/);
export const ActSlug = z.string().regex(/^[a-z0-9][a-z0-9-]*$/);

export const ActKind = z.enum([
  "konstitutsiya", "kodeks", "zakon", "zid", "pravilnik", "naredba", "postanovlenie", "reshenie-ks", "other",
]);
export const Zone = z.enum(["dr", "pr", "zr", "pzr", "pdr", "dzr"]);

export const Segment = z
  .object({
    t: z.enum(["part", "division", "chapter", "section", "art", "para", "item", "letter", "sec", "annex", "row", "col"]),
    n: z.number().int().min(0),
    s: z.number().int().min(0).optional(),
    zone: Zone.optional(),
    /** Superscript on a stacked suffix: чл. 143я¹ = {t:"art", n:143, s:30, sup:1}. */
    sup: z.number().int().min(0).optional(),
  })
  .strict();

export const UnitRef = z
  .object({ act: ActSlug, path: z.array(Segment), label: z.string(), slug: z.string() })
  .strict();

export const DvIssue = z
  .object({ year: z.number().int(), number: z.number().int(), date: DateStr, idObj: z.number().int().optional() })
  .strict();

export const Interval = z.object({ from: DateStr, to: DateStr.optional() }).strict();

export const Cause = z
  .object({
    type: z.enum(["enacted", "amended", "inserted", "renumbered", "repealed", "ks-voided", "lapsed", "seed"]),
    dv: DvIssue.optional(),
    by: UnitRef.optional(),
    ruling: z.string().optional(),
    from: z.array(Segment).optional(),
  })
  .strict();

export const VersionStatus = z.enum(["live", "repealed", "voided", "pending"]);

export const Version = z
  .object({
    span: Interval,
    published: DateStr.optional(),
    status: VersionStatus,
    cause: Cause,
    text: z.string().optional(),
    textSha256: Sha256.optional(),
    /** "ai": applied from a model's proposal the deterministic gate accepted (docs/AI-STEPS.md). */
    consolidation: z.enum(["verbatim", "derived", "partial", "ai"]).optional(),
    /** Content identity across renumbering; renumbering moves the lineage to the new path. */
    lineage: z.number().int().min(0).optional(),
  })
  .strict();

export const Unit = z
  .object({
    slug: z.string(),
    path: z.array(Segment),
    label: z.string(),
    heading: z.string().optional(),
    parent: z.string().optional(),
    versions: z.array(Version),
    /** A second unit under the same number while a numbering clash in ДВ lasts. */
    parallel: z.array(Version).optional(),
  })
  .strict();

export const Anchor = z
  .object({
    source: z.enum(["dv", "parliament", "constcourt", "derived"]),
    url: z.string(),
    sha256: Sha256.optional(),
    start: z.number().int().optional(),
    end: z.number().int().optional(),
    quote: z.string().optional(),
    fact: z.string().optional(),
  })
  .strict();

export const ReferenceKind = z.enum(["explicit", "self", "definition", "delegation", "deadline"]);

/**
 * What the Lean kernel established about a reference's verdict on the export's day (asOf).
 * Checked: `theorem` states the verdicts of a list of references, this one at `index`, and
 * `verdict` is its entry. Out of scope: `scope` says why nothing judges it. In scope but not
 * checked: `unchecked` says why.
 */
export const RefKernel = z
  .object({
    theorem: z.string().optional(),
    index: z.number().int().min(0).optional(),
    verdict: z.string().regex(/^(ok|inactive|defect:[A-Za-z]+)$/).optional(),
    scope: z.enum(["outside", "act", "spent"]).optional(),
    unchecked: z.string().optional(),
  })
  .strict();

export const Reference = z
  .object({
    id: z.string(),
    src: UnitRef,
    tgt: UnitRef,
    kind: ReferenceKind,
    quote: z.string(),
    start: z.number().int().optional(),
    end: z.number().int().optional(),
    live: Interval,
    /** Lineage of the target when the citing words were enacted: what the legislator meant. */
    intended: z.number().int().min(0).optional(),
    /** The citing words stood, under an earlier number of the citing unit, from this day. */
    carriedFrom: DateStr.optional(),
    /** The cited unit, written with the citing words, enters into force on this day: the
     *  citation waits for it, and the kernel checks the reference from then. */
    waitsFrom: DateStr.optional(),
    kernel: RefKernel.optional(),
  })
  .strict();

export const DefectKind = z.enum([
  "dangling", "absent", "repealed", "act-repealed", "pending", "ks-voided", "ks-partial",
  "misdirected", "ambiguous", "orphan-delegation", "expired-deadline", "cycle",
]);
export const Tier = z.enum(["proven", "probable", "signal"]);
/** How a finding is known (Lexifina STANDARDS §3): "proved" by the kernel; the others reserved. */
export const Basis = z.enum(["proved", "mechanical", "reading"]);
/** Lexifina's reference fault kinds (STANDARDS §2), our kinds mapped onto them. */
export const LexifinaKind = z.enum(["danglingRef", "refToInactive", "wrongReference"]);
/** When the target broke, against the day the citing words were enacted (VLRS timing cases). */
export const TimingCase = z.enum(["ended-after-source", "born-broken", "before-coverage", "undetermined"]);
export const Timing = z.object({ case: TimingCase, enacted: DateStr.optional() }).strict();

export const Proof = z
  .object({
    module: z.string(),
    theorem: z.string(),
    statement: z.string(),
    source: z.string().optional(),
    axioms: z.array(z.string()).optional(),
    checked: z.string().optional(),
    leanVersion: z.string().optional(),
  })
  .strict();

/** A recorded check of a finding against the official ДВ text (docs/REVIEW-AI.md): "ai" never makes it „Потвърдено от юрист“. */
export const Review = z
  .object({
    by: z.enum(["ai"]),
    date: DateStr,
    verdict: z.enum(["holds", "false"]),
    reason: z.string().optional(),
  })
  .strict();

/** Lawyers' verdicts on the finding (docs/REVIEW-LAWYERS.md): "confirmed" on a kernel-checked finding is „Потвърдено от юрист“. */
export const LawyerReview = z
  .object({
    status: z.enum(["open", "confirmed", "contested", "disputed"]),
    confirm: z.number().int().min(0),
    dispute: z.number().int().min(0),
    unclear: z.number().int().min(0),
    reviewers: z.array(z.string()),
    names: z.array(z.string()).optional(),
    date: DateStr.optional(),
  })
  .strict();

export const Finding = z
  .object({
    id: z.string(),
    act: ActSlug,
    reference: z.string(),
    src: UnitRef,
    tgt: UnitRef,
    kind: DefectKind,
    tier: Tier,
    asOf: DateStr,
    brokenSince: z.object({ date: DateStr, cause: Cause.optional() }).strict().optional(),
    anchors: z.array(Anchor),
    proof: Proof.optional(),
    explanation: z.object({ bg: z.string(), en: z.string() }).strict(),
    timing: Timing.optional(),
    basis: Basis.optional(),
    lexifinaKind: LexifinaKind.optional(),
    /** A member inside a range (a Сигнал): the range's key, shared by its members. */
    range: z.string().optional(),
    review: Review.optional(),
    lawyers: LawyerReview.optional(),
  })
  .strict();

export const DeliberateRule = z.enum([
  "named-repealed", "transitional-after-break", "repealed-together", "recreated-together", "predecessor-act", "no-overlap", "range-gap", "deferred-together", "moved-within-range", "moved-together",
]);

/** A reference the rule judges defective that the legislator wrote or left on purpose: never a finding. */
export const Deliberate = z
  .object({
    reference: z.string(),
    src: UnitRef,
    tgt: UnitRef,
    quote: z.string(),
    kind: DefectKind,
    rule: DeliberateRule,
    brokenSince: DateStr.optional(),
    reason: z.object({ bg: z.string(), en: z.string() }).strict(),
  })
  .strict();

export const Health = z
  .object({
    score: z.number().min(0).max(100),
    references: z.number().int(),
    findings: z
      .object({ proven: z.number().int(), probable: z.number().int(), signal: z.number().int() })
      .strict(),
    labyrinth: z
      .object({ median: z.number().optional(), p90: z.number().optional(), maxDepth: z.number().int().optional() })
      .strict()
      .optional(),
  })
  .strict();

/** How many of the act's references the Lean kernel judged on asOf, and in which modules. */
export const ActKernel = z
  .object({
    asOf: DateStr,
    checked: z.number().int().min(0),
    ok: z.number().int().min(0),
    inactive: z.number().int().min(0),
    defect: z.number().int().min(0),
    outOfScope: z.number().int().min(0),
    unchecked: z.number().int().min(0),
    modules: z.array(z.string()),
    lemma: z.string(),
    leanVersion: z.string().optional(),
  })
  .strict();

/** Denominators: extracted = inScope + outside + wholeAct + spent; the kernel-checked count is kernel.checked. */
export const Coverage = z
  .object({
    extracted: z.number().int().min(0),
    inScope: z.number().int().min(0),
    outside: z.number().int().min(0),
    wholeAct: z.number().int().min(0),
    steps: z.number().int().min(0),
    failedSteps: z.number().int().min(0),
    failedAnnexSteps: z.number().int().min(0),
    signalRanges: z.number().int().min(0),
    deliberate: z.number().int().min(0),
    /** Of failedSteps, those a later step superseded (not counted toward the 10 % bar). */
    supersededSteps: z.number().int().min(0).optional(),
    /** Steps applied from a gated AI proposal (provenance "ai"; counted as applied). */
    aiSteps: z.number().int().min(0).optional(),
    /** References in a spent amending § (kept, never judged). */
    spent: z.number().int().min(0).optional(),
  })
  .strict();

export const ActSummary = z
  .object({
    slug: ActSlug,
    kind: ActKind,
    title: z.string(),
    titleEn: z.string().optional(),
    short: z.string(),
    promulgated: DvIssue.optional(),
    lastAmended: DvIssue,
    status: z.enum(["in-force", "repealed", "pending"]).optional(),
    consolidation: z.enum(["complete", "partial"]),
    /** Absent: curated. Automatic acts' findings are capped (docs/SCALE.md). */
    curation: z.enum(["curated", "automatic"]).optional(),
    /** An automatic act built without its promulgated text (before 1989): no verdict rests on it. */
    partial: z.boolean().optional(),
    health: Health,
    kernel: ActKernel.optional(),
    coverage: Coverage.optional(),
  })
  .strict();

export const TimelineEntry = z
  .object({ dv: DvIssue, change: z.string(), by: UnitRef.optional(), units: z.array(z.string()).optional() })
  .strict();

export const Act = z
  .object({
    summary: ActSummary,
    timeline: z.array(TimelineEntry),
    units: z.array(Unit),
    references: z.array(Reference),
    findings: z.array(Finding),
    deliberate: z.array(Deliberate).optional(),
    /** Findings a review found false against ДВ: never counted; kept for the engine's fixes. */
    rejected: z.array(Finding).optional(),
  })
  .strict();

export const EdgeStatus = z.enum(["ok", "defect", "signal"]);

export const Graph = z
  .object({
    nodes: z.array(
      z
        .object({
          id: z.string(),
          act: z.string(),
          label: z.string(),
          inDegree: z.number().int().optional(),
          depth: z.number().int().optional(),
        })
        .strict(),
    ),
    edges: z.array(
      z
        .object({
          source: z.string(),
          target: z.string(),
          status: EdgeStatus,
          finding: z.string().optional(),
          live: Interval.optional(),
        })
        .strict(),
    ),
  })
  .strict();

export const Totals = z
  .object({
    acts: z.number().int(),
    references: z.number().int(),
    proven: z.number().int(),
    probable: z.number().int(),
    signal: z.number().int(),
    extracted: z.number().int().min(0).optional(),
    inScope: z.number().int().min(0).optional(),
    checked: z.number().int().min(0).optional(),
    outside: z.number().int().min(0).optional(),
    wholeAct: z.number().int().min(0).optional(),
    steps: z.number().int().min(0).optional(),
    failedSteps: z.number().int().min(0).optional(),
    signalRanges: z.number().int().min(0).optional(),
    deliberate: z.number().int().min(0).optional(),
    spent: z.number().int().min(0).optional(),
  })
  .strict();

/** A law in force not built or not published (docs/SCALE.md). */
export const HeldBack = z
  .object({
    slug: ActSlug.optional(),
    title: z.string(),
    short: z.string(),
    reason: z.enum(["failed-steps", "no-html-base", "no-base", "build-error"]),
    steps: z.number().int().min(0).optional(),
    /** Steps that count toward the 10 % bar: not applied and not superseded. */
    failedSteps: z.number().int().min(0).optional(),
    supersededSteps: z.number().int().min(0).optional(),
    aiSteps: z.number().int().min(0).optional(),
    detail: z.string().optional(),
  })
  .strict();

export const Index = z
  .object({
    generatedAt: z.string(),
    asOf: DateStr,
    demo: z.boolean(),
    acts: z.array(ActSummary),
    /** Over the curated acts only (the headline counts). */
    totals: Totals,
    totalsAutomatic: Totals.optional(),
    heldBack: z.array(HeldBack).optional(),
    /** Slug before a rename → slug now; the site redirects the old URLs (308). */
    formerSlugs: z.record(z.string(), z.string()).optional(),
  })
  .strict();

/** The AI step applier's record on a step of `consolidation/<act>.json` (docs/AI-STEPS.md). */
export const AiStep = z
  .object({
    outcome: z.enum(["accepted", "refused", "declined", "pending"]),
    /** The step dossier's content hash: the key of its proposals in data/review/applier. */
    key: Sha256,
    author: z.string().optional(),
    model: z.string().optional(),
    date: DateStr.optional(),
    brief: z.string().optional(),
    gateVersion: z.string(),
    engineReason: z.string(),
    attempt: z.number().int().min(1).optional(),
    attempts: z.number().int().min(0).optional(),
    proposal: z
      .object({
        applicable: z.boolean(),
        edits: z.array(z.object({ unit: z.string(), old: z.string(), new: z.string() }).strict()),
        note: z.string(),
      })
      .strict()
      .optional(),
    gate: z
      .object({
        version: z.string(),
        ok: z.boolean(),
        checks: z.array(z.object({ name: z.string(), ok: z.boolean(), detail: z.string().optional() }).strict()),
      })
      .strict()
      .optional(),
  })
  .strict();

/** A failed step a later step that applied replaced or repealed whole: visible, not counted toward the 10 % bar. */
export const SupersededBy = z
  .object({
    by: z.string(),
    source: z.string(),
    dv: z.string(),
    inForce: DateStr,
    unit: z.string(),
    kind: z.enum(["replace", "repeal"]),
  })
  .strict();

/** One step of `consolidation/<act>.json`. */
export const StepLogEntry = z
  .object({
    scope: z.enum(["body", "annex"]),
    source: z.string(),
    dv: z.string(),
    url: z.string(),
    instruction: z.string(),
    inForce: DateStr,
    inForceRule: z.string(),
    op: z.record(z.string(), z.unknown()),
    ok: z.boolean(),
    reason: z.string().nullable(),
    touched: z.array(z.string()),
    warnings: z.array(z.string()),
    /** Provenance: applied from a gated AI proposal (absent: the engine's own rules). */
    by: z.literal("ai").optional(),
    ai: AiStep.optional(),
    superseded: SupersededBy.optional(),
  })
  .strict();

export type AiStep = z.infer<typeof AiStep>;
export type SupersededBy = z.infer<typeof SupersededBy>;
export type StepLogEntry = z.infer<typeof StepLogEntry>;
export type Segment = z.infer<typeof Segment>;
export type UnitRef = z.infer<typeof UnitRef>;
export type DvIssue = z.infer<typeof DvIssue>;
export type Interval = z.infer<typeof Interval>;
export type Cause = z.infer<typeof Cause>;
export type Version = z.infer<typeof Version>;
export type VersionStatus = z.infer<typeof VersionStatus>;
export type Unit = z.infer<typeof Unit>;
export type Anchor = z.infer<typeof Anchor>;
export type ReferenceKind = z.infer<typeof ReferenceKind>;
export type RefKernel = z.infer<typeof RefKernel>;
export type Reference = z.infer<typeof Reference>;
export type DefectKind = z.infer<typeof DefectKind>;
export type Tier = z.infer<typeof Tier>;
export type Proof = z.infer<typeof Proof>;
export type Finding = z.infer<typeof Finding>;
export type Basis = z.infer<typeof Basis>;
export type LexifinaKind = z.infer<typeof LexifinaKind>;
export type TimingCase = z.infer<typeof TimingCase>;
export type Timing = z.infer<typeof Timing>;
export type DeliberateRule = z.infer<typeof DeliberateRule>;
export type Deliberate = z.infer<typeof Deliberate>;
export type Review = z.infer<typeof Review>;
export type LawyerReview = z.infer<typeof LawyerReview>;
export type Coverage = z.infer<typeof Coverage>;
export type Health = z.infer<typeof Health>;
export type ActKernel = z.infer<typeof ActKernel>;
export type ActSummary = z.infer<typeof ActSummary>;
export type TimelineEntry = z.infer<typeof TimelineEntry>;
export type Act = z.infer<typeof Act>;
export type EdgeStatus = z.infer<typeof EdgeStatus>;
export type Graph = z.infer<typeof Graph>;
export type Index = z.infer<typeof Index>;
export type Totals = z.infer<typeof Totals>;
export type HeldBack = z.infer<typeof HeldBack>;
