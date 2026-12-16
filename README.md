---
layout: page
title: Repository overview
---

# Microsoft Fabric Property Assessment Hackathon

> **[Open the hackathon website](https://nicktinmicrosoft.github.io/fabric-hackathon-attendee-accessor/)**
>
> Start here for code downloads, lab account helpers, and a guided path through
> all four goals with saved progress checklists.

Build an end-to-end analytics and AI solution using fictional property data for
Sudsberry. You will combine synthetic valuation records, flexible inspection
documents, and assessment appeal narratives in Microsoft Fabric.

All records are synthetic. They do not represent real people, addresses,
parcels, assessments, sales, or tax policy.

## What you will build

```text
Azure SQL -----------+
                     +--> OneLake Bronze --> Silver Delta --> Gold marts
Cosmos DB -----------+                           |               |
                                                 |               +--> Power BI
ADLS JSON/Parquet --> OneLake shortcut ----------+               +--> Ontology
                                                 |                       |
                                                 |                       +--> Data agent
                                                 |
                                                 +--> AI-enriched appeals
```

The challenge follows four goals:

1. Connect Azure SQL, Cosmos DB, and ADLS Gen2 to Fabric.
2. Transform the source data into conformed Silver tables.
3. use Fabric AI functions to analyze assessment appeal narratives.
4. build Gold marts, a semantic model, a report, an ontology, and an
   ontology-grounded data agent.

There are no time limits. Work through the goals at your own pace and use the
reference notebooks when you need a starting point.

## Start here

1. Read the [Introduction](Documents/Fabric%20Hackathon%20-%200%20-%20Intro.md).
2. Review the [Architecture and data schemas](Documents/Fabric%20Hackathon%20-%200%20-%20Architecture.md).
3. Complete [Goal 1](Documents/Fabric%20Hackathon%20-%20Goal%201.md).

## Repository contents

| Folder | Contents |
|---|---|
| [`Documents`](Documents/README.md) | Introduction, architecture, goals, success criteria, and Microsoft Learn links |
| [`Notebooks`](https://github.com/nickTinMicrosoft/fabric-hackathon-attendee-accessor/tree/main/Notebooks) | Importable Fabric notebooks for Silver transformation, Copilot-guided development, AI enrichment, Gold marts, and a data-agent lab |
| `DataFiles` | Optional local files supplied by the facilitator |
| `Scripts` | Space for scripts created during the challenge |

## Prerequisites

- access to a Microsoft Fabric workspace on a capacity that supports notebooks
- permission to create Lakehouses, mirrored databases, shortcuts, semantic
  models, reports, ontology items, and data agents
- source connection details provided by the facilitator
- Fabric AI functions enabled for Goal 3's built-in path, or a configured Foundry
  deployment and Key Vault secret access for the alternate notebook 3a path
- Fabric Ontology (preview) enabled for Goal 4
- Fabric data agent and required Copilot tenant settings enabled for Goal 4

The source server names, database names, storage accounts, and credentials are
environment-specific and are intentionally not stored in this repository.
Use the [lab naming conventions](Documents/Fabric%20Hackathon%20-%200%20-%20Architecture.md#lab-naming-conventions)
so the notebooks can resolve shared workspace items.

## Data safety

- No personal information is included.
- All property addresses and parcel identifiers are fabricated.
- Map coordinates are demonstration points, not authoritative parcel geometry.
- Tax rates and estimated taxes are illustrative and are not legal guidance.
- AI outputs must be reviewed before they are used in any decision.

## Documentation

| Guide | Outcome |
|---|---|
| [Architecture](Documents/Fabric%20Hackathon%20-%200%20-%20Architecture.md) | Understand the services, data flow, schemas, and shared keys |
| [Goal 1](Documents/Fabric%20Hackathon%20-%20Goal%201.md) | Create the Bronze layer using mirroring and a shortcut |
| [Goal 2](Documents/Fabric%20Hackathon%20-%20Goal%202.md) | Produce clean, conformed Silver Delta tables |
| [Goal 3](Documents/Fabric%20Hackathon%20-%20Goal%203.md) | Enrich appeal narratives with AI-derived signals |
| [Goal 4](Documents/Fabric%20Hackathon%20-%20Goal%204.md) | Deliver Gold marts, analytics, ontology, and natural-language Q&A |
| [Goal 4 ontology](Documents/Fabric%20Hackathon%20-%20Goal%204%20-%20Ontology.md) | Bind Gold entities and relationships and ground the data agent |

## Publish the attendee website

1. In **Settings > Pages**, set **Source** to **GitHub Actions**.
2. Push the website changes to `main`. The Pages workflow builds the actual
   Jekyll site, runs allocation and browser/accessibility tests, and deploys only
   if those checks pass. Pull requests build and test without deploying.
3. Open <https://nicktinmicrosoft.github.io/fabric-hackathon-attendee-accessor/>.

The static site works without an access service: facilitators privately assign
numbers and passwords, and attendees use the username/copy helper. No password
is stored in the repository, page source, or browser storage.

The username helper accepts any sequence of digits with no 1-50 limit. For
example, `5` generates `Fabric.User5.lc26@estdcorp.onmicrosoft.com`. It preserves
leading zeros and long numbers exactly. Generating a username does not create,
validate, or reserve an account.

To change the username format, edit the `account-upn` assignment inside
`showAccount` in [`assets/site.js`](assets/site.js). Keep `${number}` where the
attendee's number belongs, update the expected usernames in `tests/site.spec.js`,
and push to `main` to rebuild and publish the site.

For this hackathon page, the `Example:` text beside the event password in
`index.html` is an intentionally public, nonfunctional example, not a credential.
The organizer updates it for each hackathon; include those requested example
changes when publishing. Never replace it with an actual account password.

**Automatic assignment requires a backend.** GitHub Pages cannot atomically
reserve accounts. The optional [Azure access service](https://github.com/nickTinMicrosoft/fabric-hackathon-attendee-accessor/blob/main/api/README.md) uses
transactional claims to allocate numbers 1-50 without duplicate assignments,
recovers existing claims, and delivers the password only after the attendee
enters a private event code. Configure `access_api_url` in `_config.yml` with its
HTTPS `/api/claim` URL after deployment. Never put an event code or password in
the site configuration, workflow, or GitHub Pages build variables.

Unique assignment is not attendee identity verification. A new browser can
request a new number, and a shared account password cannot prevent attendees
from signing into other known lab usernames. Use individual passwords and
authenticated registration if that level of control is required.

### Badge interest collection

The fourth onboarding card displays the Fabric University Azure Days Hackathon
badge. Registration remains closed until `badge_interest_form_url` in
`_config.yml` contains an organizer-owned **Microsoft Forms response link**.
Use the **Collect responses** URL, not an editing, collaboration, or results link.
Rebuild and publish the site after configuring it.

Create the form in an approved Microsoft 365 tenant and restrict response access
to the designated event organizers. If attendees are external, enable **Anyone
can respond** when permitted by tenant policy. Ask for the attendee's own
badge-delivery email, not their temporary lab username. A typed email is not
proof of mailbox ownership or completion; review submissions before issuance.

Before opening registration, the form must explain the collecting organization,
badge-administration purpose, any sharing with Credly, the approved retention
period, and the deletion/contact process, and obtain the appropriate consent.
Do not enroll respondents in marketing or publish response-summary links.
Close collection after the event's signup window and apply the agreed retention
policy to responses and exports.

The Pages site only links to Forms. It has no email input, collection API,
tracking token, or credentials for this feature. Never commit responses or email
exports to this repository. Submitting interest does not itself award a badge.

## Website development and validation

Requires Node.js 22+. Run `npm ci`, `npm test`, `npm run test:storage`, then
`npx playwright install chromium` and `npm run test:site`. The storage tests
start a temporary local Azurite table service and exercise real Azure Table
transactions with simultaneous claims.

`npm run preview` serves a lightweight local preview at
<http://127.0.0.1:4173/fabric-hackathon-attendee-accessor/>. It is a test renderer,
not a replacement for Jekyll. For an authoritative local build, install Ruby
and Bundler, run `bundle install` and `bundle exec jekyll build`, then set
`SITE_DIR=_site` when running the browser tests. CI always tests real Jekyll
output. On PowerShell use `$env:SITE_DIR = "_site"`.

The custom Jekyll plugin decodes percent-escaped filenames before the bundled
relative-link resolver looks them up. This keeps the same Markdown links usable
on GitHub and on Pages even though the guide filenames contain spaces. Publish
through the Actions workflow, not GitHub's restricted branch-source build.
The Gemfile retains Pages-compatible dependency versions without auto-loading
the Pages gem's restricted plugin-directory overrides.
