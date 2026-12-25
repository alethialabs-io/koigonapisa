# Runbook: the КЕП gateway (card sign-in)

The card route of „Вход с КЕП“ (docs/research-lawyer-auth.md §5): a small gateway on
`kep.koigonapisa.bg` that asks the browser for a client certificate in the TLS handshake.
Code: `kep-gateway/` and `apps/web/lib/kep-tls.ts`. Image: `ghcr.io/alethialabs-io/koigonapisa-kep`,
built by `.github/workflows/kep-gateway.yml`.

Until the main site has `KEP_GATEWAY_URL` the card option is hidden: the signed-file route works as before.

## 0. Why the gateway terminates TLS itself

The first gateway ran behind the Azure Container Apps HTTP ingress (`clientCertificateMode: require`).
That ingress (Envoy) sends its own fixed list of acceptable client CAs in the CertificateRequest:
218 names (A-Trust, FNMT, E-Tugra...), none Bulgarian, and Container Apps has no setting to change
it. Browsers offer only the certificates issued under one of the listed names; Chrome on macOS then
shows no picker and fails with `ERR_BAD_SSL_CLIENT_AUTH_CERT`. curl does not filter, so a curl test
passed. Container Apps' TCP ingress would let the container do TLS, but it needs a VNet environment
and cannot use ports 80 and 443 (taken by the environment's HTTP ingress).

So the gateway runs on Azure Container Instances (`koigonapisa-kep-aci`, Germany West Central,
`koigonapisa-kep.germanywestcentral.azurecontainer.io`) with a public IP, listens on 443 itself and
asks for a client certificate with an **empty CA list**: every browser then offers every
certificate it has, the card's included. The gateway still checks the chain against the Bulgarian
trusted list (`apps/web/data/kep-trusted-list.json`). With `KEP_CA_HINTS=trusted-list` it names the
trusted list's e-signature CAs instead (a shorter picker, but a card issued under a CA missing from
the list would not be offered at all; empty is the default).

Its server certificate comes from Let's Encrypt (`kep-gateway/acme.ts`, http-01 on port 80), renewed
when two thirds of its life are gone. The ACME account, the certificates and the gateway secret are
blobs in `https://koigonapisakepcerts.blob.core.windows.net/kep-certs`, read with the container
group's managed identity: no key, no connection string, and the container definition holds no secret.

## 1. Before: the image

1. Merge the PR. The `kep-gateway` workflow on main pushes `ghcr.io/alethialabs-io/koigonapisa-kep:latest`
   (a push to any branch pushes `:<commit>`, for a test group).
2. The package is public; the container group pulls it with no credentials.

## 2. Create the gateway (owner, once)

```
bash kep-gateway/azure-setup.sh
```

It creates the store (no shared keys, no public access), gives the owner and the container group
`Storage Blob Data Contributor` on it, creates the container group on its Azure name only, puts a
new random gateway secret in the store, waits for the checks (§3), prints the DNS record, adds
`kep.koigonapisa.bg` to the gateway and gives the main site `KEP_GATEWAY_URL` and
`KEP_GATEWAY_SECRET`. Never reuse `LAWYER_SECRET` (the gateway refuses it).

DNS (Cloudflare, zone `koigonapisa.bg`), **DNS only** (grey cloud: the proxy would end TLS and the
client certificate with it):

| Type | Name | Value |
|---|---|---|
| CNAME | `kep` | `koigonapisa-kep.germanywestcentral.azurecontainer.io` |

The gateway must stay a subdomain of the site's own domain: the answer is posted back as a
same-site request, so the main site's `SameSite=Lax` cookie comes along.

Last: `gh variable set KEP_RUNTIME --body aci` and `gh variable set KEP_DEPLOY --body on`, so later
changes roll out (`kep-gateway/aci-deploy.sh`).

### Moving from the Container Apps gateway (koigonapisa-kep)

The store, the container group and its secret already exist (see the PR); then:

