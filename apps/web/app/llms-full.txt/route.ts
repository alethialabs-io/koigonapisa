// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getActsLight, getIndex } from "@/lib/data";
import { llmsTxt } from "@/lib/markdown";

export const dynamic = "force-static";

export function GET() {
  return new Response(llmsTxt(getIndex(), getActsLight(), { full: true }), { headers: { "Content-Type": "text/plain; charset=utf-8" } });
}
