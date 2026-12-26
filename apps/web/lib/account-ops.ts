// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { z } from "zod";

/** What the profile dialog may ask the server to do (POST /api/account). Kept out of lib/account-view.ts so zod stays off every page. */
export const AccountOp = z.discriminatedUnion("op", [
  z.object({ op: z.literal("sign-out") }),
  z.object({ op: z.literal("delete"), confirm: z.literal(true) }),
  z.object({ op: z.literal("name"), name: z.string().max(200) }),
  z.object({ op: z.literal("drop-passkey"), id: z.string().max(1400) }),
]);
export type AccountOp = z.infer<typeof AccountOp>;