1. `HOSTS=koigonapisa-kep.germanywestcentral.azurecontainer.io` checks of §3 pass.
2. Cloudflare: `kep` CNAME → `koigonapisa-kep.germanywestcentral.azurecontainer.io`, DNS only.
3. `bash kep-gateway/aci-deploy.sh ghcr.io/alethialabs-io/koigonapisa-kep:latest` (adds
   `kep.koigonapisa.bg`; its certificate is issued on the first visit, within seconds).
4. A new secret on both sides (sign-ins in flight fail once; nothing stored depends on it):
   ```
   G=$(openssl rand -hex 32)
   az rest --method put --url https://koigonapisakepcerts.blob.core.windows.net/kep-certs/gateway-secret \
     --resource https://storage.azure.com --headers x-ms-blob-type=BlockBlob x-ms-version=2023-11-03 \
     --body @<(printf %s "$G") -o none
   az containerapp secret set -g koigonapisa -n koigonapisa --secrets kep-gateway-secret="$G" -o none
   unset G
   az container restart -g koigonapisa -n koigonapisa-kep-aci
   az containerapp revision restart -g koigonapisa -n koigonapisa --revision "$(az containerapp show -g koigonapisa -n koigonapisa --query properties.latestRevisionName -o tsv)"
   ```
   `KEP_GATEWAY_URL` stays `https://kep.koigonapisa.bg`.
5. `gh variable set KEP_RUNTIME --body aci --repo alethialabs-io/koigonapisa`.
6. Sign in with a card in Chrome, Safari and Firefox. Then delete the old app and its TXT records:
   `az containerapp delete -g koigonapisa -n koigonapisa-kep`; Cloudflare `asuid.kep`, `_dnsauth.kep`.

## 3. The checks (must pass before the main site gets the secret)

```
H=kep.koigonapisa.bg   # or koigonapisa-kep.germanywestcentral.azurecontainer.io before the DNS move
echo | openssl s_client -connect $H:443 -servername $H 2>&1 | grep -E 'client certificate CA|Acceptable'
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -days 1 -subj /CN=test -keyout t.key -out t.pem
curl -s --cert t.pem --key t.key https://$H/xfcc
curl -s --cert t.pem --key t.key -H 'X-Forwarded-Client-Cert: Hash=x;Cert="forged"' https://$H/xfcc
curl -s -H 'X-Forwarded-Client-Cert: Hash=x;Cert="forged"' https://$H/xfcc
curl -s -o /dev/null -w '%{http_code}\n' "https://$H/?r=abc&s=def"
rm t.key t.pem
```

| Result | Meaning |
|---|---|
| `No client certificate CA names sent` | browsers offer every certificate: pass (with `KEP_CA_HINTS=trusted-list`: only Bulgarian CAs listed) |
| 1st curl: `{"lines":1,"elements":1,"cert":true}` | the handshake's certificate reaches the checks |
| 2nd: `{"lines":1,"elements":1,"cert":true}` | a client's header is ignored (only the handshake counts) |
| 3rd: `{"lines":0,"elements":0,"cert":false}` | no certificate, a forged header: nothing. **Anything else: STOP.** |
| 4th: `400` | no request from the main site: refused |

A connection with no certificate is accepted at the TLS level (a cancelled picker gets a page, not a
browser error); the sign-in is refused (`no-certificate`). The rate limit counts per address and
certificate.

## 4. Costs

Container Instances: 0.25 vCPU and 0.5 GiB, always on: about 12 USD a month, paid from the Azure
credits. Storage: a few kilobytes (cents). Let's Encrypt is free. The Container Apps gateway it
replaces cost nothing (scale to zero) and is deleted after the move.

## 5. Turning it off

`az containerapp update -g koigonapisa -n koigonapisa --remove-env-vars KEP_GATEWAY_URL`: the
card option disappears; the signed-file route stays. `az container stop -g koigonapisa -n koigonapisa-kep-aci`
stops the charges. Rotating the gateway secret: §2, step 4.
