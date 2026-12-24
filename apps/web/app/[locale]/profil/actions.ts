// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use server";

import { redirect } from "next/navigation";
import { deleteAccount, endSession } from "@/lib/accounts";

/** „Изход“: the session cookie goes; nothing else changes. */
export async function signOutAccount(): Promise<void> {
  await endSession();
  redirect("/vhod");
}

/** „Изтрийте профила“, only with the box ticked. Server actions are same-origin (Next checks Origin). */
export async function deleteMyAccount(form: FormData): Promise<void> {
  if (form.get("confirm") !== "on") redirect("/profil");
  await deleteAccount();
  redirect("/vhod?deleted=1");
}
