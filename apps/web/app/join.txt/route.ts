// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { joinTxt } from "@/lib/join";

export const dynamic = "force-static";

export function GET() {
  return new Response(joinTxt(), { headers: { "Content-Type": "text/plain; charset=utf-8" } });
}
