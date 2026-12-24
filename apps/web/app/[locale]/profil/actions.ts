// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use server";

import { redirect } from "next/navigation";
import { deleteAccount, endSession, removePasskey, setDisplayName } from "@/lib/accounts";
import { DisplayName } from "@/lib/forum";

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

/** The name shown in the forum instead of the pseudonym; empty, or „Махнете“, removes it. */
export async function saveName(form: FormData): Promise<void> {
  const raw = form.get("remove") === "1" ? "" : String(form.get("name") ?? "");
  const parsed = raw.trim() ? DisplayName.safeParse(raw) : undefined;
  if (parsed && !parsed.success) redirect("/profil?e=name");
  await setDisplayName(parsed?.data);
  redirect("/profil");
}

/** „Махнете“ next to a passkey. */
export async function dropPasskey(form: FormData): Promise<void> {
  await removePasskey(String(form.get("id") ?? ""));
  redirect("/profil");
}
