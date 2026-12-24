# Runbook: the КЕП gateway (card sign-in)

The card route of „Вход с КЕП“ (docs/research-lawyer-auth.md §5): a small container app,
`koigonapisa-kep`, on `kep.zakon.alethialabs.io`, whose ingress requires a client certificate.
Code: `kep-gateway/` and `apps/web/lib/kep-tls.ts`. Image: `ghcr.io/alethialabs-io/koigonapisa-kep`,
built by `.github/workflows/kep-gateway.yml`.

Until step 2 below is done the main site shows no card option: the signed-file route works as before.

## 1. Before: the image

1. Merge the PR. The `kep-gateway` workflow on main pushes `ghcr.io/alethialabs-io/koigonapisa-kep:latest`.
2. Make the package public, as the site's image is (GitHub → the org's Packages →
   `koigonapisa-kep` → Package settings → Change visibility → Public). The container app pulls it
   with no credentials.

## 2. Create the app (owner, once)

```
bash kep-gateway/azure-setup.sh
```

It reads the site's environment, creates the app (consumption plan, `min-replicas 0`,
`max-replicas 1`, 0.25 vCPU, 0.5 GiB), prints the two DNS records, binds a free managed certificate
(TXT validation), sets `clientCertificateMode: require`, waits for the header check (§3), then
gives the main site `KEP_GATEWAY_URL` and `KEP_GATEWAY_SECRET`. The secret is generated in the
script and stored only as a secret of the two apps. Never reuse `LAWYER_SECRET` (the site refuses).

DNS (zone `alethialabs.io`; the script prints the values):

| Type | Name | Value |
|---|---|---|
| CNAME | `kep.zakon` | the app's `*.azurecontainerapps.io` FQDN |
| TXT | `asuid.kep.zakon` | the app's `customDomainVerificationId` |
| TXT | `_dnsauth.kep.zakon` | only if the certificate bind prints one |

The gateway must stay a subdomain of the site's own domain: the answer is posted back as a
same-site request, so the main site's `SameSite=Lax` cookie comes along. On the move to
koigonapisa.bg the gateway becomes `kep.koigonapisa.bg` and `KEP_MAIN_ORIGIN` / `KEP_GATEWAY_URL` change with it.

Last: `gh variable set KEP_DEPLOY --body on --repo alethialabs-io/koigonapisa`, so later changes roll out.

## 3. The header check (must pass before the main site gets the secret)

Microsoft's documentation does not say whether the ingress drops an `X-Forwarded-Client-Cert`
header the client sends. The gateway refuses a header with more than one element, which covers
an ingress that replaces the header or appends to it. This check confirms it does one of the two:

```
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -days 1 -subj /CN=test -keyout t.key -out t.pem
curl -s --cert t.pem --key t.key https://kep.zakon.alethialabs.io/xfcc
curl -s --cert t.pem --key t.key -H 'X-Forwarded-Client-Cert: Hash=x;Cert="forged"' https://kep.zakon.alethialabs.io/xfcc
curl -s -o /dev/null -w '%{http_code}\n' https://kep.zakon.alethialabs.io/healthz   # no certificate
rm t.key t.pem
```

| Result | Meaning |
|---|---|
| 1st: `{"lines":1,"elements":1,"cert":true}` | the ingress forwards the certificate |
| 2nd: `"elements":1,"cert":true` | it replaces a client's header: pass |
| 2nd: `"elements":2` | it appends: pass (the gateway refuses two elements) |
| 2nd: `"elements":1,"cert":false` | **it passes the client's header through: STOP.** Do not give the main site the secret. |
| 3rd: a TLS error or `000` | the certificate is required: pass |

## 4. Costs

Scale to zero: no replica while nobody signs in. A sign-in is one request of well under a second
plus one OCSP request; a cold start pulls an image of about 80 MB. Requests, vCPU-seconds and
GiB-seconds stay far inside the consumption plan's monthly free grant. No other resource is created
(the managed certificate is free).

## 5. Turning it off

`az containerapp update -g koigonapisa -n koigonapisa --remove-env-vars KEP_GATEWAY_URL`: the
card option disappears; the signed-file route stays. Rotating the gateway secret: set a new
`kep-gateway-secret` on both apps (sign-ins in flight fail once). It derives no pseudonyms and no
holder keys, so rotating it changes nothing stored.
