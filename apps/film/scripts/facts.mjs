// Reads the film's facts from data/export at render time and writes them, with every on-screen
// string, to src/film.json; then writes the Bulgarian WebVTT track from the same strings and
// src/timeline.json. Nothing on screen is typed by hand except the fixed words in COPY below.
//
//   node scripts/facts.mjs [--vtt ../web/public/film/film.bg.vtt]
//
// Env: EXPORT_DIR (default ../../data/export), FILM_ADDRESS (default koigonapisa.bg).
// Fails if the chosen finding is gone or is no longer a proved dead reference to a repealed
// provision: the film must not outlive its example.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "..");
const EXPORT = resolve(root, process.env.EXPORT_DIR ?? "../../data/export");
const ADDRESS = process.env.FILM_ADDRESS ?? "koigonapisa.bg";

/** The example the film tells: an editorial choice, by finding id. Everything else is read. */
const ACT = "sk";
const FINDING = "sk-chl-130-al-5--r1";

const read = (p) => JSON.parse(readFileSync(join(EXPORT, p), "utf8"));
const fail = (msg) => {
  console.error(`facts: ${msg}`);
  process.exit(1);
};

/** 2023-12-22 → 22.12.2023, as the site's formatDate. */
const date = (iso) => iso.split("-").reverse().join(".");
/** 40582 → "40 582" with a no-break space, as the copy rules ask. */
const num = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
/** „ДВ, бр. 106 от 2023 г.“, as the site's formatDv. */
const dv = (d) => `ДВ, бр. ${d.number} от ${d.year} г.`;
/** The version of a unit in force on a day, by its span. */
const versionOn = (unit, day) =>
  unit.versions.find((v) => v.span.from <= day && (v.span.to === undefined || day < v.span.to));

const index = read("index.json");
const act = read(`acts/${ACT}.json`);
const asOf = index.asOf;

const finding = act.findings.find((f) => f.id === FINDING);
if (!finding) fail(`${FINDING} is not in acts/${ACT}.json any more; pick a new example`);
if (finding.kind !== "repealed") fail(`${FINDING} is now kind ${finding.kind}, not repealed`);
if (finding.tier === "signal") fail(`${FINDING} is only a signal now`);
if (!finding.proof?.theorem) fail(`${FINDING} has no machine-checked proof`);
const cause = finding.brokenSince?.cause;
if (cause?.type !== "repealed" || !cause.dv) fail(`${FINDING} has no repealing ДВ issue`);

const reference = act.references.find((r) => r.id === finding.reference);
const unit = (slug) => act.units.find((u) => u.slug === slug) ?? fail(`no unit ${slug}`);
const src = unit(finding.src.slug);
const tgt = unit(finding.tgt.slug);

// The citing text as it reads on the export's day, and the reference inside it.
const srcNow = versionOn(src, asOf) ?? fail(`${src.label} is not in force on ${asOf}`);
if (srcNow.status !== "live") fail(`${src.label} is ${srcNow.status} on ${asOf}`);
const quoteAt = srcNow.text.indexOf(reference.quote);
if (quoteAt < 0) fail(`quote „${reference.quote}“ not in the citing text`);

// The target: its last text before the repeal, and the repeal itself.
const broke = finding.brokenSince.date;
const tgtBefore = [...tgt.versions].reverse().find((v) => v.status === "live" && v.span.from < broke);
const tgtAfter = versionOn(tgt, asOf);
if (!tgtBefore?.text) fail(`no text of ${tgt.label} before ${broke}`);
if (tgtAfter?.status !== "repealed") fail(`${tgt.label} is ${tgtAfter?.status} on ${asOf}, not repealed`);
const anchor = finding.anchors.find((a) => a.source === "dv" && a.fact.startsWith(finding.tgt.label));
if (!anchor) fail(`no ДВ anchor for the repeal of ${tgt.label}`);

// The scale: the site's own headline (proven + probable), and the acts that have any.
const t = index.totals;
const dead = t.proven + t.probable;
// totals count the curated acts only (docs/SCALE.md); index.acts lists the automatic ones too.
const curation = (a) => a.curation ?? read(`acts/${a.slug}.json`).summary?.curation;
const actsWith = index.acts.filter((a) => curation(a) !== "automatic" && a.health.findings.proven + a.health.findings.probable > 0).length;
if (actsWith > t.acts) fail(`${actsWith} acts with problems, but only ${t.acts} acts in the totals`);

const article = (u) => u.label; // "чл. 130, ал. 5"
const deadWord = dead === 1 ? "неработеща препратка" : "неработещи препратки";
const actWord = t.acts === 1 ? "акт" : "акта";

