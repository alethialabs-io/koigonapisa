# Runbook: staging

Every deploy goes through staging first. Staging is a second container app in the same
Container Apps environment as production, running the very image production will get.

| | Production | Staging |
|---|---|---|
| Container app | `koigonapisa` | `koigonapisa-staging` |
| URL | https://koigonapisa.bg | https://koigonapisa-staging.wittypebble-d3e177d8.germanywestcentral.azurecontainerapps.io (default FQDN only, no DNS) |
| Replicas | 1–4 | 0–1 (scales to zero; the first request after a quiet spell takes a while) |
| Indexed | yes | never: `SITE_NOINDEX=1` sends `X-Robots-Tag: noindex, nofollow` on every page and a `Disallow: /` robots.txt (`apps/web/lib/noindex.ts`, `proxy.ts`) |
| E-mail | SES | off: no `SES_REGION`, no AWS keys |
| Accounts store | `ACCOUNTS_REPO` + token | none: sign-up and passkeys are off (staging must never write to the real accounts repository) |
| Lawyer review, КЕП | on | off: no `LAWYER_SECRET`, no `KEP_GATEWAY_*` (the gateway answers only to production) |
| Review issues | `GITHUB_REVIEW_TOKEN` | none (staging must not file issues on the real repository) |
| Donations | off unless `SUPPORT_ENABLED=1` | off (never set) |

Staging has no secrets at all, so nothing needs rotating or copying; its non-secret env is
`SITE_NOINDEX=1`, `GITHUB_REVIEW_REPO`, `LAWYER_MAIL_FROM`, `REVIEW_NOTIFY_TO`.
It costs only while it serves (Azure credits, consumption plan).

## The deploy (`.github/workflows/deploy-azure.yml`)

On a push to main that touches the site or its data, one job:

1. builds the image, smoke-tests it on the runner (`scripts/smoke-site.sh`), pushes it to ghcr.io;
2. rolls staging to it (`scripts/roll-app.sh`, waits for the new revision) and smoke-tests staging,
   including the noindex checks;
3. only then rolls production and smoke-tests https://koigonapisa.bg (which must *not* send noindex).

A failure at step 2 leaves production on the previous image. A failure at step 3 means production
already runs the new image: look at the step log, then fix forward or roll back (below).

## Deploying a branch to staging by hand

Actions → deploy-azure → Run workflow from **main**, with `ref` = a branch, tag or commit; or
`gh workflow run deploy-azure.yml --ref main -f ref=my-branch`. This never touches production.
Run it from main: Azure trusts the workflow's OIDC token only for `refs/heads/main`, so a run
started from another branch builds and smoke-tests the image but cannot log in to Azure. A push to main
cancels a manual run in progress; a manual run waits for a push deploy to finish.

To re-deploy production, re-run the last push run of deploy-azure.

## Rolling back

```sh
az containerapp revision list -g koigonapisa -n koigonapisa -o table   # the previous image tag
az containerapp update -g koigonapisa -n koigonapisa --image ghcr.io/alethialabs-io/koigonapisa:<sha>
```

## Recreating staging

```sh
az containerapp create -g koigonapisa -n koigonapisa-staging --environment koigonapisa-env \
  --image ghcr.io/alethialabs-io/koigonapisa:latest \
  --ingress external --target-port 3000 --transport auto \
  --cpu 1 --memory 2Gi --min-replicas 0 --max-replicas 1 \
  --env-vars SITE_NOINDEX=1 GITHUB_REVIEW_REPO=alethialabs-io/koigonapisa \
    "LAWYER_MAIL_FROM=koigonapisa.bg <noreply@koigonapisa.bg>" REVIEW_NOTIFY_TO=borislav@alethialabs.io \
  --tags env=staging
```

A recreated app gets a new FQDN; the workflow reads it from Azure, so only this page needs updating.
