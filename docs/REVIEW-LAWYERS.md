# Lawyers verify findings

The kernel proves that a finding follows from the facts we read. Only a lawyer can say whether
we read them right. This is how a practising lawyer checks one finding on the site, how we know
who they are, and when a finding becomes **„Потвърдено от юрист“**.

Issues: #61 (onboarding and adjudication), #62 (κ and precision), #53 (lawyer pilot), #66 (the
top-10 report needs two lawyer confirmations per item).

## 1. What the lawyer does

1. On any finding page, **„Проверете като юрист“** opens `/za-yuristi/proverka/<finding id>`.
   The queue on `/za-yuristi` leads to the same pages.
2. One page holds everything needed:
   - the finding in plain Bulgarian and the question „Вярно ли е това към <дата>?“;
   - the citing provision's text **as it stood on that day**, with the citation marked;
   - the cited provision's **history**: every version, its status, and the ДВ issue that
     enacted, amended, renumbered, repealed or voided it, linked to dv.parliament.bg;
   - the **machine check**: the kernel theorem's statement and name;
   - the sources (ДВ, КС) behind each fact.
3. The answer is one of **вярно**, **невярно**, **не мога да преценя**. Optional: a note (public)
   and a sharper legal reading:

   | key | „Правна оценка“ |
   |---|---|
   | `obsolete-harmless` | Остаряла препратка, но безвредна |
   | `implicit-amendment` | Има мълчаливо изменение |
   | `redirect-clause` | Спасява я разпоредба за пренасочване |
   | `deliberate` | Препратката е умишлена |
   | `drafting-error` | Грешка при изписването, лесна за поправка |
   | `reading-error` | Препратката е прочетена грешно |
   | `other` | Друго (в бележката) |

   A lawyer with a conflict of interest (drafted the provision, litigates under it now, or advises
   the body that proposed it) ticks the box; the answer is kept and never counted.
4. **First time only:** name, register, register number, consent to the privacy note, and, if
   they like, „Покажете името ми на сайта“. Then one of two proofs:
   - **КЕП (default).** The site shows a short statement with a fresh code (as PDF and as text).
     The lawyer signs it with their qualified electronic signature (the one they use for ЕПЕП:
     token, card or the Evrotrust / B-Trust app) and uploads the signed file. The site checks it
     (§3). If the register lists exactly that full name under the number, they are signed in
     for 180 days at once and the waiting answer is filed. Otherwise nothing is filed and no
     session opens: a maintainer checks (§3), and the answer waits in the approval link. An
     email address is optional for advocates and notaries, required for the others.
   - **КЕП on a card or USB token, no file.** „Карта или USB токен“: the browser goes to
     `kep.<site>`, asks for the certificate and the PIN, and comes back signed in, with the same
     checks and the same register step as a signed file (docs/research-lawyer-auth.md §5). A
     returning lawyer uses „Вход с КЕП“ on /za-yuristi. Shown only when the gateway is set up
     (docs/runbook-kep-gateway.md).
   - **Email (fallback).** We email a link (valid 24 hours). The link opens a page with one
     button (a POST, so mail scanners that open links change nothing). The button only tells the
     team: an email proves access to a mailbox, not who holds a register number. A maintainer
     checks (§3); on approval the waiting answer is filed and the lawyer gets a sign-in link
     (7 days) that signs them in for 180 days.
5. From then on an answer is one click: it is filed at once.

## 2. When a finding is „Потвърдено от юрист“

Counted: verdicts of **verified** lawyers (§3), without a declared conflict, given on the reading
the export still has (§4). Each lawyer's **latest** verdict counts once; „не мога да преценя“
counts for neither side.

- **No dispute:** two confirmations → **confirmed**. Fewer → open.
- **A dispute** (a „невярно“ while someone said „вярно“): the finding is **contested** and goes to
  a **third lawyer**, as in review/README.md §5. The site shows the next lawyer who has not
  answered that finding both sides, with their notes, and marks their answer as an
  adjudication. It decides:
  - the third lawyer says „вярно“ → confirmed (there are two confirmations now);
  - says „невярно“ → **disputed**: the dispute is upheld. A maintainer handles it as a
    correction (entry in /popravki, fix, regression test; METHODOLOGY §7).
  - A dispute filed after an adjudication reopens it: it waits for another third lawyer.
- Two disputes and no confirmation → disputed.
- An adjudication counts only from a lawyer whose first answer on the finding it is.

