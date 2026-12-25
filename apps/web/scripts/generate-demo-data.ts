// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Writes the synthetic demo dataset to data/demo/export/. Every act, provision, ДВ issue,
 * ruling and finding below is INVENTED: no real Bulgarian act is named and no claim is made
 * about real law. Index.demo is true, so the UI shows the demo banner.
 *
 *   node apps/web/scripts/generate-demo-data.ts
 *
 * Runs under Node's built-in type stripping (Node >= 23.6). Output is deterministic.
 */

import { createHash } from "node:crypto";
import { mkdirSync, writeFileSync, rmSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { pathLabel, pathSlug, type Seg } from "../lib/legal/path.ts";

const here = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(here, "../../../data/demo/export");
const AS_OF = "2026-12-01";
const GENERATED_AT = "2026-12-01T06:00:00Z";
const DEMO_URL = (tag: string) => `https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat=DEMO-${tag}`;

// ---------------------------------------------------------------------------------------------
// Fictional ДВ issues
// ---------------------------------------------------------------------------------------------
type Dv = { year: number; number: number; date: string };
const DV = {
  zvo: { year: 2015, number: 5, date: "2015-01-16" },
  zpp: { year: 2019, number: 12, date: "2019-02-08" },
  kdp: { year: 2020, number: 55, date: "2020-07-03" },
  ppzpp: { year: 2020, number: 71, date: "2020-09-11" },
  zid22: { year: 2022, number: 18, date: "2022-03-04" },
  zid23: { year: 2023, number: 64, date: "2023-08-04" },
  ks24: { year: 2024, number: 9, date: "2024-01-30" },
  kdp24: { year: 2024, number: 40, date: "2024-05-10" },
  zid25: { year: 2025, number: 101, date: "2025-12-02" },
  kdp26: { year: 2026, number: 22, date: "2026-03-13" },
} satisfies Record<string, Dv>;

/** In force three days after promulgation (the default the demo models). */
function plus3(date: string): string {
  const d = new Date(`${date}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + 3);
  return d.toISOString().slice(0, 10);
}

const KS_RULING = "Решение № 3 от 18.01.2024 г. по к.д. № 7/2023 г. (измислено)";

// ---------------------------------------------------------------------------------------------
// Acts
// ---------------------------------------------------------------------------------------------
const ACTS = {
  zpp: { short: "ЗПП", kind: "zakon", title: "Закон за примерните препратки", titleEn: "Sample References Act" },
  kdp: { short: "КДП", kind: "kodeks", title: "Кодекс за демонстрационните процедури", titleEn: "Demonstration Procedures Code" },
  ppzpp: {
    short: "ППЗПП",
    kind: "pravilnik",
    title: "Правилник за прилагане на Закона за примерните препратки",
    titleEn: "Regulation implementing the Sample References Act",
  },
  zvo: { short: "ЗВО", kind: "zakon", title: "Закон за временните образци", titleEn: "Temporary Templates Act" },
} as const;
type ActKey = keyof typeof ACTS;

const art = (n: number, s = 0): Seg => (s ? { t: "art", n, s } : { t: "art", n });
const para = (n: number): Seg => ({ t: "para", n });
const sec = (n: number, zone: Seg["zone"]): Seg => ({ t: "sec", n, zone });
const chapter = (n: number): Seg => ({ t: "chapter", n });

function unitRef(act: string, segs: Seg[], short?: string) {
  const s = short ?? (ACTS as Record<string, { short: string }>)[act]?.short ?? act.toUpperCase();
  return { act, path: segs, label: pathLabel(segs, s), slug: pathSlug(segs) };
}

/** A § of an (unpublished in this dataset) amending act. */
function zidRef(slug: string, n: number, label: string) {
  return { act: slug, path: [sec(n, "pzr")], label, slug: pathSlug([sec(n, "pzr")]) };
}

const sha = (s: string) => createHash("sha256").update(s, "utf8").digest("hex");

type VersionIn = {
  from: string;
  to?: string;
  published?: string;
  status: "live" | "repealed" | "voided" | "pending";
  cause: Record<string, unknown>;
  text?: string;
  consolidation?: "verbatim" | "derived" | "partial";
};

function version(v: VersionIn) {
  return {
    span: v.to ? { from: v.from, to: v.to } : { from: v.from },
    ...(v.published ? { published: v.published } : {}),
    status: v.status,
    cause: v.cause,
    ...(v.text !== undefined ? { text: v.text, textSha256: sha(v.text) } : {}),
    consolidation: v.consolidation ?? "derived",
  };
}

function unit(act: ActKey, segs: Seg[], versions: ReturnType<typeof version>[], opts: { heading?: string; parent?: string } = {}) {
  return {
    slug: pathSlug(segs),
    path: segs,
    label: pathLabel(segs),
    ...(opts.heading ? { heading: opts.heading } : {}),
    ...(opts.parent ? { parent: opts.parent } : {}),
    versions,
  };
}

const enacted = (dv: Dv) => ({ type: "enacted", dv });

// ---------------------------------------------------------------------------------------------
// ЗПП — Закон за примерните препратки
// ---------------------------------------------------------------------------------------------
const zppIn = plus3(DV.zpp.date); // 2019-02-11
const zid22In = plus3(DV.zid22.date); // 2022-03-07
const zid23In = plus3(DV.zid23.date); // 2023-08-07
const zid25Pub = plus3(DV.zid25.date); // 2025-12-05
const ksIn = plus3(DV.ks24.date); // 2024-02-02
const kdpIn = plus3(DV.kdp.date); // 2020-07-06
const kdp24In = plus3(DV.kdp24.date); // 2024-05-13
const kdp26In = plus3(DV.kdp26.date); // 2026-03-16
const ppIn = plus3(DV.ppzpp.date); // 2020-09-14
const zvoIn = plus3(DV.zvo.date);
const PENDING_IN_FORCE = "2027-01-01";

const ZID22 = zidRef("zid-zpp-2022-18", 2, "§ 2 от ЗИД на ЗПП (ДВ, бр. 18 от 2022 г.)");
const ZID23a = zidRef("zid-zpp-2023-64", 3, "§ 3 от ЗИД на ЗПП (ДВ, бр. 64 от 2023 г.)");
const ZID23b = zidRef("zid-zpp-2023-64", 5, "§ 5 от ЗИД на ЗПП (ДВ, бр. 64 от 2023 г.)");
const ZID25 = zidRef("zid-zpp-2025-101", 4, "§ 4 от ЗИД на ЗПП (ДВ, бр. 101 от 2025 г.)");
const ZID24 = zidRef("zid-kdp-2024-40", 2, "§ 2 от ЗИД на КДП (ДВ, бр. 40 от 2024 г.)");
const ZID26 = zidRef("zid-kdp-2026-22", 1, "§ 1 от ЗИД на КДП (ДВ, бр. 22 от 2026 г.)");

const zppUnits = [
  unit("zpp", [chapter(1)], [version({ from: zppIn, published: DV.zpp.date, status: "live", cause: enacted(DV.zpp) })], {
    heading: "Общи положения",
  }),
  unit(
    "zpp",
    [art(1)],
    [
      version({
        from: zppIn,
        published: DV.zpp.date,
        status: "live",
        cause: enacted(DV.zpp),
        text: "(1) Този закон урежда реда за създаване на примерни препратки между нормативни актове. (2) Законът е измислен и служи единствено за демонстрация.",
      }),
    ],
    { parent: "glava-1" },
  ),
  unit(
    "zpp",
    [art(2)],
    [
      version({
        from: zppIn,
        published: DV.zpp.date,
        status: "live",
        cause: enacted(DV.zpp),
        text: "Понятието „примерна препратка“ се тълкува по смисъла на § 1 от допълнителната разпоредба.",
      }),
    ],
    { parent: "glava-1" },
  ),
  unit(
    "zpp",
    [art(3)],
    [
      version({
        from: zppIn,
        published: DV.zpp.date,
        status: "live",
        cause: enacted(DV.zpp),
        text: "Лицата по чл. 5, ал. 1 водят регистър на създадените от тях препратки.",
      }),
    ],
    { parent: "glava-1" },
  ),
  unit(
    "zpp",
    [art(5)],
    [version({ from: zppIn, published: DV.zpp.date, status: "live", cause: enacted(DV.zpp), text: "" })],
    { parent: "glava-1" },
  ),
  unit(
    "zpp",
    [art(5), para(1)],
    [
      version({
        from: zppIn,
        to: zid23In,
        published: DV.zpp.date,
        status: "live",
        cause: enacted(DV.zpp),
        text: "(1) Препратки създават органите, които издават нормативни актове.",
      }),
      version({
        from: zid23In,
        published: DV.zid23.date,
        status: "live",
        cause: { type: "inserted", dv: DV.zid23, by: ZID23a },
        text: "(1) Препратките се публикуват в единен електронен регистър.",
      }),
    ],
    { parent: "chl-5" },
  ),
  unit(
    "zpp",
    [art(5), para(2)],
    [
      version({
        from: zid23In,
        published: DV.zid23.date,
        status: "live",
        cause: { type: "renumbered", dv: DV.zid23, by: ZID23a, from: [art(5), para(1)] },
        text: "(2) Препратки създават органите, които издават нормативни актове.",
      }),
    ],
    { parent: "chl-5" },
  ),
  unit("zpp", [chapter(2)], [version({ from: zppIn, published: DV.zpp.date, status: "live", cause: enacted(DV.zpp) })], {
    heading: "Срокове и правилници",
  }),
  unit(
    "zpp",
    [art(7)],
    [
      version({
        from: zppIn,
        to: zid22In,
        published: DV.zpp.date,
        status: "live",
        cause: enacted(DV.zpp),
        text: "Препратка, която не води до действаща разпоредба, се отстранява в 30-дневен срок.",
      }),
      version({
        from: zid22In,
        published: DV.zid22.date,
        status: "repealed",
        cause: { type: "repealed", dv: DV.zid22, by: ZID22 },
        text: "(Отм. – ДВ, бр. 18 от 2022 г.)",
      }),
    ],
    { parent: "glava-2" },
  ),
  unit(
    "zpp",
    [art(9)],
    [
      version({
        from: zppIn,
        published: DV.zpp.date,
        status: "live",
        cause: enacted(DV.zpp),
        text: "Срокът по чл. 7 се удължава с 14 дни, когато препратката води към друг акт.",
      }),
    ],
    { parent: "glava-2" },
  ),
  unit(
    "zpp",
    [art(12)],
    [
      version({
        from: zppIn,
        to: zid23In,
        published: DV.zpp.date,
        status: "live",
        cause: enacted(DV.zpp),
        text: "Министърът на примерите издава правилник за прилагане на закона.",
      }),
      version({
        from: zid23In,
        published: DV.zid23.date,
        status: "repealed",
        cause: { type: "repealed", dv: DV.zid23, by: ZID23b },
        text: "(Отм. – ДВ, бр. 64 от 2023 г.)",
      }),
    ],
    { parent: "glava-2" },
  ),
  unit(
    "zpp",
    [art(15, 1)],
    [
      version({
        from: zid25Pub,
        to: PENDING_IN_FORCE,
        published: DV.zid25.date,
        status: "pending",
        cause: { type: "inserted", dv: DV.zid25, by: ZID25 },
        text: "(Нов – ДВ, бр. 101 от 2025 г., в сила от 01.01.2027 г.) Регистърът по чл. 5 се води и на хартиен носител, освен ако в Кодекса за демонстрационните процедури е предвидено друго.",
      }),
      version({
        from: PENDING_IN_FORCE,
        published: DV.zid25.date,
        status: "live",
        cause: { type: "inserted", dv: DV.zid25, by: ZID25 },
        text: "(Нов – ДВ, бр. 101 от 2025 г., в сила от 01.01.2027 г.) Регистърът по чл. 5 се води и на хартиен носител, освен ако в Кодекса за демонстрационните процедури е предвидено друго.",
      }),
    ],
    { parent: "glava-2" },
  ),
  unit(
    "zpp",
    [sec(1, "dr")],
    [
      version({
        from: zppIn,
        published: DV.zpp.date,
        status: "live",
        cause: enacted(DV.zpp),
        text: "§ 1. По смисъла на този закон „примерна препратка“ е изричното посочване на разпоредба от измислен нормативен акт.",
      }),
    ],
    { heading: "Допълнителна разпоредба" },
  ),
];

// ---------------------------------------------------------------------------------------------
// КДП — Кодекс за демонстрационните процедури
// ---------------------------------------------------------------------------------------------
const kdpUnits = [
  unit("kdp", [chapter(1)], [version({ from: kdpIn, published: DV.kdp.date, status: "live", cause: enacted(DV.kdp) })], {
    heading: "Общи правила",
  }),
  unit(
    "kdp",
    [art(1)],
    [
      version({
        from: kdpIn,
        published: DV.kdp.date,
        status: "live",
        cause: enacted(DV.kdp),
        text: "Този кодекс урежда демонстрационните процедури. Всички негови разпоредби са измислени.",
      }),
    ],
    { parent: "glava-1" },
  ),
  unit(
    "kdp",
    [art(10)],
    [
      version({
        from: kdpIn,
        published: DV.kdp.date,
        status: "live",
        cause: enacted(DV.kdp),
        text: "(1) Процедурата започва по искане на заинтересованото лице. (2) Когато се прилага чл. 7 от Закона за примерните препратки, процедурата се спира.",
      }),
    ],
    { parent: "glava-1" },
  ),
  unit(
    "kdp",
    [art(14)],
    [
      version({
        from: kdpIn,
        published: DV.kdp.date,
        status: "live",
        cause: enacted(DV.kdp),
        text: "Жалбата се подава в срока по чл. 40 от ЗПП.",
      }),
    ],
    { parent: "glava-1" },
  ),
  unit("kdp", [chapter(2)], [version({ from: kdpIn, published: DV.kdp.date, status: "live", cause: enacted(DV.kdp) })], {
    heading: "Производство",
  }),
  unit(
    "kdp",
    [art(21)],
    [
      version({
        from: kdpIn,
        to: ksIn,
        published: DV.kdp.date,
        status: "live",
        cause: enacted(DV.kdp),
        text: "Решението по процедурата не подлежи на обжалване.",
      }),
      version({
        from: ksIn,
        published: DV.ks24.date,
        status: "voided",
        cause: { type: "ks-voided", dv: DV.ks24, ruling: KS_RULING },
        text: "(Обявен за противоконституционен – ДВ, бр. 9 от 2024 г.)",
      }),
    ],
    { parent: "glava-2" },
  ),
  unit(
    "kdp",
    [art(22)],
    [
      version({
        from: kdpIn,
        to: ksIn,
        published: DV.kdp.date,
        status: "live",
        cause: enacted(DV.kdp),
        text: "Документите се подават лично и в електронна форма в 7-дневен срок.",
      }),
      version({
        from: ksIn,
        published: DV.ks24.date,
        status: "live",
        cause: { type: "ks-voided", dv: DV.ks24, ruling: `${KS_RULING} — думите „и в електронна форма“` },
        text: "Документите се подават лично в 7-дневен срок.",
      }),
    ],
    { parent: "glava-2" },
  ),
  unit(
    "kdp",
    [art(25)],
    [
      version({
        from: kdpIn,
        published: DV.kdp.date,
        status: "live",
        cause: enacted(DV.kdp),
        text: "Разпоредбата на чл. 21 се прилага съответно и за определенията.",
      }),
    ],
    { parent: "glava-2" },
  ),
  unit("kdp", [art(26)], [version({ from: kdpIn, published: DV.kdp.date, status: "live", cause: enacted(DV.kdp), text: "" })], {
    parent: "glava-2",
  }),
  unit(
    "kdp",
    [art(26), para(1)],
    [version({ from: kdpIn, published: DV.kdp.date, status: "live", cause: enacted(DV.kdp), text: "(1) Заявлението се подава до администратора на регистъра." })],
    { parent: "chl-26" },
  ),
  unit(
    "kdp",
    [art(26), para(2)],
    [version({ from: kdpIn, published: DV.kdp.date, status: "live", cause: enacted(DV.kdp), text: "(2) Администраторът проверява заявлението в 3-дневен срок." })],
    { parent: "chl-26" },
  ),
  unit(
    "kdp",
    [art(26), para(3)],
    [
      version({
        from: kdpIn,
        to: kdp24In,
        published: DV.kdp.date,
        status: "live",
        cause: enacted(DV.kdp),
        text: "(3) При непълноти заявителят се уведомява и му се дава срок за отстраняването им.",
      }),
      version({
        from: kdp24In,
        published: DV.kdp24.date,
        status: "live",
        cause: { type: "inserted", dv: DV.kdp24, by: ZID24 },
        text: "(3) (Нова – ДВ, бр. 40 от 2024 г.) Заявлението може да се подаде и чрез портала за електронни услуги.",
      }),
    ],
    { parent: "chl-26" },
  ),
  unit(
    "kdp",
    [art(26), para(4)],
    [
      version({
        from: kdp24In,
        published: DV.kdp24.date,
        status: "live",
        cause: { type: "renumbered", dv: DV.kdp24, by: ZID24, from: [art(26), para(3)] },
        text: "(4) (Предишна ал. 3 – ДВ, бр. 40 от 2024 г.) При непълноти заявителят се уведомява и му се дава срок за отстраняването им.",
      }),
    ],
    { parent: "chl-26" },
  ),
  unit(
    "kdp",
    [art(27)],
    [
      version({
        from: kdpIn,
        published: DV.kdp.date,
        status: "live",
        cause: enacted(DV.kdp),
        text: "Срокът за отстраняване на непълнотите по чл. 26, ал. 3 е 7 дни.",
      }),
    ],
    { parent: "glava-2" },
  ),
  unit(
    "kdp",
    [art(30)],
    [
      version({
        from: kdpIn,
        to: kdp26In,
        published: DV.kdp.date,
        status: "live",
        cause: enacted(DV.kdp),
        text: "Регистърът се води по реда на чл. 3 от ЗПП.",
      }),
      version({
        from: kdp26In,
        published: DV.kdp26.date,
        status: "live",
        cause: { type: "amended", dv: DV.kdp26, by: ZID26 },
        text: "Регистърът се води по реда на чл. 15а от ЗПП.",
      }),
    ],
    { parent: "glava-2" },
  ),
  unit(
    "kdp",
    [art(33)],
    [
      version({
        from: kdpIn,
        published: DV.kdp.date,
        status: "live",
        cause: enacted(DV.kdp),
        text: "До приемането на нови образци се прилагат образците по чл. 2 от Закона за временните образци.",
      }),
    ],
    { parent: "glava-2" },
  ),
  unit(
    "kdp",
    [art(40)],
    [
      version({
        from: kdpIn,
        published: DV.kdp.date,
        status: "live",
        cause: enacted(DV.kdp),
        text: "Възраженията се разглеждат по реда на чл. 41.",
      }),
    ],
    { parent: "glava-2" },
  ),
  unit(
    "kdp",
    [art(41)],
    [
      version({
        from: kdpIn,
        published: DV.kdp.date,
        status: "live",
        cause: enacted(DV.kdp),
        text: "Производството по възраженията протича по реда на чл. 40.",
      }),
    ],
    { parent: "glava-2" },
  ),
  unit(
    "kdp",
    [sec(3, "pzr")],
    [
      version({
        from: kdp24In,
        published: DV.kdp24.date,
        status: "live",
        cause: { type: "inserted", dv: DV.kdp24 },
        text: "§ 3. Законът за временните образци (ДВ, бр. 5 от 2015 г.) се отменя.",
      }),
    ],
    { heading: "Преходни и заключителни разпоредби" },
  ),
];

// ---------------------------------------------------------------------------------------------
// ППЗПП
// ---------------------------------------------------------------------------------------------
const ppUnits = [
  unit("ppzpp", [art(1)], [
    version({
      from: ppIn,
      published: DV.ppzpp.date,
      status: "live",
      cause: enacted(DV.ppzpp),
      text: "С този правилник се уреждат условията по чл. 12 от Закона за примерните препратки.",
    }),
  ]),
  unit("ppzpp", [art(2)], [
    version({
      from: ppIn,
      published: DV.ppzpp.date,
      status: "live",
      cause: enacted(DV.ppzpp),
      text: "Удълженият срок по чл. 9 от закона се отбелязва в регистъра.",
    }),
  ]),
  unit("ppzpp", [art(3)], [
    version({
      from: ppIn,
      published: DV.ppzpp.date,
      status: "live",
      cause: enacted(DV.ppzpp),
      text: "Препратките се описват по смисъла на § 1 от допълнителната разпоредба на закона.",
    }),
  ]),
  unit("ppzpp", [art(4)], [
    version({
      from: ppIn,
      published: DV.ppzpp.date,
      status: "live",
      cause: enacted(DV.ppzpp),
      text: "Документите по чл. 22 от Кодекса за демонстрационните процедури се подават и в електронна форма чрез регистъра.",
    }),
  ]),
];

// ---------------------------------------------------------------------------------------------
// ЗВО — repealed whole act
// ---------------------------------------------------------------------------------------------
const ZVO_REPEAL = { type: "repealed", dv: DV.kdp24, by: unitRef("kdp", [sec(3, "pzr")]) };
const zvoUnits = [
  unit("zvo", [art(1)], [
    version({ from: zvoIn, to: kdp24In, published: DV.zvo.date, status: "live", cause: enacted(DV.zvo), text: "Този закон въвежда временни образци за демонстрационни документи." }),
    version({ from: kdp24In, published: DV.kdp24.date, status: "repealed", cause: ZVO_REPEAL, text: "(Отм. – ДВ, бр. 40 от 2024 г.)" }),
  ]),
  unit("zvo", [art(2)], [
    version({ from: zvoIn, to: kdp24In, published: DV.zvo.date, status: "live", cause: enacted(DV.zvo), text: "Образците се утвърждават със заповед и се публикуват в регистъра." }),
    version({ from: kdp24In, published: DV.kdp24.date, status: "repealed", cause: ZVO_REPEAL, text: "(Отм. – ДВ, бр. 40 от 2024 г.)" }),
  ]),
];

const UNITS: Record<ActKey, ReturnType<typeof unit>[]> = { zpp: zppUnits, kdp: kdpUnits, ppzpp: ppUnits, zvo: zvoUnits };
const STATUS: Record<ActKey, "in-force" | "repealed"> = { zpp: "in-force", kdp: "in-force", ppzpp: "in-force", zvo: "repealed" };

// ---------------------------------------------------------------------------------------------
// Lineage: content identity across renumbering. A unit keeps one lineage across its versions;
// a renumbered version carries the lineage of the version it moved from, and a provision
// inserted at a path whose content just moved away starts a new lineage.
// ---------------------------------------------------------------------------------------------
type V = ReturnType<typeof version> & { lineage?: number };
const spanTo = (v: V) => ("to" in v.span ? (v.span as { to: string }).to : undefined);
{
  let next = 1;
  const all = (Object.keys(UNITS) as ActKey[]).flatMap((act) => UNITS[act].map((u) => ({ act, u })));
  const movedAway = (act: ActKey, slug: string, day: string) =>
    all.some(
      ({ act: a, u }) =>
        a === act &&
        (u.versions as V[]).some((v) => {
          const c = v.cause as { type: string; from?: Seg[] };
          return c.type === "renumbered" && !!c.from && pathSlug(c.from) === slug && v.span.from === day;
        }),
    );
  // Pass 1: everything except renumbered versions.
  for (const { act, u } of all) {
    let prev: V | undefined;
    for (const v of u.versions as V[]) {
      const c = v.cause as { type: string };
      if (c.type !== "renumbered") {
        const fresh = !prev || prev.lineage === undefined || (c.type === "inserted" && movedAway(act, u.slug, v.span.from));
        v.lineage = fresh ? next++ : prev!.lineage;
      }
      prev = v;
    }
  }
  // Pass 2: a renumbered version takes the lineage of the version it replaced at the old path.
  for (const { act, u } of all) {
    for (const v of u.versions as V[]) {
      const c = v.cause as { type: string; from?: Seg[] };
      if (c.type !== "renumbered") continue;
      const src = all.find(({ act: a, u: x }) => a === act && x.slug === pathSlug(c.from!))?.u;
      const before = (src?.versions as V[] | undefined)?.find((x) => spanTo(x) === v.span.from);
      if (before?.lineage === undefined) throw new Error(`renumbering source not found for ${act}/${u.slug}`);
      v.lineage = before.lineage;
    }
  }
}

// ---------------------------------------------------------------------------------------------
// References
// ---------------------------------------------------------------------------------------------
type RefIn = {
  id: string;
  src: [ActKey, Seg[]];
  tgt: [ActKey | string, Seg[]];
  kind: "explicit" | "self" | "definition" | "delegation" | "deadline";
  quote: string;
  from: string;
  to?: string;
};

const REFS: RefIn[] = [
  { id: "r-zpp-1", src: ["zpp", [art(2)]], tgt: ["zpp", [sec(1, "dr")]], kind: "definition", quote: "§ 1 от допълнителната разпоредба", from: zppIn },
  { id: "r-zpp-2", src: ["zpp", [art(3)]], tgt: ["zpp", [art(5), para(1)]], kind: "self", quote: "чл. 5, ал. 1", from: zppIn },
  { id: "r-zpp-3", src: ["zpp", [art(9)]], tgt: ["zpp", [art(7)]], kind: "self", quote: "чл. 7", from: zppIn },
  { id: "r-zpp-4", src: ["zpp", [art(15, 1)]], tgt: ["zpp", [art(5)]], kind: "self", quote: "чл. 5", from: PENDING_IN_FORCE },
  { id: "r-kdp-1", src: ["kdp", [art(10)]], tgt: ["zpp", [art(7)]], kind: "explicit", quote: "чл. 7 от Закона за примерните препратки", from: kdpIn },
  { id: "r-kdp-2", src: ["kdp", [art(14)]], tgt: ["zpp", [art(40)]], kind: "explicit", quote: "чл. 40 от ЗПП", from: kdpIn },
  { id: "r-kdp-3", src: ["kdp", [art(25)]], tgt: ["kdp", [art(21)]], kind: "self", quote: "чл. 21", from: kdpIn },
  { id: "r-kdp-9", src: ["kdp", [art(27)]], tgt: ["kdp", [art(26), para(3)]], kind: "self", quote: "чл. 26, ал. 3", from: kdpIn },
  { id: "r-kdp-4", src: ["kdp", [art(30)]], tgt: ["zpp", [art(3)]], kind: "explicit", quote: "чл. 3 от ЗПП", from: kdpIn, to: kdp26In },
  { id: "r-kdp-5", src: ["kdp", [art(30)]], tgt: ["zpp", [art(15, 1)]], kind: "explicit", quote: "чл. 15а от ЗПП", from: kdp26In },
  { id: "r-kdp-6", src: ["kdp", [art(33)]], tgt: ["zvo", [art(2)]], kind: "explicit", quote: "чл. 2 от Закона за временните образци", from: kdpIn },
  { id: "r-kdp-7", src: ["kdp", [art(40)]], tgt: ["kdp", [art(41)]], kind: "self", quote: "чл. 41", from: kdpIn },
  { id: "r-kdp-8", src: ["kdp", [art(41)]], tgt: ["kdp", [art(40)]], kind: "self", quote: "чл. 40", from: kdpIn },
  { id: "r-ppzpp-1", src: ["ppzpp", [art(1)]], tgt: ["zpp", [art(12)]], kind: "delegation", quote: "чл. 12 от Закона за примерните препратки", from: ppIn },
  { id: "r-ppzpp-2", src: ["ppzpp", [art(2)]], tgt: ["zpp", [art(9)]], kind: "explicit", quote: "чл. 9 от закона", from: ppIn },
  { id: "r-ppzpp-3", src: ["ppzpp", [art(3)]], tgt: ["zpp", [sec(1, "dr")]], kind: "definition", quote: "§ 1 от допълнителната разпоредба на закона", from: ppIn },
  { id: "r-ppzpp-4", src: ["ppzpp", [art(4)]], tgt: ["kdp", [art(22)]], kind: "explicit", quote: "чл. 22 от Кодекса за демонстрационните процедури", from: ppIn },
  { id: "r-zvo-1", src: ["zvo", [art(1)]], tgt: ["zvo", [art(2)]], kind: "self", quote: "", from: zvoIn, to: kdp24In },
];

function textAt(act: ActKey, segs: Seg[], day: string): string {
  const u = UNITS[act].find((x) => x.slug === pathSlug(segs));
  const v = u?.versions.find((x) => x.span.from <= day && (!("to" in x.span) || day < (x.span as { to: string }).to));
  return (v && "text" in v ? (v.text as string) : "") ?? "";
}

function versionOf(act: string, segs: Seg[], day: string): V | undefined {
  const u = UNITS[act as ActKey]?.find((x) => x.slug === pathSlug(segs));
  return (u?.versions as V[] | undefined)?.find((x) => x.span.from <= day && (!spanTo(x) || day < spanTo(x)!));
}

/** The lineage the citing words meant: the target's content when the reference came into force. */
function intendedOf(r: RefIn): number | undefined {
  return versionOf(r.tgt[0], r.tgt[1], r.from)?.lineage;
}

const references = REFS.filter((r) => r.quote !== "").map((r) => {
  const text = textAt(r.src[0], r.src[1], r.from);
  const start = text.indexOf(r.quote);
  if (start < 0) throw new Error(`quote not found for ${r.id}: ${r.quote}`);
  return {
    id: r.id,
    src: unitRef(r.src[0], r.src[1]),
    tgt: unitRef(r.tgt[0], r.tgt[1]),
    kind: r.kind,
    quote: r.quote,
    start,
    end: start + r.quote.length,
    live: r.to ? { from: r.from, to: r.to } : { from: r.from },
    ...(intendedOf(r) !== undefined ? { intended: intendedOf(r) } : {}),
  };
});
const refById = new Map(references.map((r) => [r.id, r]));

// ---------------------------------------------------------------------------------------------
// Findings
// ---------------------------------------------------------------------------------------------
type FindingIn = {
  id: string;
  ref: string;
  kind: string;
  tier: "proven" | "probable" | "signal";
  since: string;
  cause?: Record<string, unknown>;
  anchors: { tag: string; fact: string; quote?: string }[];
  verdict?: string; // Lean verdict constructor
  bg: string;
  en: string;
};

const FINDINGS: FindingIn[] = [
  {
    id: "zpp-chl-9--r1",
    ref: "r-zpp-3",
    kind: "repealed",
    tier: "proven",
    since: zid22In,
    cause: { type: "repealed", dv: DV.zid22, by: ZID22 },
    anchors: [
      { tag: "18-2022", fact: "чл. 7 ЗПП отменен, ДВ бр. 18/2022", quote: "§ 2. Член 7 се отменя." },
      { tag: "12-2019", fact: "чл. 9 ЗПП препраща към чл. 7", quote: "Срокът по чл. 7 се удължава" },
    ],
    verdict: ".repealed",
    bg: "Чл. 9 ЗПП препраща към чл. 7 ЗПП, който е отменен от ДВ, бр. 18 от 2022 г. Препратката не води до действаща разпоредба.",
    en: "Art. 9 ZPP refers to Art. 7 ZPP, which was repealed by State Gazette No. 18/2022. The reference leads to no provision in force.",
  },
  {
    id: "kdp-chl-10--r1",
    ref: "r-kdp-1",
    kind: "repealed",
    tier: "proven",
    since: zid22In,
    cause: { type: "repealed", dv: DV.zid22, by: ZID22 },
    anchors: [
      { tag: "18-2022", fact: "чл. 7 ЗПП отменен, ДВ бр. 18/2022", quote: "§ 2. Член 7 се отменя." },
      { tag: "55-2020", fact: "чл. 10, ал. 2 КДП препраща към чл. 7 ЗПП", quote: "Когато се прилага чл. 7 от Закона за примерните препратки" },
    ],
    verdict: ".repealed",
    bg: "Чл. 10, ал. 2 КДП препраща към чл. 7 ЗПП, отменен от ДВ, бр. 18 от 2022 г.",
    en: "Art. 10(2) KDP refers to Art. 7 ZPP, repealed by State Gazette No. 18/2022.",
  },
  {
    id: "kdp-chl-14--r1",
    ref: "r-kdp-2",
    kind: "dangling",
    tier: "proven",
    since: kdpIn,
    cause: { type: "enacted", dv: DV.kdp },
    anchors: [
      { tag: "55-2020", fact: "чл. 14 КДП препраща към чл. 40 ЗПП", quote: "в срока по чл. 40 от ЗПП" },
      { tag: "12-2019", fact: "ЗПП никога не е съдържал чл. 40", quote: "ЗПП, обн. ДВ бр. 12/2019, последен член: чл. 15а" },
    ],
    verdict: ".dangling",
    bg: "Чл. 14 КДП препраща към чл. 40 ЗПП. Такъв член не е съществувал в нито една редакция на закона. Препратката е мъртва от обнародването.",
    en: "Art. 14 KDP refers to Art. 40 ZPP. No version of the act ever contained that article. The reference has been dead since promulgation.",
  },
  {
    id: "kdp-chl-25--r1",
    ref: "r-kdp-3",
    kind: "ks-voided",
    tier: "proven",
    since: ksIn,
    cause: { type: "ks-voided", dv: DV.ks24, ruling: KS_RULING },
    anchors: [
      { tag: "9-2024", fact: "чл. 21 КДП обявен за противоконституционен, ДВ бр. 9/2024", quote: "Обявява за противоконституционен чл. 21 от Кодекса за демонстрационните процедури." },
    ],
    verdict: ".ksVoided",
    bg: "Чл. 25 КДП препраща към чл. 21 КДП, обявен за противоконституционен с решение, обнародвано в ДВ, бр. 9 от 2024 г.",
    en: "Art. 25 KDP refers to Art. 21 KDP, declared unconstitutional by a ruling promulgated in State Gazette No. 9/2024.",
  },
  {
    id: "kdp-chl-33--r1",
    ref: "r-kdp-6",
    kind: "act-repealed",
    tier: "proven",
    since: kdp24In,
    cause: ZVO_REPEAL,
    anchors: [
      { tag: "40-2024", fact: "ЗВО отменен с § 3 ПЗР КДП, ДВ бр. 40/2024", quote: "§ 3. Законът за временните образци (ДВ, бр. 5 от 2015 г.) се отменя." },
    ],
    verdict: ".actRepealed",
    bg: "Чл. 33 КДП препраща към чл. 2 от Закона за временните образци, който е отменен изцяло от ДВ, бр. 40 от 2024 г.",
    en: "Art. 33 KDP refers to Art. 2 of the Temporary Templates Act, which was repealed in full by State Gazette No. 40/2024.",
  },
  {
    id: "kdp-chl-30--r2",
    ref: "r-kdp-5",
    kind: "pending",
    tier: "probable",
    since: kdp26In,
    cause: { type: "amended", dv: DV.kdp26, by: ZID26 },
    anchors: [
      { tag: "22-2026", fact: "чл. 30 КДП изменен да препраща към чл. 15а ЗПП", quote: "думите „чл. 3“ се заменят с „чл. 15а“" },
      { tag: "101-2025", fact: "чл. 15а ЗПП влиза в сила на 01.01.2027", quote: "в сила от 01.01.2027 г." },
    ],
    verdict: ".notYetInForce",
    bg: "Чл. 30 КДП препраща към чл. 15а ЗПП, който е обнародван, но влиза в сила едва на 1 януари 2027 г. До тогава препратката води към разпоредба, която още не действа. Вероятно: редакцията на чл. 30 е изведена от нашата консолидация.",
    en: "Art. 30 KDP refers to Art. 15a ZPP, which is promulgated but enters into force only on 1 January 2027. Until then the reference points to a provision not yet in force. Probable: the text of Art. 30 comes from our own consolidation.",
  },
  {
    id: "ppzpp-chl-1--r1",
    ref: "r-ppzpp-1",
    kind: "repealed",
    tier: "probable",
    since: zid23In,
    cause: { type: "repealed", dv: DV.zid23, by: ZID23b },
    anchors: [
      { tag: "64-2023", fact: "чл. 12 ЗПП (основание за правилника) отменен, ДВ бр. 64/2023", quote: "§ 5. Член 12 се отменя." },
    ],
    verdict: ".repealed",
    bg: "Чл. 1 ППЗПП препраща към чл. 12 ЗПП, основанието за издаване на правилника. Тази разпоредба е отменена от ДВ, бр. 64 от 2023 г. Препратката не води до действаща разпоредба, а правилникът остава без изрично законово основание. Вероятно: редакцията е изведена от нашата консолидация.",
    en: "Art. 1 PPZPP refers to Art. 12 ZPP, the statutory basis for the regulation. That provision was repealed by State Gazette No. 64/2023. The reference leads to no provision in force and the regulation is left without an explicit statutory basis. Probable: the text comes from our own consolidation.",
  },
  {
    id: "ppzpp-chl-4--r1",
    ref: "r-ppzpp-4",
    kind: "ks-partial",
    tier: "signal",
    since: ksIn,
    cause: { type: "ks-voided", dv: DV.ks24, ruling: `${KS_RULING} — думите „и в електронна форма“` },
    anchors: [
      { tag: "9-2024", fact: "думите „и в електронна форма“ в чл. 22 КДП обявени за противоконституционни", quote: "думите „и в електронна форма“" },
    ],
    bg: "Чл. 4 ППЗПП урежда подаване „в електронна форма“ на документите по чл. 22 КДП. Точно тези думи от чл. 22 са обявени за противоконституционни. Чл. 22 действа, затова това е сигнал: съвпадението на думите е открито евристично.",
    en: "Art. 4 PPZPP governs filing “in electronic form” of the documents under Art. 22 KDP. Exactly those words of Art. 22 were declared unconstitutional. Art. 22 itself is in force, so this is a signal: the overlap of wording was found heuristically.",
  },
  {
    id: "zpp-chl-3--r1",
    ref: "r-zpp-2",
    kind: "misdirected",
    tier: "probable",
    since: zid23In,
    cause: { type: "renumbered", dv: DV.zid23, by: ZID23a, from: [art(5), para(1)] },
    anchors: [{ tag: "64-2023", fact: "досегашната ал. 1 на чл. 5 ЗПП става ал. 2", quote: "Досегашната ал. 1 става ал. 2." }],
    verdict: ".misdirected",
    bg: "Чл. 3 ЗПП препраща към чл. 5, ал. 1. След ДВ, бр. 64 от 2023 г. старата ал. 1 е преномерирана в ал. 2, а на нейно място стои нов текст. Препратката сочи към друго съдържание. Вероятно: преномерирането е изведено от нашата консолидация.",
    en: "Art. 3 ZPP refers to Art. 5(1). After State Gazette No. 64/2023 the old paragraph 1 was renumbered to paragraph 2 and new text took its place. The reference now points at different content. Probable: the renumbering comes from our own consolidation.",
  },
  {
    id: "kdp-chl-27--r1",
    ref: "r-kdp-9",
    kind: "misdirected",
    tier: "probable",
    since: kdp24In,
    cause: { type: "renumbered", dv: DV.kdp24, by: ZID24, from: [art(26), para(3)] },
    anchors: [
      { tag: "40-2024", fact: "досегашната ал. 3 на чл. 26 КДП става ал. 4; създава се нова ал. 3", quote: "Досегашната ал. 3 става ал. 4." },
      { tag: "55-2020", fact: "чл. 27 КДП препраща към чл. 26, ал. 3 (непълнотите)", quote: "непълнотите по чл. 26, ал. 3" },
    ],
    verdict: ".misdirected",
    bg: "Чл. 27 КДП определя срок за отстраняване на непълнотите „по чл. 26, ал. 3“. С ДВ, бр. 40 от 2024 г. тази алинея става ал. 4, а новата ал. 3 урежда електронното подаване. Препратката вече сочи към разпоредба без непълноти. Вероятно: преномерирането е изведено от нашата консолидация.",
    en: "Art. 27 KDP sets a deadline for curing the deficiencies “under Art. 26(3)”. State Gazette No. 40/2024 renumbered that paragraph to (4) and inserted a new (3) on electronic filing. The reference now points at a provision that says nothing about deficiencies. Probable: the renumbering comes from our own consolidation.",
  },
  {
    id: "kdp-chl-40--r1",
    ref: "r-kdp-7",
    kind: "cycle",
    tier: "signal",
    since: kdpIn,
    cause: { type: "enacted", dv: DV.kdp },
    anchors: [{ tag: "55-2020", fact: "чл. 40 → чл. 41 → чл. 40 КДП", quote: "по реда на чл. 41" }],
    bg: "Чл. 40 КДП препраща „по реда на чл. 41“, а чл. 41 препраща обратно „по реда на чл. 40“. Никоя от двете разпоредби не съдържа самото правило.",
    en: "Art. 40 KDP refers “under the procedure of Art. 41”, and Art. 41 refers back “under the procedure of Art. 40”. Neither provision contains the rule itself.",
  },
];

// ---------------------------------------------------------------------------------------------
// Self-check: every kernel-decidable kind must equal what the data implies on AS_OF, in the
// kernel's order act-repealed > dangling > repealed > ks-voided > pending > absent > misdirected.
// The pipeline's `certify` stage recomputes these and replaces the demo proofs.
// ---------------------------------------------------------------------------------------------
const RULE_KINDS = new Set(["act-repealed", "dangling", "repealed", "ks-voided", "pending", "absent", "misdirected"]);
type RefOut = (typeof references)[number];
function ruleVerdict(r: RefOut, day: string): string {
  if (STATUS[r.tgt.act as ActKey] === "repealed") return "act-repealed";
  const u = UNITS[r.tgt.act as ActKey]?.find((x) => x.slug === r.tgt.slug);
  if (!u || u.versions.length === 0) return "dangling";
  const v = versionOf(r.tgt.act, r.tgt.path as Seg[], day);
  if (v?.status === "repealed") return "repealed";
  if (v?.status === "voided") return "ks-voided";
  if (v?.status === "pending") return "pending";
  if (!v) return "absent";
  if (r.intended !== undefined && v.lineage !== r.intended) return "misdirected";
  return "ok";
}
for (const r of references) {
  const live = r.live as { from: string; to?: string };
  if (!(live.from <= AS_OF && (!live.to || AS_OF < live.to))) continue;
  const got = ruleVerdict(r, AS_OF);
  const f = FINDINGS.find((x) => x.ref === r.id);
  const want = f && RULE_KINDS.has(f.kind) ? f.kind : "ok";
  if (got !== want) throw new Error(`${r.id}: data implies ${got} on ${AS_OF}, demo says ${f ? `${f.kind} (${f.id})` : "no finding"}`);
}
for (const f of FINDINGS) {
  if (f.tier !== "signal" && !RULE_KINDS.has(f.kind)) throw new Error(`${f.id}: ${f.kind} is not kernel-decidable; make it a signal`);
}

function leanName(id: string) {
  return `f_${id.replace(/--/g, "_").replace(/-/g, "_")}`;
}

const MODULE: Record<string, string> = { zpp: "Corpus.Zpp.Findings", kdp: "Corpus.Kdp.Findings", ppzpp: "Corpus.Ppzpp.Findings", zvo: "Corpus.Zvo.Findings" };

const findings = FINDINGS.map((f) => {
  const ref = refById.get(f.ref);
  if (!ref) throw new Error(`no reference ${f.ref}`);
  const act = ref.src.act;
  const thm = leanName(f.id);
  const proof =
    f.tier === "signal"
      ? undefined
      : {
          module: MODULE[act]!,
          theorem: thm,
          statement: `theorem ${thm} : check c r d = .defect ${f.verdict} := by decide`,
          source: [
            `-- DEMO: synthetic certificate for a fictional act.`,
            `def c : Corpus := Cert.${thm}.facts      -- ${ref.tgt.label}: lineage only`,
            `def r : Reference := ⟨"${ref.id}", ${JSON.stringify(ref.src.slug)}, ${JSON.stringify(ref.tgt.slug)}⟩`,
            `def d : Day := Day.ofIso "${AS_OF}"`,
            ``,
            `theorem ${thm} : check c r d = .defect ${f.verdict} := by decide`,
            ``,
            `example : Defect c r d ${f.verdict} := check_sound ${thm}`,
          ].join("\n"),
          axioms: ["propext"],
          checked: "2026-12-01T05:41:12Z",
          leanVersion: "v4.26.0",
        };
  return {
    id: f.id,
    act,
    reference: ref.id,
    src: ref.src,
    tgt: ref.tgt,
    kind: f.kind,
    tier: f.tier,
    asOf: AS_OF,
    brokenSince: f.cause ? { date: f.since, cause: f.cause } : { date: f.since },
    anchors: f.anchors.map((a) => ({ source: "derived", url: DEMO_URL(a.tag), ...(a.quote ? { quote: a.quote } : {}), fact: a.fact })),
    ...(proof ? { proof } : {}),
    explanation: { bg: f.bg, en: f.en },
  };
});

// ---------------------------------------------------------------------------------------------
// Graph + metrics
// ---------------------------------------------------------------------------------------------
const nodeId = (r: { act: string; slug: string }) => `${r.act}/${r.slug}`;
const findingByRef = new Map(findings.map((f) => [f.reference, f]));
const nodes = new Map<string, { id: string; act: string; label: string; inDegree: number; depth: number }>();
function addNode(r: { act: string; slug: string; path: Seg[] }) {
  const id = nodeId(r);
  if (!nodes.has(id)) {
    const short = (ACTS as Record<string, { short: string }>)[r.act]?.short ?? r.act;
    nodes.set(id, { id, act: r.act, label: pathLabel(r.path, short), inDegree: 0, depth: 0 });
  }
  return nodes.get(id)!;
}
const edges = references.map((r) => {
  addNode(r.src);
  addNode(r.tgt).inDegree += 1;
  const f = findingByRef.get(r.id);
  return {
    source: nodeId(r.src),
    target: nodeId(r.tgt),
    status: f ? (f.tier === "signal" ? "signal" : "defect") : "ok",
    ...(f ? { finding: f.id } : {}),
    live: r.live,
  };
});
// Depth: eccentricity over shortest paths (BFS) from each node.
const adj = new Map<string, string[]>();
for (const e of edges) adj.set(e.source, [...(adj.get(e.source) ?? []), e.target]);
for (const n of nodes.values()) {
  const seen = new Map([[n.id, 0]]);
  const q = [n.id];
  while (q.length) {
    const cur = q.shift()!;
    for (const nx of adj.get(cur) ?? []) if (!seen.has(nx)) { seen.set(nx, seen.get(cur)! + 1); q.push(nx); }
  }
  n.depth = Math.max(...seen.values());
}

const quantile = (xs: number[], p: number) => {
  if (!xs.length) return 0;
  const s = [...xs].sort((a, b) => a - b);
  return s[Math.min(s.length - 1, Math.floor(p * (s.length - 1) + 0.5))]!;
};

// ---------------------------------------------------------------------------------------------
// Act files
// ---------------------------------------------------------------------------------------------
const TIER_WEIGHT = { proven: 1, probable: 0.6, signal: 0.2 } as const;

type TimelineIn = { dv: Dv; change: string; by?: ReturnType<typeof zidRef>; units: string[] };
const TIMELINES: Record<ActKey, TimelineIn[]> = {
  zpp: [
    { dv: DV.zpp, change: "Обнародван", units: ["chl-1", "chl-2", "chl-3", "chl-5", "chl-5/al-1", "chl-7", "chl-9", "chl-12", "par-1-dr"] },
    { dv: DV.zid22, change: "Отменен чл. 7", by: ZID22, units: ["chl-7"] },
    { dv: DV.zid23, change: "Нова ал. 1 на чл. 5, преномериране; отменен чл. 12", by: ZID23a, units: ["chl-5/al-1", "chl-5/al-2", "chl-12"] },
    { dv: DV.zid25, change: "Нов чл. 15а, в сила от 01.01.2027 г.", by: ZID25, units: ["chl-15a"] },
  ],
  kdp: [
    { dv: DV.kdp, change: "Обнародван", units: ["chl-1", "chl-10", "chl-14", "chl-21", "chl-22", "chl-25", "chl-30", "chl-33", "chl-40", "chl-41"] },
    { dv: DV.ks24, change: "Решение на КС: чл. 21 и думи от чл. 22", units: ["chl-21", "chl-22"] },
    { dv: DV.kdp24, change: "Нов § 3 ПЗР: отменя ЗВО", units: ["par-3-pzr"] },
    { dv: DV.kdp26, change: "Изменен чл. 30", by: ZID26, units: ["chl-30"] },
  ],
  ppzpp: [{ dv: DV.ppzpp, change: "Обнародван", units: ["chl-1", "chl-2", "chl-3", "chl-4"] }],
  zvo: [
    { dv: DV.zvo, change: "Обнародван", units: ["chl-1", "chl-2"] },
    { dv: DV.kdp24, change: "Отменен изцяло с § 3 ПЗР на КДП", units: ["chl-1", "chl-2"] },
  ],
};

const CONSOLIDATION: Record<ActKey, "complete" | "partial"> = { zpp: "complete", kdp: "complete", ppzpp: "complete", zvo: "complete" };

const acts = (Object.keys(ACTS) as ActKey[]).map((key) => {
  const meta = ACTS[key];
  const actRefs = references.filter((r) => r.src.act === key);
  const actFindings = findings.filter((f) => f.act === key);
  const count = (t: string) => actFindings.filter((f) => f.tier === t).length;
  const penalty = actFindings.reduce((s, f) => s + TIER_WEIGHT[f.tier], 0);
  const score = actRefs.length ? Math.max(0, Math.round(1000 * (1 - penalty / actRefs.length)) / 10) : 100;
  const depths = [...nodes.values()].filter((n) => n.act === key).map((n) => n.depth);
  const timeline = TIMELINES[key].map((t) => ({ dv: t.dv, change: t.change, ...(t.by ? { by: t.by } : {}), units: t.units }));
  const summary = {
    slug: key,
    kind: meta.kind,
    title: meta.title,
    titleEn: meta.titleEn,
    short: meta.short,
    promulgated: TIMELINES[key][0]!.dv,
    lastAmended: TIMELINES[key].at(-1)!.dv,
    status: STATUS[key],
    consolidation: CONSOLIDATION[key],
    health: {
      score,
      references: actRefs.length,
      findings: { proven: count("proven"), probable: count("probable"), signal: count("signal") },
      labyrinth: { median: quantile(depths, 0.5), p90: quantile(depths, 0.9), maxDepth: depths.length ? Math.max(...depths) : 0 },
    },
  };
  return { summary, timeline, units: UNITS[key], references: actRefs, findings: actFindings };
});

const index = {
  generatedAt: GENERATED_AT,
  asOf: AS_OF,
  demo: true,
  acts: acts.map((a) => a.summary),
  totals: {
    acts: acts.length,
    references: references.length,
    proven: findings.filter((f) => f.tier === "proven").length,
    probable: findings.filter((f) => f.tier === "probable").length,
    signal: findings.filter((f) => f.tier === "signal").length,
  },
};

rmSync(OUT, { recursive: true, force: true });
mkdirSync(path.join(OUT, "acts"), { recursive: true });
const write = (p: string, v: unknown) => writeFileSync(path.join(OUT, p), `${JSON.stringify(v, null, 2)}\n`);
write("index.json", index);
for (const a of acts) write(`acts/${a.summary.slug}.json`, a);
write("graph.json", { nodes: [...nodes.values()], edges });
console.log(`demo export → ${path.relative(process.cwd(), OUT)}: ${acts.length} acts, ${references.length} refs, ${findings.length} findings`);
