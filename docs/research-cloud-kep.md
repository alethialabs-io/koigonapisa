# Research: sign-in with a cloud КЕП, no document

Question (owner, 24.12.2026): lawyers with a card or token КЕП can sign in by TLS client
certificate. Lawyers with a **cloud КЕП** (Evrotrust, B-Trust Mobile, others) have no browser
certificate and today sign a PDF in their app and upload it. Is there a sign-in that needs no
document? Follows docs/research-lawyer-auth.md (23.12.2026), which this note does not repeat.

All sources were read on **24.12.2026** unless a date is given. Official pages only (the
providers' own sites and developer docs, egov.bg, government portals, the EU). Nothing was signed
up for, requested or submitted; nobody was contacted. **Unverified** marks what we could not
confirm from a primary source.

## Short answer

| Route | Private site may use it? | What it costs us | Lead time | No-document sign-in? |
|---|---|---|---|---|
| **State eAuth** (eauth.egov.bg) | **No published route.** Built and governed for administrative services; requests carry state service/provider identifiers. | — | — | (yes, but not for us) |
| **Evrotrust vendor API** (`/document/auth/online`, `/document/doc/identification`) | **Yes**, as a contracted "vendor" | Not published (contract) | Sandbox keys on request; production after contract (time unknown) | **Yes**: push to the app, user taps confirm |
| **B-Trust (BORICA) Signing API** (`isLogin`, QR login) | **Yes**, as a registered relying party | Not published (contract) | Registration form → test env → contract → production (time unknown) | **Yes**: push or QR in B-Trust Mobile |
| **InfoNotary eID / SignZone** | Advertised for businesses ("API or SDK") | Not published | Unknown; no public developer docs | Probably; **unverified** |
| **Bulgarian eIDAS node** | **No terms for private relying parties** ("do not define specific terms … at this moment") | — | — | — |
| **BG Wallet (EUDI)** | Planned ("Предлагайте услуги в BG Wallet"); developer docs "coming soon" | Unknown | 2027 at best | Yes, when it opens |
| **BISS** (B-Trust local signer) | Technically any site can call it; licence not stated | 0 | Days | Card/token only, so **no help for cloud КЕП** |

**For cloud КЕП, the only realistic no-document routes are contracts with the providers
themselves (Evrotrust, then BORICA).** Recommendation at the end.

## 1. State eAuth (Система за електронна автентикация, eauth.egov.bg)

### What it is

- Defined in the Наредба за общите изисквания към информационните системи, регистрите и
  електронните административни услуги (НОИИСРЕАУ), §1 т. 22 ДР: „хоризонтална система, чрез
  която се идентифицират лицата и информационните системи в електронния свят, създадена и
  поддържана от Министерството на електронното управление“. [НОИИСРЕАУ]
- SAML 2.0 IdP, HTTP-POST SSO at `https://eauth.egov.bg/SingleSignOnService`, persistent NameID,
  levels of assurance LOW / SUBSTANTIAL / HIGH. [eAuth IdP metadata]
- Run for the ministry by Бул Ес Ай ООД under contract № 41/16.08.2023, extended to 16.08.2026
  (answer of 12.01.2026). [ПИТАЙ 18033]
- Source code: governmentbg/eAuthV2 (Apache-2.0, last push 18.08.2026). [eAuthV2]

### Identification means it accepts

From the eAuthV2 source (the live login page returns **HTTP 403** to our fetch, so we could not
read the list users see):

- **eID providers** (`EIDProviders.java`): `noi` (ПИК на НОИ), `nap` (ПИК на НАП),
  `borica.cqes` (**B-Trust cloud КЕП**), `evrotrust.cqes` (**Evrotrust cloud КЕП**), `test.eid`.
  [eAuthV2 EIDProviders]
- **КЕП on card/token**, checked against these issuers (`QESProviders.java`): StampIT
  (Information Services), InfoNotary, Spektar, SEP Bulgaria, B-Trust (BORICA). [eAuthV2
  QESProviders]
- **eIDAS node** module (`eauth-eidas-eid-provider`, CEF eIDAS-ref 2.6.0) for foreign eIDs.
  [eAuthV2 tree] [ПИТАЙ 12534]
- НОИИСРЕАУ §5 ПЗР: reading the unique identifier (ЕГН) from a КЕП and the НАП/НОИ codes are
  allowed only for a transition period after the national eID scheme goes live. [НОИИСРЕАУ]
- **Bulgarian ID card eID:** not in the eAuthV2 provider list. Press reports say chip ID cards
  are issued since 2026 but the e-identity certificate is not yet activated. **Unverified**: we
  found no МВР or ministry page confirming either.

### What comes back

IdP metadata lists: `personIdentifier` (ЕГН/ЛНЧ), `personName`, `latinName`, `birthName`,
`email`, `phone`, `dateOfBirth`, `gender`, `placeOfBirth`, `X509` (the certificate),
`canonicalResidenceAddress`. [eAuth IdP metadata] The person identifier is the core attribute;
we found no way to log in without the state sending the ЕГН.

### Can a private site connect?

**We found no published route, and the legal and technical design points the other way:**

- Закон за електронното управление чл. 1: the law covers administrative bodies and, under
  ал. 2, „лицата, осъществяващи публични функции, и … организациите, предоставящи обществени
  услуги“. [ЗЕУ] Alethia Labs is none of these.
- НОИИСРЕАУ places eAuth among the shared resources of e-government that administrations use for
  electronic administrative services. [НОИИСРЕАУ]
- eAuth SAML requests carry eAuth extensions `RequestedService` and `Provider`, each a
  `ResourceOID`. [eAuthV2 saml-extensions] Our reading (**unverified**): these are the OIDs of
  the administrative service and the provider registered in the state's registers, which a
  private company does not have.
- The ministry's ПИТАЙ answers describe eAuth only as horizontal e-government infrastructure;
  neither answer mentions private relying parties. [ПИТАЙ 12534] [ПИТАЙ 18033]
- **Not found:** any onboarding form, contract, fee or timeline for eAuth service providers on
  egov.bg, e-gov.bg or the ministry's site. (The ССЕВ and pay.egov.bg have application forms;
  eAuth has none we could find.) **Unverified** whether one exists outside public pages.

