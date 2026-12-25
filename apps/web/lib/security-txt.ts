// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/** The security@ address; Cloudflare Email Routing forwards it to the maintainer (docs/ACCOUNTS.md „Mail“). */
export const SECURITY_CONTACT = "security@koigonapisa.bg";

/**
 * /.well-known/security.txt (RFC 9116). Built with each deploy, so Expires stays a year ahead of
 * the last deploy.
 */
export function securityTxt(now: Date = new Date()): string {
  const expires = new Date(now);
  expires.setUTCFullYear(expires.getUTCFullYear() + 1);
  expires.setUTCHours(0, 0, 0, 0);
  return [
    `Contact: mailto:${SECURITY_CONTACT}`,
    "Contact: https://github.com/alethialabs-io/koigonapisa/security/advisories/new",
    `Expires: ${expires.toISOString().replace(/\.\d{3}Z$/, "Z")}`,
    "Preferred-Languages: bg, en",
    "Canonical: https://koigonapisa.bg/.well-known/security.txt",
    "Policy: https://github.com/alethialabs-io/koigonapisa/blob/main/SECURITY.md",
    "",
  ].join("\n");
}
