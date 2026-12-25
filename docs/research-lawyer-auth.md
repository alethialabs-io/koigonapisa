# Research: can a lawyer sign in as a lawyer?

Question (owner, 23.12.2026): is there a login (OAuth/OIDC/SAML or similar) that proves a person
is a practising Bulgarian lawyer, so `/za-yuristi` can verify lawyers directly instead of by email
plus a register lookup (docs/REVIEW-LAWYERS.md)? If not, what is the strongest practical
alternative, for launch on 10.1.2027 and later?

Sources are primary (official sites, the providers' own documentation, EU texts). All were read
on **23.12.2026** unless a date is given. Nothing was signed up for, logged into or submitted.

## Short answer

1. **No.** No Bulgarian or EU body offers a login or API that asserts "this person is a
   registered advocate / notary / judge" to a private relying party. The lawyer-status checks
   that exist (the court portal ЕПЕП, bar-register.bg's own login) are closed systems.
2. **Strongest practical alternative now:** prove the **person** with their **qualified
   electronic signature (КЕП)**, which nearly every practising lawyer already has (ЕПЕП
   requires one), and match the name in the certificate against the **public register entry
   for the number they give**. No email to the lawyer, no contract, no fee.
3. **Later:** a contracted identity provider (Evrotrust or B-Trust) for a push "Log in with
   the app" flow; then BG Wallet, and ideally an "advocate" attestation issued by the Висш
   адвокатски съвет into the EU wallet. That is the only route to a true "lawyer login", and it
   depends on the Bar.

## 1. Is there a login or API that asserts "registered lawyer"?

| Candidate | What it is | Asserts lawyer status to us? |
|---|---|---|
| **bar-register.bg** (Висш адвокатски съвет) | Public search of the unified bar registers (by name, „личен номер“, bar, register); a login for lawyers, applicants and "service users" of the register itself. No API, no third-party login, no verification service is described. [bar-register.bg] | **No.** Only the public search, one lookup at a time (what `scripts/check-bar-register.py` already does). |
| **ЕПЕП** (ecase.justice.bg, ВСС) | The court e-file portal. Registered access is with a КЕП for a natural person; a user acting as „Адвокат“ is let in only after the portal checks the ЕГН/ЛНЧ against the advocate numbers it holds and **checks activity in the Единен регистър на адвокатите**. [ЕПЕП manual, §2–3] | **No.** It proves that the ЕГН→advocate link exists inside the state, but ЕПЕП is not an identity provider for anyone else. |
| **e-Auth** (eauth.egov.bg, Министерство на електронното управление / МИЦТ) | The state's SAML 2.0 single sign-on for e-government services (HTTP-POST SSO). Its IdP metadata lists the attributes it releases: `personIdentifier` (ЕГН/ЛНЧ), `personName`, `latinName`, `email`, `phone`, `dateOfBirth`, `gender`, `placeOfBirth`, `birthName`. [eAuth IdP metadata] [eAuthV2 source] | **No.** Identity only, no profession attribute. It is a horizontal system for administrations' electronic administrative services [МИЦТ] [ПИТАЙ answer 09.01.2026]; we found no published onboarding route for a private site, and it would hand us the ЕГН by design. |
| **Notary Chamber** (notary-chamber.bg) | Public search of notaries by number, name, town; a members' login (lk1.notary-chamber.bg). [notary-chamber.bg] | **No.** Public search only. |
| **ВСС** | Publishes magistrates' appointments; no login or API for third parties. | **No.** |
| **EU "Find a lawyer"** (e-Justice portal) | Real-time search that connects to participating bars' registers (Bulgaria's Supreme Bar Council is listed as a data provider). Terms forbid automated harvesting; no API or authentication service is offered. [e-Justice Find a lawyer, updated 20.03.2026] | **No.** A second public lookup, nothing more. |
| **CCBE identity card** | Card issued by national bars in the CCBE's name; a plastic version may carry a chip and, per CCBE recommendations from 2007/2012, a signature certificate. [CCBE ID card] [CCBE 2012 tech choices] | **No** online verification service; and we found nothing showing the Bulgarian bar issues chip cards usable for web login. |
| **EUDI Wallet / BG Wallet** | Bulgaria's wallet ("BG Wallet", wallet.gov.bg) is in testing: roadmap says Oct–Dec 2026 testing, **Jan–Mar 2027 phased rollout**; first-version attestations are ТЕЛК/НЕЛК, sick leave, marriage, address, family status, company participation. Developer documentation is "coming soon". [wallet.gov.bg project, FAQ, ecosystem] eIDAS 2 lists professional qualifications among the attributes Member States must make verifiable against authentic sources (Art. 45e, Annex VI), within 24 months of the implementing acts. [Reg. 2024/1183] | **Not yet.** No lawyer attestation exists or is announced; the Bar would have to become an issuer (or the authentic source for a QEAA). |
| **eID brokers** (eID Easy, Signicat, Trinsic, GBG) | Resell Evrotrust (and others) behind one API; eID Easy lists an `evrotrust-login` method. Prices "contact us". [eID Easy Evrotrust] [eID Easy pricing] [Trinsic Evrotrust] | **No.** Identity only, same as the underlying provider. |

**Cost / eligibility / onboarding** for the only real "lawyer" route (a wallet attestation from
the Bar): not available at any price today; it needs the Висш адвокатски съвет to act, and BG
Wallet relying-party onboarding to open (no date published).

## 2. Identity proofing we can actually use, and how to combine it with the register

What we need is: (a) a verified legal **name**, bound to the person in front of the screen,
and (b) the public register showing that name under the **number** the person gives. The
register search returns the name for a „личен номер“ (advocates) or notary number (notaries),
which is how our CI check works today.

| Option | What we receive | Cost | Effort | Eligible for us? | Notes |
|---|---|---|---|---|---|
| **A. КЕП-signed statement (upload)** | The signer's qualified certificate: name (CN / givenName / surname), and in `serialNumber` the national identifier in ETSI form `PNOBG-<ЕГН>` [ETSI EN 319 412-1 §5.1.3]. We read the name, **drop the rest in memory**. | **0** to us. The lawyer uses the КЕП they already pay for (smart card, USB token, or cloud КЕП in the Evrotrust / B-Trust app). | 3–5 dev days: CMS/PAdES signature check, chain to a qualified CA from the Bulgarian Trusted List (8 QTSPs issue qualified certificates: BORICA, Bankservice, InfoNotary, Information Services, Spektar, System for electronic payments, Evrotrust, eDocs) [BG Trusted List, issued 21.12.2026], revocation check, name match. | Yes, no contract. | Works for every route (advocate, notary, magistrate, academic). Strong: qualified signature = identity proofed by a QTSP at eIDAS "high"/qualified level. Lawyers already use КЕП daily (ЕПЕП access requires one) [ЕПЕП manual]. |
| **B. КЕП via mutual TLS** (Azure Container Apps `clientCertificateMode`) | Same certificate, presented by the browser in the TLS handshake; the app gets it in `X-Forwarded-Client-Cert`. Ingress accepts any certificate (even self-signed): the app must check the chain. [Azure ACA client certificates] | 0 | 1–2 days, but needs a **separate container app / subdomain** (the setting is per app; `accept` would trigger certificate prompts for every visitor of the main site). | Yes | Only smart-card/USB КЕП with browser middleware; cloud КЕП (phone apps) cannot do TLS client auth. A good complement, not the main path. |
| **C. Evrotrust vendor API** (e-Authentication + eID "Get User Data") | Push confirmation in the Evrotrust app (optionally signed by the user's qualified certificate); identification returns **only the fields we request** in `includes` (e.g. `names`, `latinNames`). User can be addressed by **email or phone**, not only ЕГН. [Evrotrust e-Authentication] [/document/auth/online] [/document/doc/identification] | Not published; contract + per-transaction fees ("contact sales"). Billable extras (bioID). | 3–5 days after contract (HMAC-signed REST, sandbox at api.sandbox.evrotrust.com). Onboarding time: unknown (sales-led). | Yes (business contract; vendor number + API key). | Not OIDC: a proprietary REST flow. Only for people with an Evrotrust profile. Evrotrust eID is Bulgaria's notified eID scheme. [Evrotrust notified scheme] |
| **D. B-Trust (BORICA) Signing API** | Authentication / signing / identification through B-Trust Mobile. Relying party gets a relying-party ID and a mutual-TLS client certificate from BORICA. [B-Trust developers] [B-Trust remote identification spec] | Not published; contract. | Similar to C. | Yes (contract). | Proprietary API, no OIDC found. |
| **E. e-Auth (state SAML)** | ЕГН (`personIdentifier`), names, email, phone, birth data. [eAuth IdP metadata] | — | — | **No route found** for a private site. | Would force us to receive the ЕГН on every login. |
| **F. BG Wallet (EUDI)** | PID: names, date of birth, nationality; selective disclosure (we can ask for names only). | Free for citizens; relying-party terms unpublished. | Unknown until the "Разработчици" docs ship. | Later (registration as wallet relying party under eIDAS 2). | Rollout Jan–Mar 2027 per roadmap; would replace A/C for identity, and with a Bar attestation would replace the register lookup too. |

### Combining with the register

`verified = qualified identity name ≈ name the register lists under the number given`

- **Advocates:** one POST to bar-register.bg for the „личен номер“, as `check-bar-register.py`
  does now; it returns the name(s) under that number. Also confirms the entry is listed (the
  register is the authority on who is "вписан").
- **Notaries:** notary-chamber.bg's notaries search accepts the notary number
  (`field_notary_id_value`) and names. [notary-chamber.bg notaries]
- **Magistrates, academics:** no lookup by number; keep the maintainer check, but the person
  is already proven by КЕП, so the maintainer only checks "this name is a judge / is on НАЦИД".
- **Name matching:** certificates often carry the name in Latin; compare after transliterating
  the register's Cyrillic name with the official Bulgarian streamlined system, and require
  every name in the certificate to appear in the register entry. Namesakes are the residual
  risk (same full name, both lawyers): the number must still match, so an impostor would need
  a КЕП in the real lawyer's exact name.

### Personal data and GDPR

- **Never stored, never published:** the ЕГН. In option A/B it arrives inside the certificate
  (`PNOBG-…`); the verifier reads only the name fields and discards the certificate and the
  uploaded file after the check (in memory, no disk, no logs). Options C and F let us *not
  request* it at all (Evrotrust `includes: { names }`; wallet selective disclosure). Option E
  cannot avoid it.
- ЕГН processing is restricted (GDPR Art. 87 lets Member States set conditions for national
  identification numbers); the design above means we do not process it beyond the transient
  read inside the certificate parser. State that plainly in the privacy note.
- **What we keep** stays as today (REVIEW-LAWYERS §4): pseudonym `L-…` = HMAC of route +
  register number, route, date, how checked, name only with opt-in. The register number and
  name go to the team mailbox only (or nowhere, when the check is automatic).
- **Basis:** consent (Art. 6(1)(a)), as now. Data minimisation (Art. 5(1)(c)) is met better
  than today: no email address is needed at all for the КЕП path (optional, for contact).
- The certificate is already disclosed by the lawyer to everyone they sign for; reading it is
  ordinary signature validation. Note it in the records of processing.

## 3. Recommendation

### Launch (10.1.2027): „Вход с КЕП“ (option A), email path kept as fallback

- The lawyer fills name, register, number (email optional), downloads a one-line statement
  generated for them (draft, for the owner's review: „Аз, <име>, съм вписан в <регистър> под
  № <номер> и отговарям в koigonapisa.bg. Код: <код>, <дата>.“), signs it with their КЕП in whatever tool they use for
  ЕПЕП (desktop signer for a token, or the Evrotrust / B-Trust app), and uploads the signed
  file. The server checks the signature and the register, starts the 180-day session and files
  the waiting verdict, **in the same request**. No email to the lawyer, so **SES production
  access is not needed**. (The team notification still works in the SES sandbox, which allows
  sending to verified addresses: verify the team mailbox. [AWS SES production access])
- Advocates and notaries whose name matches the register are verified automatically, with no
  maintainer step and no public issue carrying their number (the server does the one lookup,
  not CI). Others go to the maintainer as now, already identity-proven.
- Realistic in the time left only if kept narrow: accept **CAdES (.p7s, attached or detached)
  and PAdES (signed PDF)**; trust only the Bulgarian Trusted List's qualified CAs at first
  (covers all Bulgarian КЕП; add the EU LOTL later for foreign-registered lawyers).
- Risk: a lawyer without a КЕП (rare among practising advocates) keeps the email path.

### Later (2027)

1. **Q1 2027:** mutual-TLS sign-in on a small separate container app (`kep.` subdomain,
   option B) for token users: one click, no file. Optional.
2. **Q1–Q2 2027:** ask Evrotrust and BORICA for relying-party terms; if fees are small, add
   „Вход с Evrotrust / B-Trust“ (C/D) by email or phone, names only. Push confirmation, no
   file; still matched against the register.
3. **2027:** write to the Висш адвокатски съвет: (a) permission for the one-lookup-per-lawyer
   register check, or better a minimal verification endpoint (number + name → active yes/no);
   (b) whether the Bar plans an "advocate" attestation for BG Wallet under eIDAS 2 Art. 45e /
   Annex VI. Same letter to the Нотариална камара.
4. **When BG Wallet onboards relying parties** (rollout Jan–Mar 2027; developer docs pending):
   accept the PID (names only) as another identity proof; when a Bar attestation exists, accept
   it as the proof of status and retire the register lookup for that route.

## 4. Proposed design, mapped onto the existing code

Built (option A) on this branch for launch; docs/REVIEW-LAWYERS.md §3 describes what is checked.
Differences from the sketch below: the trusted list is `apps/web/data/kep-trusted-list.json`
(script `scripts/update-trusted-list.py`, which also verifies the LOTL and the Bulgarian list's
XML signatures), the registry value is `by: "kep"` only (anything not auto-verified goes to the
existing maintainer approval), and the statement step lives inside the answer form
(`components/lawyer/kep-step.tsx`) rather than a separate page.

**`apps/web/lib/lawyer.ts`**
- `IdentityInput.email` optional when the identity is proved by КЕП (still required for the
  email path).
- `RegistryRecord.by` and `StoredLawyer.by`: add `"kep"` (КЕП + automatic register match)
  and `"kep-maintainer"` (КЕП-proven, status checked by a maintainer). Keep `"register"` and
  `"maintainer"` for the email path.
- `registryIssue`: wording for the new `by` values; never a number unless opted in (the
  automatic check no longer needs the number in a public issue).
- `ROUTE_REGISTER_URL.notary = "https://notary-chamber.bg/bg/notaries"`.
- New pure helper `namesMatch(certName, registerName)` (Cyrillic/Latin transliteration,
  every certificate name in order in the register name), tested with fixtures.

**New `apps/web/lib/lawyer-kep.ts`** (server-only)
- `kepChallenge(identity)`: the statement text + nonce, sealed with `seal(…, "kep", secret, 1h)`
  (reuses `lawyer-crypto.ts`).
- `verifyKep(file, challenge)`: parse CMS / PAdES (pkijs or similar), check the signature
  covers the challenge text, chain to a CA in `apps/web/data/qtsp-bg.json`, `QcCompliance`
  QC statement, validity at signing time, revocation (OCSP, else CRL); return **only**
  `{ name }`. Certificate, `serialNumber` and file are discarded; nothing logged.
- `registerLookup(route, number)`: TypeScript port of `scripts/check-bar-register.py`
  (advocates) and the notary-chamber search (notaries); returns `listed: boolean`.

**New `scripts/update-qtsp-roots.py` + workflow**: reads `https://crc.bg/files/_en/TSL_BG.xml`
(the Trusted List the EU LOTL points to), writes the qualified CA certificates to
`apps/web/data/qtsp-bg.json`; weekly on Actions, commit on change.

**`apps/web/app/[locale]/za-yuristi/`**
- `proverka/[id]` form: two choices for the first answer, „Подпишете с КЕП“ (default) and
  „Потвърдете по имейл“ (existing).
- New `kep/page.tsx`: download the statement, upload the signed file, result.
- `actions.ts`: new `submitKep(prev, form)`: unseal the challenge, `verifyKep`, then
  `lawyerId(route, number)` (unchanged pseudonym, so lawyers who used email keep their id),
  `startSession`, `registerLookup` → file `registryIssue({ by: "kep" })` or email the team for
  `kep-maintainer` (team mailbox only), then `fileVerdict` for the waiting answer. Rate-limit
  per IP as `mailLimiter`. `submitVerdict` and `confirmEmail` unchanged.

**`scripts/collect-reviews.py`, `pipeline/src/murtvi/lawyers.py`**: accept the new `by`
values in `data/reviews/lawyers.json`; counting rules unchanged (any non-revoked registry entry
counts). `verify-lawyers.yml` stays for the email path only.

**`docs/REVIEW-LAWYERS.md`**: §1 step 4 and §3 add the КЕП route; §6 privacy note: "your КЕП
certificate is checked and discarded; we read only your name; your ЕГН is never stored".

**Owner setup:** nothing new beyond today's secrets; SES production access becomes optional
(needed only for the email fallback). Verify the team mailbox in SES so the team notification
works in the sandbox.

## 5. Card sign-in with no document (built 24.12.2026)

Owner, 24.12.2026: a lawyer with a card or USB token clicks „Вход с КЕП“, picks the certificate,
types the PIN and is signed in. No PDF.

**What Azure offers** (read 24.12.2026, [Azure ACA client certificates], page updated 30.06.2025):
`ingress.clientCertificateMode` is `ignore`, `accept` or `require`; with `accept` or `require` the
ingress (Envoy) passes the certificate to the app in `X-Forwarded-Client-Cert`, as
`Hash=<SHA-256>;Cert="<PEM>";Chain="<PEM>…"`. It accepts any certificate, self-signed included:
the app must check the chain. The setting is per app, set by an ARM PATCH (not a CLI flag). The
page does **not** say whether a header the client sends itself is removed.

**Found 25.12.2026, live:** the ingress's CertificateRequest names 218 acceptable CAs (Envoy's
default bundle: A-Trust, FNMT, E-Tugra...), no Bulgarian one, and nothing in Container Apps changes
that list. Browsers offer only certificates issued under a listed CA, so Chrome showed no picker and
failed with `ERR_BAD_SSL_CLIENT_AUTH_CERT` for an Evrotrust card; curl, which does not filter, had
passed. The gateway now terminates TLS itself on Azure Container Instances with an empty CA list
(docs/runbook-kep-gateway.md §0); the header shape and every check below stay.

**Design**

- **Its own app and subdomain.** The mode is per app, so `accept` on the site would show a
  certificate picker to every visitor with a card in the reader. A second container app,
  `koigonapisa-kep` on `kep.zakon.alethialabs.io`, with `require`; scale to zero (runbook:
  docs/runbook-kep-gateway.md). It is a 60-line Node server (`kep-gateway/server.ts`) around
  `apps/web/lib/kep-tls.ts`, run with Node 24's type stripping: two npm packages, no build.
- **Same checks as a signed file**, steps 4–8 (`lib/kep-cert.ts`, shared): chain to a granted
  CA/QC service of the Bulgarian Trusted List (intermediates from the header's `Chain`), valid
  now, key usage, QcCompliance + QcType esign, a named holder, OCSP „good“. The TLS handshake
  proves the browser holds the key.
- **The header.** Exactly one element, else refused: Envoy either replaces a client's header or
  appends its own element after it, so a forged header shows up as a second element. Two header
  lines (Node joins them) count as two. `Hash`, when a SHA-256 digest, must match `Cert`. The
  runbook's check confirms on the live ingress that a client's header never arrives alone.
- **Handing over** (no shared state between the apps):
  1. the site seals a fresh code twice: `r` for the gateway (`KEP_GATEWAY_SECRET`) and `s` for
     itself (`LAWYER_SECRET`, with the form's details and the waiting answer), binds the code to
     the browser in the sealed `kn_kep` cookie (as the file route does) and sends the browser to
     `https://kep.…/?r=…&s=…`;
  2. the gateway checks the certificate and seals its answer `a` (2 minutes): the code, the
     name, the CA, and the subject's serialNumber, which leaves the gateway only inside `a`
     (AES-256-GCM, a key the browser doesn't have). A page with a strict CSP posts `s` and `a`
     to `/api/lawyer/kep-tls`;
  3. the site accepts the POST only from the gateway's origin, opens `a` with the gateway's key,
     requires the same code in `a`, `s` and the cookie, uses the code once (and deletes the
     cookie), computes `personKey` and goes on exactly as after a signed file (register lookup,
     `kepSignIn`, registry issue, waiting answer). A returning lawyer presses „Вход с КЕП“ with
     no form: the holder key finds their registry entry.
  The site never reads `X-Forwarded-Client-Cert`; only `a` counts, and only the gateway can seal
  one. The gateway's secret is separate from `LAWYER_SECRET`, so the gateway can't forge
  sessions, approval links or pseudonyms.
- **The header, strictly** (after the security review): `Hash` is required and must be the
  certificate's SHA-256; only Envoy's keys are accepted; a value is bare or quoted once with no
  quote or backslash inside, so a client's own element can't swallow the comma before the
  ingress's. Intermediates must be CAs allowed to sign certificates.
- **The gateway page** sends `Referrer-Policy: strict-origin`, not `no-referrer`: under
  `no-referrer` browsers post with `Origin: null`, which the main site refuses.
- **Replays across replicas.** Codes are refused a second time per instance; across instances a
  replay still needs the victim's browser cookie (deleted on use) within 2 minutes.
- **Kept:** the signed-file route for cloud КЕП (Evrotrust, B-Trust Mobile), which can't do TLS
  client authentication, and for anyone whose browser can't present the card.
- **Precedent:** Bulgarian e-government portals (НАП, НОИ, Агенция по вписванията) have signed
  people in with a КЕП by TLS client authentication for years, so the qualified certificates on
  the cards are usable for it. Not yet tested here with a real card from each provider; the tests
  use the generated certificates of `tests/fixtures/kep`.
- **Risks:** a browser shows a TLS error page if the lawyer cancels the picker (the
  `no-certificate` message covers the case where it sends none); a card whose certificate lacks
  digitalSignature/nonRepudiation or the QC statements is refused like a file signed with it.

## Sources (read 23.12.2026)

- [bar-register.bg] Единни адвокатски регистри: https://bar-register.bg ; search form https://bar-register.bg/search
- [ЕПЕП manual] Единен портал за електронно правосъдие, user manual (registration with КУКЕП; advocate role checked against the Единен регистър на адвокатите): https://ecase.justice.bg/help/epep-manual-public.pdf
- [eAuth IdP metadata] https://eauth.egov.bg/tfauthbe/saml/metadata/idp
- [eAuthV2 source] https://github.com/governmentbg/eAuthV2 (README, last push 18.08.2026)
- [МИЦТ] Министерство на иновациите и цифровата трансформация, information systems (eAuth): https://midt.gov.bg/en
- [ПИТАЙ answer 09.01.2026] Platform for access to public information, request 18008 (eAuth described as SSO for e-government; various eID means): https://pitay.government.bg/application/18008/view
- [notary-chamber.bg] https://notary-chamber.bg/bg ; notaries search https://notary-chamber.bg/bg/notaries
- [e-Justice Find a lawyer] https://e-justice.europa.eu/topics/find-legal-professional/lawyers/general-information-and-terms-and-conditions_en (page updated 20.03.2026)
- [CCBE ID card] https://www.ccbe.eu/actions/ccbe-id-card/
- [CCBE 2012 tech choices] https://www.ccbe.eu/wp-content/uploads/2026/09/EN_ITL_20120201_Technological_choices_of_CCBE_in_the_electronic_identification_of_EU_lawyers.pdf
- [wallet.gov.bg] BG Wallet: project and roadmap https://wallet.gov.bg/bg/project ; FAQ https://wallet.gov.bg/bg/faq ; ecosystem https://wallet.gov.bg/bg/ecosystem
- [Reg. 2024/1183] eIDAS 2 (Art. 5b, 5f, 45e, Annex VI): https://eur-lex.europa.eu/eli/reg/2024/1183/oj ; implementing regulation on attestations of attributes (EU) 2025/1569: https://eur-lex.europa.eu/eli/reg_impl/2025/1569/oj
- [Evrotrust e-Authentication] https://docs.evrotrust.com/docs/e-authentication
- [/document/auth/online] https://docs.evrotrust.com/reference/document-auth-online
- [/document/doc/identification] https://docs.evrotrust.com/reference/document-doc-identification ; authorization (vendor number + API key from Evrotrust) https://docs.evrotrust.com/reference/authentication-1
- [Evrotrust eID] https://evrotrust.com/business/electronic-identification-eid/
- [Evrotrust notified scheme] https://evrotrust.com/blog/breaking-boundaries-evrotrust-receives-notified-eid-scheme-status
- [B-Trust developers] https://www.b-trust.bg/en/services/developers
- [B-Trust remote identification spec] https://www.b-trust.bg/attachments/BtrustPrivateFile/133/docs/6-CQES-Signing-API-Remote-Identification-EN.pdf
- [eID Easy Evrotrust] https://www.eideasy.com/supported-methods/evrotrust-eid ; [eID Easy pricing] https://www.eideasy.com/pricing
- [Trinsic Evrotrust] https://docs.trinsic.id/docs/evrotrust
- [BG Trusted List] Communications Regulation Commission, TSL (as listed in the EU LOTL https://ec.europa.eu/tools/lotl/eu-lotl.xml): https://crc.bg/files/_en/TSL_BG.xml (issued 21.12.2026)
- [ETSI EN 319 412-1] Certificate profiles, natural-person semantics identifier (`PNO` + country): https://www.etsi.org/deliver/etsi_en/319400_319499/31941201/
- [Azure ACA client certificates] https://learn.microsoft.com/en-us/azure/container-apps/client-certificate-authorization
- [AWS SES production access] https://docs.aws.amazon.com/ses/latest/dg/request-production-access.html

Not verified from primary text (EUR-Lex refused automated reads): the exact wording of eIDAS 2
Annex VI and Art. 45e; the summary above follows the Regulation as published. Provider prices
(Evrotrust, BORICA, eID Easy) are not published and were not requested.