**Conclusion:** not usable by koigonapisa.bg. Even if it were, it would force us to receive the
ЕГН on every login.

## 2. Cloud КЕП providers' own sign-in APIs

The Bulgarian Trusted List issued 21.12.2026 has granted qualified-certificate (CA/QC) services
for BORICA, Evrotrust, InfoNotary, Information Services (StampIT) and eDocs Bulgaria; only
InfoNotary's CAs carry the "QSCD managed on behalf" (remote signing) qualifier. [BG TSL] The
consumer cloud КЕП apps we found are Evrotrust, B-Trust Mobile and InfoNotary SignZone.

### Evrotrust

- **e-Authentication:** "Confirm login to any application with a click of a button": the user
  gets a push in the Evrotrust app and confirms; optional face check (bioID), optional signature
  of the confirmation with the user's qualified certificate. "via API, mobile SDK". [ET
  e-Authentication]
- **API** `POST /document/auth/online`: the user is addressed by **one of** ЕГН+country,
  **email** or **phone**; `isRequiredSigning` (default `true`) returns XML signed by the user
  for the login, set `false` if not needed; `BIOrequired` optional; `urlCallback` optional.
  [ET /document/auth/online]
- **API** `POST /document/doc/identification` ("eID Get User Data"): the same push, and returns
  only the fields asked for in `includes` (e.g. `names`, `latinNames`, …, `identificationNumber`).
  `BIOrequired` is a "billable service, should be activated upon request". [ET
  /document/doc/identification]
- **Protocol:** proprietary REST, HMAC-SHA256 `Authorization` header keyed by the vendor API key;
  responses for identification are encrypted to a public key we supply. **Not OIDC/SAML.**
  [ET Authorization header] [ET Getting Started] (Evrotrust's **Web SDK** does use an OAuth2
  authorisation server, `oauth2.evrotrust.com`, with client_id and a whitelisted redirect URL,
  but it is for one-time identity verification of new users with their ID document, not for
  sign-in of existing Evrotrust users. [ET Web SDK integration])
- **What we need:** "API key" and "Vendor number", requested from
  technical_support@evrotrust.com, separately for sandbox (`api.sandbox.evrotrust.com`) and
  production (`v.evrotrust.com/vendor`). [ET Getting Started]
- **Contract and price:** **not published.** The public tariff (v8, 08.01.2026) covers only end
  users; its free plan already includes "Access without a user name and a password on websites
  integrated with Evrotrust", so the lawyer pays nothing. [ET tariff v8] Relying-party price,
  contract form and lead time: **unverified** (sales-led).
