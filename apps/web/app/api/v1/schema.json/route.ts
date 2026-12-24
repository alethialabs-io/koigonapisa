// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import schema from "@murtvi/schema/murtvi.schema.json";

export const dynamic = "force-static";

export function GET() {
  return Response.json(schema, { headers: { "Content-Type": "application/schema+json" } });
}