A **confirmed** finding becomes „Потвърдено от юрист“ (`tier: proven`) in the next export when the
kernel checks it (every finding of a kind the kernel models), it is not a member inside a range
(those are signals by design) and it rests on no AI-applied step (docs/AI-STEPS.md). Every
finding with a counted verdict gets `lawyers` in the export: status, counts, the pseudonymous
ids, and the names of the confirming lawyers who opted in. AI review never makes a finding
„Потвърдено от юрист“.

The rule is `pipeline/src/murtvi/lawyers.py` (`decide`), applied by
`pipeline/src/murtvi/export/lawyerreview.py`; the site uses a line-for-line port
(`apps/web/lib/lawyer.ts`) for the queue and the third-lawyer view. Both are tested on the same
cases (`pipeline/tests/fixtures/lawyers/cases.json`).

## 3. Who counts as a lawyer

A lawyer gives a register and the number it lists them under:

| route | register | check with a КЕП | check with email |
|---|---|---|---|
| `advocate` | Единен регистър на адвокатите, Висш адвокатски съвет (bar-register.bg) | site, at sign-in | maintainer |
| `magistrate` | Висш съдебен съвет | maintainer | maintainer |
| `notary` | Нотариална камара (notary-chamber.bg) | site, at sign-in | maintainer |
| `academic` | Регистър на академичния състав, НАЦИД | maintainer | maintainer |

- **КЕП check** (`apps/web/lib/lawyer-kep.ts`, in memory, nothing logged or kept). The upload is
  accepted only if all of this holds, else it is refused with the reason:
  1. at most 5 MB; a CMS signature (.p7s: attached or detached; DER, PEM or base64) over the
     statement, or a PDF with exactly one signature (PAdES) whose byte range covers the whole
     file (nothing after it);
  2. the signed content is **exactly** the statement for this sign-in: its code, name, register,
     number and expiry come from a token sealed with `LAWYER_SECRET` (30 minutes), and the code
     is bound to the browser that asked for it (a sealed cookie). For a PDF: either our exact PDF
     with only a signature appended (no page, content, font or object of ours touched:
     `signatureOnlyUpdate`), or, when the signing tool re-saved the file (rewritten, object
     streams, recompressed), a document whose pages show the statement's lines, code included,
     read by PDF.js with scripts and fonts off and a 10 s limit (`pdfShowsStatement`);
  3. the CMS signature verifies, signed attributes and message digest included;
  4. the signer's certificate chains, signature by signature (intermediates only from the
     file), to a CA that the **Bulgarian Trusted List** lists as a granted „CA/QC“ service for
     e-signatures. The list is `apps/web/data/kep-trusted-list.json`, written weekly by
     `.github/workflows/trusted-list.yml` (`scripts/update-trusted-list.py`): it checks the EU
     LOTL's XML signature against the Commission certificates pinned in
     `scripts/data/lotl-signers.pem`, then the Bulgarian list's signature against the
     certificates the LOTL names for it;
  5. every certificate in the chain is valid now, the signer's also at the claimed signing time,
     and that time falls inside the sign-in's window;
  6. the signer's key usage allows signatures (digitalSignature or nonRepudiation), and it is
     not a CA;
  7. the certificate is qualified for e-signatures: QC statements QcCompliance and QcType esign
     (a qualified seal is refused);
  8. it is not revoked: the CA's OCSP responder says „good“, in an answer signed by the CA or its
     delegated responder, about this certificate, and fresh. No answer refuses the sign-in.
     This is the only request the check makes, and only after 1–7 hold: to the http(s) URL in
     the validated certificate, on a default port, never to a private, loopback, link-local or
     IPv4-carrying IPv6 address (mapped, compatible, 6to4, NAT64, Teredo; `lib/safe-fetch.ts`),
     sent to the very address checked (no second DNS answer), no redirects, 10 s, at most 64 KB.
     An answer signed by the CA itself with no certificate attached is checked with the CA's key.

  **Replays.** A code is refused a second time on the same server instance. Across instances no
  shared store is needed: a replay needs the same browser's sealed cookie (deleted on success)
  within the same 30 minutes, and it is idempotent: the same certificate and number give the
  same pseudonym and session, a second registry issue changes nothing (the first check stands)
  and a second verdict issue is the same lawyer's latest answer, counted once.

  The file goes to its own route, `POST /api/lawyer/kep` (same origin only; the body is read with
  a 5 MB + 64 KB cap before parsing), so server actions keep Next's 1 MB limit. Rate limits for
  the sign-in (КЕП and email) count by the address the Azure ingress appended to
  X-Forwarded-For (the last entry), which a client can't forge.

  From the certificate the site reads only the holder's name, the fuller of CN and givenName +
  surname; never the serialNumber, which carries the ЕГН (`PNOBG-…`). A certificate that names a
  pseudonym (2.5.4.65) is refused. The name typed in the form must be the КЕП's (Cyrillic and
  Latin are compared by the official transliteration, `lib/lawyer-names.ts`). A re-saved PDF's
  text is read only now, after signature, chain, qualification and key usage have passed, by
  PDF.js in a worker thread (128 MB heap, terminated after 10 s).

  **Who may then act under the number** (`kepSignIn` in `lib/lawyer.ts`). The pseudonym is the
  register number's, so a session under it is opened only when:
  - the number is already verified for this very person: the registry keeps `holder`, a keyed
    HMAC (its own key derived from `LAWYER_SECRET`, `personKey`) of the certificate's personal
    number (subject serialNumber, `PNOBG-…`) and the holder's name. It is computed in memory
    during the check; the ЕГН itself is never logged, stored or returned, and nobody can test a
    guessed ЕГН against the hash without the secret. A namesake has another number, so another
    key; a certificate without a serialNumber is never „the same person“. Or
  - **one register lookup** (`lib/lawyer-register.ts`; two hosts fixed in the code, redirects
    may not leave them, pages over 2 MB are not read) lists exactly this full name, all three
    names in order, under the number, as a practising advocate (bar-register.bg, by „личен
    номер“) or a notary (notary-chamber.bg, by number). Two of three names never pass: a
    namesake could share them. The site files a public `lawyer-registry` issue with `by: kep`,
    the pseudonym, the route, `holder`, and the name only if opted in.

  Anything else (a mismatch, a register that does not answer, a number verified for someone
  else, magistrates and academics) opens **no session** and files **nothing**: the team gets the
  maintainer check below, with the КЕП's name and the register's answer, and the answer waits
  sealed in the approval link.

