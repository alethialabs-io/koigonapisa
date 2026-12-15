// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { permanentRedirect } from "next/navigation";

/** Folded into /danni (#132): the machine-reader section is /danni#ai. */
export default function ForAI() {
  permanentRedirect("/danni#ai");
}
