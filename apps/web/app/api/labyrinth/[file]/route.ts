// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getGraph, getIndex } from "@/lib/data";
import { sliceFor } from "@/lib/labyrinth-paths";

/** One act's references for /labirint (lib/labyrinth-paths.ts Slice), built with the site. */
export const dynamicParams = false;

export function generateStaticParams() {
  return getIndex().acts.map((a) => ({ file: `${a.slug}.json` }));
}

export async function GET(_req: Request, { params }: { params: Promise<{ file: string }> }) {
  const { file } = await params;
  const act = file.endsWith(".json") ? file.slice(0, -5) : "";
  if (!getIndex().acts.some((a) => a.slug === act)) return Response.json({ error: "not found" }, { status: 404 });
  return Response.json(sliceFor(getGraph(), act));
}