- Evrotrust eID is Bulgaria's only notified eID scheme (Low/Substantial/High, OJ 2023/C 237/06).
  [eID Community BG]

### B-Trust (BORICA): B-Trust Mobile cloud КЕП

- **Login API:** "User authentication by signing electronic documents" (guide dated 01.09.2021):
  the relying party's server (CAS) calls `POST /signing-api/v2/sign` with `"isLogin": true`,
  addressing the user by `personalId` (ЕГН/ЛНЧ), `certId`, `profileId`+code, or a `clientToken`
  obtained earlier; or `POST /signing-api/v2/signviaqr`, which returns a **QR code or link**
  ("Confirm system login via qr"), so we need not know who the user is. Result by polling.
  [B-Trust RP Login guide]
- **Requirements:** every call over **mutual TLS** with an SSL client certificate registered with
  BORICA, plus a `relyingPartyID` issued by BORICA. [B-Trust RP Login guide] [B-Trust
  developers]
- **OIDC:** the developers page lists an "OIDC API" (`/signing-api/v2/oidc/sign`, result and
  user-data endpoints), Swagger at cqes-rpuat.b-trust.bg (needs a client certificate to view).
  Whether this is standard OpenID Connect discovery/scopes: **unverified**. "B-Token" (login via
  B-Trust Mobile) integration doc is "coming soon". [B-Trust developers]