- **Maintainer check** (the email path, and every КЕП sign-in the register did not confirm):
  the team gets a private email with the details and an approval link; a number already
  verified for someone else is flagged in the subject and the text. The maintainer looks the
  person up in the public register and confirms with the lawyer through the contact details the
  register lists, then opens the link, enters the address they confirmed that way (optional)
  and presses „Да, вписан е“. The site files the public `lawyer-registry` issue (`by:
  maintainer`, the pseudonym, the route, `holder` for a КЕП, the name if opted in), files the
  answer that waited, and sends the sign-in link only to the address the maintainer entered,
  never to the one typed in the form.
- **The email path can't claim a verified number.** For a number already in the registry the
  form and the email link answer „Влезте с КЕП“ and send nothing.
- **No CI check counts.** `by: register` (a typed name and number that CI found in the register)
  proves nobody's identity: the site no longer files it, and `collect-reviews` counts only
  `by: maintainer` and `by: kep`. A verdict counts only for an id in that registry.
- **Revoking:** add the label `revoked` to any of the lawyer's `lawyer-registry` issues. Their
  verdicts stop counting at the next collection.

A lawyer is never signed in under a register number before that number is verified for them;
an answer given before that is filed only on approval.

## 4. Storage

There is no database. Everything public goes through GitHub issues filed by the site's own
token (`GITHUB_REVIEW_TOKEN`, as the open review form does), and the daily
`collect-reviews` job turns them into files in git:

| What | Where | Public? |
|---|---|---|
| Verdict: finding, answer, legal reading, note, pseudonym, fingerprint | issue labelled `lawyer-verdict` → `data/reviews/lawyer-verdicts.json` | yes, CC0 |
| Verified lawyer: pseudonym, route, date, how checked, name if opted in | issue labelled `lawyer-registry` → `data/reviews/lawyers.json` | yes, CC0 |
| κ, per-kind precision (Wilson 95%), statuses, legal readings | `review/rounds/lawyers/score.json` (`murtvi review lawyers`) | yes, CC0 |
| Name, register, number, email, the opt-in | the team's mailbox only (`REVIEW_NOTIFY_TO`), and only when a maintainer must check | no |
| The signed file, the certificate, the ЕГН in it | nowhere: read in memory during the check | no |
| Session | a sealed cookie holding the pseudonym, 180 days | no |

- `collect-reviews` counts only issues whose author is the site's login (repository variable
  `REVIEW_BOT_LOGIN`); anyone else's issue with the same marker is ignored.
- **Pseudonym:** `L-` and ten hex digits of an HMAC (key: `LAWYER_SECRET`) of the route and the
  register number. One lawyer gets one id on every device, so two confirmations can't come from
  one person; nobody can work back from the id to the number. Never rotate the secret: every id
  would change.
