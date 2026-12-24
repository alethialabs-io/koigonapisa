// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getIndex } from "@/lib/data";
import { SITE_URL } from "@/lib/format";
import { openApi } from "@/lib/openapi";

export const dynamic = "force-static";

export function GET() {
  return Response.json(openApi(SITE_URL, getIndex().demo));
}