- **Procedure:** fill the "Registration form – access to Trust services" (company data, UIC,
  representative, contact person, logo and colours shown in B-Trust Mobile, tick "User
  Authentication" and/or "Electronic identification through the mobile application"), send it to
  support@borica.bg; BORICA enables the **test environment** with a relyingPartyID and SSL
  certificate; after testing the customer signs a **contract** and requests production on the
  same form. [B-Trust registration form] [B-Trust developers]
- **Price:** not published for relying parties; end-user cloud КЕП plans: free (3 operations a
  year), 3,60 € / 7 ops, 33,60 €/year / 100 ops, 6 €/month or 60 €/year unlimited. [B-Trust
  prices] **Unverified:** whether a login (`isLogin`) counts as one of the user's operations;
  if it does, a lawyer on the free plan gets only 3 logins a year.

### InfoNotary (SignZone)

- Cloud КЕП, free issuance for 3 years, in the SignZone app. "InfoNotary eID" is advertised for
  businesses to identify users and for "logging into systems and applications", with "API or SDK"
  integration. Contacts: offers@infonotary.com. [InfoNotary SignZone] [InfoNotary eID]
- **No public developer documentation, protocol, price or contract terms.** Everything beyond the
  marketing text is **unverified**.

### Others

- **Information Services (StampIT)**, **eDocs Bulgaria**, **Spektar**, **SEP**: we found no
  consumer cloud КЕП app with a third-party login API on their sites. **Unverified** (not
  exhaustively searched).
- **Brokers** (eID Easy, Signicat etc.) resell Evrotrust behind one API (see
  research-lawyer-auth.md); still a contract, prices "contact us".

## 3. EU eIDAS node, national eID, EUDI wallet

- **eIDAS node:** Bulgaria's notification of Evrotrust eID states: "For relying parties other than
  public sector bodies Republic of Bulgaria do not define specific terms of access to
  authentication at this moment. The cross-border authentication shall be provided free of
  charge when it is carried out in relation to a service online provided by a public sector
  body." The node is reached through eAuth. [BG notification form, 2023] The node is for
  cross-border use; a Bulgarian private site would not be a relying party of its own country's
  node anyway.
- **National eID:** the only notified Bulgarian scheme is Evrotrust eID (05.07.2023). [eID
  Community BG] Its route for us is Evrotrust's API (§2), not the node.
- **BG Wallet (EUDI wallet):** wallet.gov.bg invites service providers ("Предлагайте услуги в BG
  Wallet": ask for data, receive it with consent, verify it) but technical resources are
  "очаквайте скоро" and no relying-party registration, date or fee is published. [BG Wallet
  ecosystem] eIDAS 2 (Reg. 2024/1183) makes wallets usable by private relying parties; it is the
  medium-term route, not a 2027 Q1 one.

## 4. Browser-side signing tools (one click, no file)

- **BISS** ("Browser Independent Signing Service", BORICA): local Java web service on
  **localhost:53952**, reached by the web page with JavaScript (AJAX); uses MS CryptoAPI or PKCS#11
  to reach "the private key … on a smart card"; returns a **PKCS#1** signature; based on the
  "Signature Creation Service" specification. [BISS description 2023] Installers for Windows,
  macOS, Linux; current 3.46. [B-Trust developers] [BISS release notes]
- **How a site uses it** (from open-source state systems that call it): `POST
  https://localhost:53952/getsigner` to pick a certificate, then `POST /sign` with
  `contentType: "digest"`, `contents` (our challenge hash), `signedContents` +
  `signedContentsCert` (the hash signed by **our server's** certificate "so that the local BISS
  is sure the hash was not changed"), `confirmText`. [governmentbg/PEU BTrustProcessorService]
  [governmentbg/IS-NAPOO ISScript.js] Which server certificates BISS accepts (any, or only
  registered / origin-matching ones) is **unverified**.
- **Licence:** none stated on the download page or in the documents; free download. Whether a
  third-party site may call it: **not stated** (no prohibition found either). [B-Trust
  developers]
- **Courts' ЕПЕП does not use BISS**: its manual tells users to sign with a Java component
  ("stampitls.jnlp", Information Services) and notes "Ако притежавате електронен подпис на
  B-TRUST и имате инсталирана локална услуга за подписване BISS, може да се наложи да я
  изключите". ЕПЕП login is with a card КЕП for a natural person. [ЕПЕП manual]
- **Bottom line:** BISS (and the StampIT component) only reach keys on a **card/token**, which
  our mutual-TLS sign-in already covers with no install. **They do nothing for cloud КЕП.**
  Browsers increasingly ask permission before a public site calls localhost (**unverified** for
  current Chrome/Safari versions).

## Recommendation

**Launch (10.1.2027):** keep what exists: TLS client certificate for card/token, signed-file
upload for cloud КЕП. No new route can be live by then; every no-document cloud route needs a
contract we do not have.

**First, soon after launch: Evrotrust "Вход с Evrotrust"** (largest cloud КЕП user base, the
only notified eID, documented API, users addressed by phone or email so no ЕГН needed, free for
the lawyer).
- Flow: lawyer enters phone or email → `POST /document/auth/online` (`isRequiredSigning: false`)
  or `/document/doc/identification` with `includes: { names: true, latinNames: true }` → push in
  the app → poll status → read the name → register match as today.
- Our work: 3–5 days (HMAC client, key pair, polling/callback, sandbox tests).
- Cost: **unknown** until Evrotrust quotes; tariff shows nothing for relying parties.
- Lead time: sandbox credentials should be quick (one email); contract time **unknown**. Plan on
  Q1 2027.

**Second: B-Trust login** (`signviaqr` QR login, no identifier needed).
- Our work: 3–5 days plus mutual TLS to BORICA (client certificate in Key Vault).
- Cost and lead time **unknown**; check whether a login uses one of the lawyer's paid operations
  before shipping it (if it does, keep upload as the B-Trust path).

**Not worth pursuing now:** eAuth (no route for private sites; would hand us the ЕГН), the eIDAS
node (no private terms), BISS/StampIT components (cards only). **Watch:** BG Wallet relying-party
docs; InfoNotary if lawyers ask for it.

**What the owner has to do personally** (none of this was done by this research):
1. Email technical_support@evrotrust.com for **sandbox** credentials (vendor number + API key),
   and Evrotrust sales for relying-party **prices and contract** for e-Authentication /
   e-Identification (ask: per-login price, minimum fees, whether `includes: names` without ЕГН is
   allowed, DPA terms).
2. Fill and sign BORICA's **registration form** (Alethia Labs, UIC, representative, contact
   person, logo, tick "User Authentication"), send to support@borica.bg; supply or order the
   mutual-TLS certificate; later sign the contract. Ask whether `isLogin` consumes the user's
   operations, and the price.
3. Sign both as the legal representative of Alethia Labs (a КЕП of the company's representative
   will be needed for the contracts).
4. Optional: ask offers@infonotary.com for InfoNotary eID API docs and terms.

## Sources (read 24.12.2026)

- [eAuth IdP metadata] https://eauth.egov.bg/tfauthbe/saml/metadata/idp (eauth.egov.bg/ and /eauth/ returned 403 or an empty shell to our fetch)
- [eAuthV2] https://github.com/governmentbg/eAuthV2 ; [eAuthV2 EIDProviders] …/eauth2/eauth-common-libs/eauth-db-property-source/src/main/java/bg/bulsi/egov/hazelcast/enums/EIDProviders.java ; [eAuthV2 QESProviders] …/eauth2/eauth-common-libs/eauth-encryption-check/src/main/java/bg/bulsi/ocspclient/common/QESProviders.java ; [eAuthV2 saml-extensions] …/eauth2/eauth-common-libs/eauth-saml-extensions/src/main/java/bg/bulsi/egov/saml/ (Provider.java, RequestedService.java) ; [eAuthV2 tree] …/eauth2/eauth-eid/eauth-eidas-eid-provider
- [ПИТАЙ 18033] https://pitay.government.bg/application/18033/view (decision 12.01.2026)
- [ПИТАЙ 12534] https://pitay.government.bg/application/12534/view (decision 20.01.2025)
- [ЗЕУ] Закон за електронното управление, Портал за законодателство: https://pz.government.bg/z/Zelupr.pdf
- [НОИИСРЕАУ] text as published by the Министерство на иновациите и растежа: https://www.mi.government.bg/files/useruploads/files/admin_obslujvane/AO/NOIISREAU_20092024.pdf (consolidated to ДВ бр. 80/2024; note: the file's footer credits a commercial legal database as its source; official promulgation: ДВ бр. 5/2017 and amendments)
- [BG TSL] Bulgarian Trusted List, CRC: https://crc.bg/files/_en/TSL_BG.xml (ListIssueDateTime 2026-12-21T07:35:01Z)
- [ET e-Authentication] https://docs.evrotrust.com/docs/e-authentication
- [ET /document/auth/online] https://docs.evrotrust.com/reference/document-auth-online
- [ET /document/doc/identification] https://docs.evrotrust.com/reference/document-doc-identification (updated 13.10.2026)
- [ET Getting Started] https://docs.evrotrust.com/reference/overview (updated 15.10.2026)
- [ET Authorization header] https://docs.evrotrust.com/reference/authentication-1
- [ET Web SDK integration] https://docs.evrotrust.com/docs/integration (updated 14.12.2026)
- [ET tariff v8] https://evrotrust.com/de/wp-content/uploads/sites/9/2026/01/evrotrust_tariff_v8-en.pdf (version 8, 08.01.2026)
- [B-Trust developers] https://www.b-trust.bg/en/services/developers
- [B-Trust RP Login guide] https://www.b-trust.bg/attachments/BtrustPrivateFile/127/docs/2-CQES-Signing-API-RP-Login-EN.pdf (BORICA, 01.09.2021)
- [B-Trust registration form] https://b-trust.bg/attachments/BtrustPrivateFile/215/docs/Registration-form-access-to-Trust-services-BORICA-EN.pdf
- [B-Trust prices] https://www.b-trust.bg/en/electronic-signatures/pricing ; e-identification: https://www.b-trust.bg/en/services/electronic-identification
- [BISS description 2023] https://www.b-trust.bg/attachments/BtrustPrivateFile/126/docs/Opisanie-BISS-i-BSecure-DSSLite-2023.pdf ; install guide: https://www.b-trust.bg/attachments/BtrustPrivateFile/148/docs/Instruktsiya-za-instalatsiya-i-nastroyka-na-BISS-v2.pdf ; [BISS release notes] https://www.b-trust.bg/attachments/BtrustPrivateFile/276/docs/release-notes.txt
- [governmentbg/PEU BTrustProcessorService] https://github.com/governmentbg/PEU/blob/HEAD/EAU.Signing/BTrustProcessorService.cs ; [governmentbg/IS-NAPOO ISScript.js] https://github.com/governmentbg/IS-NAPOO/blob/HEAD/ISNAPOO.WebSystem/wwwroot/js/ISScript.js
- [ЕПЕП manual] https://ecase.justice.bg/help/epep-manual-public.pdf (sections „КУКЕП“, „Създаване на профили“, signing component)
- [InfoNotary SignZone] https://www.infonotary.com/?p=signzone ; [InfoNotary eID] https://www.infonotary.com/?p=e-identification
- [eID Community BG] https://ec.europa.eu/digital-building-blocks/sites/spaces/EIDCOMMUNITY/pages/554369079/Bulgaria
- [BG notification form, 2023] https://ec.europa.eu/digital-building-blocks/sites/download/attachments/554369079/Notification%20Form%20to%20the%20EC.PDF?version=2&modificationDate=1688543772457&api=v2 (§ on access for relying parties)
- [BG Wallet ecosystem] https://wallet.gov.bg/bg/ecosystem
