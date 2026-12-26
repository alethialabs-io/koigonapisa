# Accounts and roles

Everyone may have an account; only a verified lawyer may confirm or dispute a problem.

| Role | How | May |
|---|---|---|
| reader | no account | read everything |
| user | a passkey (the profile dialog in the top bar, „Създайте профил“) | read, follow, take part in the forum when it is on |
| verified lawyer | an account a КЕП sign-in linked to a register number the register or a maintainer confirmed (docs/REVIEW-LAWYERS.md §3) | answer problems: their answers count toward „Потвърдено от юрист“ |
| maintainer | a lawyer pseudonym or account id in `MAINTAINERS` (forum moderation) | hide and delete forum posts |

- **No email anywhere.** Sign-in is a passkey (WebAuthn, checked on our server, `lib/webauthn.ts`)
  or a КЕП. The lawyers' email route („Нямате КЕП?“, the email link, the sign-in link mailed after
  an approval) is gone: a lawyer becomes one only with a КЕП (card or signed file), and after a
  maintainer's approval signs in again with the same КЕП (`kepSignIn`: `returning`). The team's
  own notices still go by email (see „Mail“ below).
- **Counting is unchanged.** `collect-reviews` counts only registry entries `by: maintainer` or
  `by: kep`; a verdict counts only for a pseudonym in that registry. A user's account has no
  lawyer pseudonym, so nothing it does can reach `lawyer-verdicts.json`, and the server refuses
  to file an answer without a lawyer session (`submitVerdict`). AI review never counts.
- **A КЕП makes an account.** A КЕП sign-in that opens a lawyer session puts the lawyer link on the
  signed-in account, or on the account the same КЕП holder linked before, or on a new account. A
  lawyer can then add a passkey in the profile dialog and sign in without the card.

## Storage (no database)

A **private** GitHub repository holds JSON files, read and written through the contents API
(`lib/store.ts`): a write names the version it replaces, so two server instances can't overwrite
each other. Reads by path are direct (no search index).

| File | Holds |
|---|---|
| `accounts/U-xxxxxxxxxx.json` | the pseudonym, the date, passkeys' ids and public keys (SPKI) with their counters, and for a lawyer the lawyer pseudonym, route and КЕП holder key |
| `holders/H-xxxxxxxxxxxxxxxx.json` | which account a КЕП holder key belongs to |

No email, no name, no ЕГН. Public keys are not secret, but the files are personal data
(pseudonymous), so the repository is private. The profile dialog deletes an account and its holder entry
(the public answers stay under the lawyer pseudonym).

## Sessions and checks

- Cookie `kn_session`: sealed (AES-256-GCM, `LAWYER_SECRET`, purpose `account-v1`), 180 days,
  HttpOnly, Secure, SameSite=Lax. It holds the account id and, for a lawyer, the lawyer pseudonym
  and route. Older `kn_lawyer` cookies no longer open.
- Passkey ceremonies: the challenge (32 random bytes) is sealed in a 5-minute cookie bound to the
  ceremony kind, deleted when used, and refused a second time on the instance. The route
  (`/api/account/passkey`) takes only same-origin JSON (Origin must be the site's), 16 KB, 30 per
  10 minutes per address. Checked: ceremony type, challenge, origin, no cross-origin frame, RP ID
  hash, user presence, the signature with the stored key, and a growing counter when the
  authenticator keeps one. Registration asks for no attestation.
- **Revocation and stale sessions.** A lawyer whose registry entry is labelled `revoked` loses the
  powers on every session at the next deploy (the registry is part of the build). Before an answer
  is filed the server also re-reads the account: it must still carry the link, and the session must
  be of the account's current generation, which goes up when a passkey is removed or the lawyer
  link changes (so a session from a removed passkey can no longer answer). A КЕП joins the
  signed-in account only when the answer form named that account; the returning „Вход с КЕП“ never
  joins one.
- **RP ID** is the site's host: `koigonapisa.bg` since 25.12.2026 (the site moved from
  zakon.alethialabs.io, which now redirects). Passkeys made on the old host no longer work there;
  their owners add a new one. A lawyer can always sign in with the КЕП.

## Owner setup

1. Create a private repository, e.g. `alethialabs-io/koigonapisa-accounts` (empty, private).
2. Create a fine-grained token limited to that repository, permission **Contents: read and write**
   only, expiry as long as the org allows; note to renew it.
3. On the container app:
   ```
   az containerapp secret set -g koigonapisa -n koigonapisa --secrets accounts-token=<token>
   az containerapp update -g koigonapisa -n koigonapisa \
     --set-env-vars ACCOUNTS_REPO=alethialabs-io/koigonapisa-accounts ACCOUNTS_TOKEN=secretref:accounts-token
   ```
Until 3 is done the profile dialog says profiles are not on yet, and a КЕП sign-in still opens a lawyer
session (with no account), as before.

## Mail

Set up on 25.12.2026, when the site moved to koigonapisa.bg.

- **Receiving.** Cloudflare Email Routing forwards `inquiry@`, `privacy@`, `security@`, `abuse@`,
  `postmaster@` and `noreply@koigonapisa.bg` to the maintainer's inbox. Nothing is stored at
  Cloudflare. The site and the repository name three of them: `inquiry@` (general, /za-proekta,
  README, llms.txt, the OpenAPI contact, the outreach templates), `privacy@` (personal data, the
  privacy text on /za-yuristi) and `security@` (SECURITY.md and `/.well-known/security.txt`,
  served by `app/.well-known/security.txt/route.ts`, Expires a year after each deploy).
- **Sending.** Amazon SES in eu-central-1 (Frankfurt), production access granted, domain identity
  `koigonapisa.bg` with Easy DKIM, custom MAIL FROM `mail.koigonapisa.bg`, SPF and DMARC
  `p=reject`. The container app's `LAWYER_MAIL_FROM` is `koigonapisa.bg <noreply@koigonapisa.bg>`.
  SES's account-level suppression list keeps bounce and complaint addresses.
- **What is sent.** Only transactional mail to the team (`REVIEW_NOTIFY_TO`): a lawyer's details
  when a maintainer must check them (with the approval link), forum reports, and the /pregled
  reviewer's private details. Nothing goes to visitors or lawyers, and there is no newsletter.
