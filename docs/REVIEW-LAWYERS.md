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
4. **First time only:** name, register, register number and email, consent to the privacy note,
   and, if they like, „Покажете името ми на сайта“. We email a link (valid 24 hours). The link
   opens a page with one button (a POST, so mail scanners that open links change nothing). The
   button signs them in for 180 days and files the answer that was waiting.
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

| route | register | check |
|---|---|---|
| `advocate` | Единен регистър на адвокатите, Висш адвокатски съвет (bar-register.bg) | CI or maintainer |
| `magistrate` | Висш съдебен съвет | maintainer |
| `notary` | Нотариална камара | maintainer |
| `academic` | Регистър на академичния състав, НАЦИД | maintainer |

- **CI check** (advocates who agreed to be named): the site files a public issue labelled
  `lawyer-registry` with the name and the number (both public already, in the register).
  `.github/workflows/verify-lawyers.yml` runs `scripts/check-bar-register.py` for that one entry:
  one search on bar-register.bg for that „личен номер“, then checks that the name is listed
  under it. It labels the issue `register-ok` or `register-mismatch` and comments. It reads
  nothing else, never pages through the register, and keeps nothing but the label.
- **Maintainer check** (everyone else, and any `register-mismatch`): the team gets a private
  email with the details and an approval link. The maintainer looks the person up in the
  public register, opens the link and presses „Да, вписан е“. The site files a public
  `lawyer-registry` issue with the pseudonym and the route only (and the name, if they opted in).
- **Revoking:** add the label `revoked` to any of the lawyer's `lawyer-registry` issues. Their
  verdicts stop counting at the next collection.

A lawyer who is not yet verified can answer; their answers count once they are.

## 4. Storage

There is no database. Everything public goes through GitHub issues filed by the site's own
token (`GITHUB_REVIEW_TOKEN`, as the open review form does), and the daily
`collect-reviews` job turns them into files in git:

| What | Where | Public? |
|---|---|---|
| Verdict: finding, answer, legal reading, note, pseudonym, fingerprint | issue labelled `lawyer-verdict` → `data/reviews/lawyer-verdicts.json` | yes, CC0 |
| Verified lawyer: pseudonym, route, date, how checked, name if opted in | issue labelled `lawyer-registry` → `data/reviews/lawyers.json` | yes, CC0 |
| κ, per-kind precision (Wilson 95%), statuses, legal readings | `review/rounds/lawyers/score.json` (`murtvi review lawyers`) | yes, CC0 |
| Name, register, number, email, the opt-in | the team's mailbox only (`REVIEW_NOTIFY_TO`) | no |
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
- **Tokens:** the email link, the approval link and the cookie are AES-256-GCM sealed with
  `LAWYER_SECRET`, each with its purpose and expiry, so the personal data in an email link is
  unreadable in logs and can't be forged.

## 5. Owner setup

Nothing new on Azure beyond settings on the existing container app. Three things to add:

1. **`LAWYER_SECRET`**: a random value of at least 32 characters, as a secret on the container
   app. Generate it once and never change it (§4):
   ```
   az containerapp secret set -g koigonapisa -n koigonapisa --secrets lawyer-secret="$(openssl rand -hex 32)"
   az containerapp update -g koigonapisa -n koigonapisa --set-env-vars LAWYER_SECRET=secretref:lawyer-secret
   ```
2. **Email** through Amazon SES (the SDK the review form already uses): verify the sending
   domain or address in SES (eu-central-1), create an IAM user limited to `ses:SendEmail`, and
   set on the container app:
   `SES_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` (as secrets), `LAWYER_MAIL_FROM`
   (e.g. `koigonapisa.bg <yuristi@koigonapisa.bg>`), `REVIEW_NOTIFY_TO` (the team mailbox that
   receives the private details and the approval links). Ask AWS to lift the SES sandbox, or
   lawyers' own addresses will be refused.
3. **Repository variable `REVIEW_BOT_LOGIN`**: the GitHub login that owns
   `GITHUB_REVIEW_TOKEN` (today the issues of /pregled come from `bobikenobi12`, which is the
   default). The token needs Issues: read and write on this repository, as now.

Until 1 and 2 are set, the form says „Проверката от юристи още не е включена“ and sends nothing.
`LAWYER_DRY_RUN=<dir>` (preview and local only, never production) writes mails and issues as
files instead of sending them; the preview workflow walks the whole flow that way.

## 6. Privacy note (shown on /za-yuristi)

Minimum data: name, register, number, email. They reach the team by email and are never
published. The number is checked in the public register, by hand or by one automatic search for
that lawyer. Public: the answer, the note and the pseudonym; the name only with consent. The
CC0 data has no personal data. The cookie holds only the sealed pseudonym. Deletion: reply to
our email; the answers stay under the pseudonym. Controller: Alethia Labs; basis: consent
(GDPR Art. 6(1)(a)).
