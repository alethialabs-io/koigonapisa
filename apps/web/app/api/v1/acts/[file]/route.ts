// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getAct, getActs } from "@/lib/data";

export const dynamicParams = false;

export function generateStaticParams() {
  return getActs().map((a) => ({ file: `${a.summary.slug}.json` }));
}

export async function GET(_req: Request, { params }: { params: Promise<{ file: string }> }) {
  const { file } = await params;
  const act = file.endsWith(".json") ? getAct(file.slice(0, -5)) : undefined;
  return act ? Response.json(act) : Response.json({ error: "not found" }, { status: 404 });
}