/** Every on-screen string. Fixed words follow .claude/skills/bulgarian-copy/SKILL.md §4. */
const COPY = {
  open: { title: "Къде води законът?" },
  citing: {
    label: `${act.summary.title} · ${article(src)}`,
    before: srcNow.text.slice(0, quoteAt),
    quote: reference.quote,
    after: srcNow.text.slice(quoteAt + reference.quote.length),
    since: `в сила от ${date(srcNow.span.from)}`,
  },
  follow: {
    label: `${act.summary.title} · ${article(tgt)}`,
    text: tgtBefore.text,
    since: `в сила от ${date(tgtBefore.span.from)}`,
  },
  gazette: {
    label: "Държавен вестник",
    issue: dv(cause.dv),
    date: date(cause.dv.date),
    quote: `„${anchor.quote}“`,
    by: cause.by?.label?.replace(/\s*\(ДВ.*\)$/, "") ?? "",
    stamp: `отменена от ${date(broke)}`,
  },
  deadEnd: {
    title: "Неработеща препратка.",
    kind: "Сочи към отменена разпоредба.",
    path: `${finding.src.label} → ${finding.tgt.label}`,
    still: `${article(src)} е в сила към ${date(asOf)}`,
    proof: "машинно проверено",
  },
  scale: {
    figure: num(dead),
    figureLabel: deadWord,
    acts: actsWith === t.acts ? `в ${num(t.acts)} ${actWord}` : `в ${num(actsWith)} от ${num(t.acts)} ${actWord}`,
    // totals.references counts every extracted reference, not only the machine-checked ones,
    // so no "проверени" here.
    checked: `${num(t.references)} препратки · данни към ${date(asOf)}`,
  },
  close: { cta: "Проверете всяка препратка.", address: ADDRESS },
};

const film = {
  asOf,
  generatedAt: index.generatedAt,
  finding: FINDING,
  numbers: { dead, actsWith, acts: t.acts, references: t.references },
  acts: index.acts.map((a) => ({ short: a.short, dead: a.health.findings.proven + a.health.findings.probable })),
  copy: COPY,
};
mkdirSync(join(root, "src"), { recursive: true });
writeFileSync(join(root, "src/film.json"), JSON.stringify(film, null, 2) + "\n");
console.log(`facts: ${FINDING}, ${dead} dead in ${actsWith}/${t.acts} acts, as of ${asOf} → src/film.json`);

// WebVTT: one cue per beat, the beat's on-screen text in reading order.
const timeline = JSON.parse(readFileSync(join(root, "src/timeline.json"), "utf8"));
const cap = (s) => s[0].toUpperCase() + s.slice(1);
const cues = {
  open: [COPY.open.title],
  citing: [COPY.citing.label, `„${srcNow.text}“`, `${cap(COPY.citing.since)}.`],
  follow: [`Препратката води към ${article(tgt)}:`, `„${tgtBefore.text}“`],
  gazette: [`${COPY.gazette.issue}, ${COPY.gazette.date}: ${COPY.gazette.quote}`, `${cap(article(tgt))} е ${COPY.gazette.stamp}.`],
  deadEnd: [COPY.deadEnd.title, COPY.deadEnd.kind, COPY.deadEnd.path, `${cap(COPY.deadEnd.still)}.`, `${cap(COPY.deadEnd.proof)}.`],
  scale: [`${COPY.scale.figure} ${COPY.scale.figureLabel} ${COPY.scale.acts}.`, COPY.scale.checked],
  close: [COPY.close.cta, COPY.close.address],
};
const stamp = (sec) => {
  const ms = Math.round(sec * 1000);
  const p = (n, w = 2) => String(n).padStart(w, "0");
  return `${p(Math.floor(ms / 3600000))}:${p(Math.floor(ms / 60000) % 60)}:${p(Math.floor(ms / 1000) % 60)}.${p(ms % 1000, 3)}`;
};
const vttAt = process.argv.indexOf("--vtt");
if (vttAt > 0) {
  let at = 0;
  const lines = ["WEBVTT", ""];
  for (const b of timeline.beats) {
    const text = cues[b.id] ?? fail(`no cue for beat ${b.id}`);
    lines.push(`${stamp(at)} --> ${stamp(at + b.seconds)}`, ...text.map((l) => l.replace(/ /g, " ")), "");
    at += b.seconds;
  }
  const out = resolve(process.cwd(), process.argv[vttAt + 1]);
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, lines.join("\n"));
  console.log(`facts: captions → ${out}`);
}