- **Fingerprint:** each verdict carries the hash the AI review uses (the citing text on the day,
  the target's versions, kind and target). When the export's reading changes, the verdict stops
  counting and the finding comes back to the queue.
- **Sessions** are sealed with the purpose `session-v2`: sessions opened by the email link before
  this rule (when it signed in before any check) no longer open.
- **Tokens:** the email link, the approval link, the КЕП statement's token, its browser binding
  and the session cookie are AES-256-GCM sealed with `LAWYER_SECRET`, each with its purpose and
  expiry, so the personal data in them is unreadable in logs and can't be forged.

## 5. Owner setup

Nothing new on Azure beyond settings on the existing container app. Three things to add:

1. **`LAWYER_SECRET`**: a random value of at least 32 characters, as a secret on the container
   app. Generate it once and never change it (§4):
   ```
   az containerapp secret set -g koigonapisa -n koigonapisa --secrets lawyer-secret="$(openssl rand -hex 32)"
   az containerapp update -g koigonapisa -n koigonapisa --set-env-vars LAWYER_SECRET=secretref:lawyer-secret
   ```
2. **Email** (for the team's notices, and for lawyers who choose the email link) through Amazon SES (the SDK the review form already uses): verify the sending
   domain or address in SES (eu-central-1), create an IAM user limited to `ses:SendEmail`, and
   set on the container app:
   `SES_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` (as secrets), `LAWYER_MAIL_FROM`
   (e.g. `koigonapisa.bg <yuristi@koigonapisa.bg>`), `REVIEW_NOTIFY_TO` (the team mailbox that
   receives the private details and the approval links). In the SES sandbox, verify the team
   mailbox: the КЕП sign-in then works fully, since it emails only the team. Lift the sandbox
   only for the email fallback (lawyers' own addresses).
3. **Repository variable `REVIEW_BOT_LOGIN`**: the GitHub login that owns
   `GITHUB_REVIEW_TOKEN` (today the issues of /pregled come from `bobikenobi12`, which is the
   default). The token needs Issues: read and write on this repository, as now.

Until 1 is set (and the GitHub token), the form says „Проверката от юристи още не е включена“
and sends nothing; without 2 the КЕП sign-in still works, but cases for a maintainer reach nobody.
The trusted list refreshes itself (`trusted-list` workflow, Mondays). When the Commission rotates
its LOTL keys, the job follows the pivot LOTLs the LOTL lists, each verified with keys already
trusted (an offline self-test of this runs on every change to the script). If the refresh fails
anyway, the job opens an issue and the site keeps the last good list; once that list is past its
own next-update date, the server logs a warning on each start's first КЕП sign-in. Update
`scripts/data/lotl-signers.pem` from the Official Journal only if the pivots can't be followed.

### How lawyers sign (shown on /za-yuristi, „Как да подпишете“)

- USB token or card: sign the PDF in Adobe Acrobat Reader or Foxit, or sign the text file with the
  provider's tool (e.g. B-Trust BISS), which writes a .p7s; upload that.
- Cloud КЕП (Evrotrust, B-Trust Mobile): sign the PDF in the app, upload the signed PDF.
- Fallback for any tool the check refuses: sign the .txt and upload the .p7s.

These routes follow the formats the check accepts; they were tested with generated test
certificates and PDFs re-saved like a signing tool would (`tests/fixtures/kep/make.py`), not yet
with each vendor's tool and a real КЕП. The register parsers are tested on the markup the two
registers served for one real search each (`tests/fixtures/registers`, people replaced).
`LAWYER_DRY_RUN=<dir>` (preview and local only, never production) writes mails and issues as
files instead of sending them; the preview workflow walks the whole flow that way.

## 6. Privacy note (shown on /za-yuristi)

Minimum data: name, register, number, and an email if given. They reach the team by email (only
when a maintainer must check) and are never published. The number is checked in the public
register, by hand or by one automatic search for that lawyer. With a КЕП, the signature is
checked and only the name is taken from it; the signed file, the certificate and the ЕГН in it
are not kept. To recognise the same person next time we keep only a keyed hash of the personal
number in the certificate (and the name), never the number itself. Public: the answer, the note and the pseudonym; the name only with consent. The
CC0 data has no personal data. The cookie holds only the sealed pseudonym. Deletion: reply to
our email; the answers stay under the pseudonym. Controller: Alethia Labs; basis: consent
(GDPR Art. 6(1)(a)).
