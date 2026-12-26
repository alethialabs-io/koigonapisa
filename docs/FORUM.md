# Forum

A small, text-first board in the manner of Hacker News, built on accounts (docs/ACCOUNTS.md).
**Off** unless the repository variable `FORUM` is `on` (a build argument, `NEXT_PUBLIC_FORUM`:
the problem pages that link to it are prerendered).

- `/forum` ranks threads by Hacker News's gravity, `(points − 1) / (hours + 2)^1.8`; `/forum/novi`
  is newest first. 30 a page, `?str=N`. One line per thread: title (and the link's domain),
  points, author, age, comments.
- `/forum/t/<id>`: the thread and its replies as a tree (best first), each foldable (`<details>`,
  no script), up to 8 levels.
- `/forum/problem/<finding id>`: each problem's thread, linked from the problem page
  („Обсъдете“); made by its first reply.
- Anyone reads. Writing, points and reports need an account (a passkey or a КЕП). A verified
  lawyer's posts carry the mark „юрист“; nothing else about the person is shown: the pseudonym
  `U-…`, or a name the account holder chose to show in the profile dialog (never a pseudonym's shape).
- Text is plain: http(s) links become links (`rel="nofollow ugc noopener"`), paragraphs whose
  lines start with „>“ are quotes. No HTML, no Markdown, no images, no avatars.
- Limits per account and hour: 3 threads, 20 replies, 120 points, 20 reports. One point per
  account per thread or reply; none for one's own.
- **Reports and moderation.** A report emails the team (when SES is set up); three reports from
  accounts older than a day hide a post until a maintainer looks (fresh accounts can't gang up).
  A problem's own thread can't be reported, only replies in it. Maintainers (`FORUM_MAINTAINERS`: account ids, comma
  separated) hide, show again, or delete (the text is removed from the store; the post stays as
  „[изтрито]“).
- **Votes and „Потвърдено от юрист“ never mix.** Forum points are not lawyer verdicts and nothing
  here reaches `collect-reviews`.

## Storage

The private store of docs/ACCOUNTS.md: `forum/index.json` (the lines of the lists) and
`forum/<thread id>.json` (the thread, its replies, and who gave points and reports, by account
id, never shown). Writes name the version they replace and retry on a conflict. GitHub's
secondary limit on content writes (about 80 a minute, 500 an hour) is the forum's ceiling: a
post or a point is two writes. Each instance keeps the forum to 40 writes a minute, so sign-ins
keep their share; a thread's file stays under 700 KB (then „Темата е пълна“) and the lists keep
the newest 3000 threads. Enough for launch; past it, a real database is the next step.

## Turning it on

1. Accounts set up (docs/ACCOUNTS.md, Owner setup).
2. `FORUM_MAINTAINERS=U-…` on the container app (the maintainers' account ids from the profile dialog).
3. `gh variable set FORUM --body on --repo alethialabs-io/koigonapisa`, then a deploy.
