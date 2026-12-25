// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getIndex } from "@/lib/data";

export const dynamic = "force-static";

export function GET() {
  return Response.json(getIndex());
}
