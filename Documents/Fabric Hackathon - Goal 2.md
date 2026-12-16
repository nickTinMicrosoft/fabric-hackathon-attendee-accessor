---
layout: page
title: Goal 2 - Build the Silver layer
---

# Goal 2: Build conformed Silver tables

Transform the mirrored and shortcutted Bronze data into typed, deduplicated
Delta tables in a `SilverLakehouse`.

Use the notebook route below, or try the [optional dbt job route](#optional-dbt-job-route).
Both routes must produce the same Silver tables for Goals 3 and 4.

## Deliverables

- conformed parcel, assessment, sale, property-class, and neighbourhood tables
- a flattened property-profile table
- an exploded inspection fact
- a typed assessment-appeal table
- data-quality assertions for shared keys and synthetic-data flags

## Suggested approach

1. Create `SilverLakehouse` with **Lakehouse schemas enabled**, then attach it
   to the notebooks. The provided notebooks write tables to the `dbo` schema.
2. Import
   [`1 - SQL Assessment to Silver.ipynb`](../Notebooks/1%20-%20SQL%20Assessment%20to%20Silver.ipynb).
3. Set its SQL mirror item parameter and run every cell.
4. Import
   [`2 - Cosmos Property Profiles to Silver.ipynb`](../Notebooks/2%20-%20Cosmos%20Property%20Profiles%20to%20Silver.ipynb).
5. Use Fabric Copilot for **only the first three code cells**: configure the
   default Silver lakehouse, define the mirror/table-path parameters, and read
   the mirrored Delta table into `raw`. Set the parameters to the actual lab
   names/path, not guessed source identifiers. All later cells contain supplied
   answer code; run them unchanged to normalize, transform, validate, and publish.
6. Import
   [`3 - ADLS Appeals to Silver and AI.ipynb`](../Notebooks/3%20-%20ADLS%20Appeals%20to%20Silver%20and%20AI.ipynb).
7. Run the ingestion and conformance cells now; the AI cells are used in Goal 3.

The completed notebook implementations are retained under
[`Notebooks/Answers`](https://github.com/nickTinMicrosoft/fabric-hackathon-attendee-accessor/tree/main/Notebooks/Answers) for facilitator support and
post-exercise comparison.

### Cosmos notebook: short Copilot demo, reliable finish

The three prompts constrain Copilot to a single cell and fixed variable names.
The source-reader prompt and reference handle Fabric item-list pagination.
If a generated cell fails, use that matching setup cell from the answer notebook
to continue; do not rewrite the remaining notebook with repeated `/fix` calls.

The supplied code handles both JSON-string nested columns and already-typed
Spark structs/arrays. It uses explicit schemas and rejects malformed JSON,
unknown synthetic flags, mismatched `id`/`parcelId` keys, invalid GeoJSON points,
and conflicting versions of the same parcel or inspection. Exact duplicates
collapse; missing or empty inspection histories do not remove property profiles.
Coordinates remain in `[longitude, latitude]` order, and inspection observations
remain arrays.

Both Silver DataFrames must pass column/type, coverage, key, date, and
relationship checks before either table is overwritten. `dbo.dim_parcel` from
notebook 1 is required for parcel validation. The final writes are separate
Delta transactions; after a storage failure, resolve it and rerun the supplied
publish cell. The output names and columns remain compatible with notebook 4.

## Optional dbt job route

dbt turns SQL transformations into models with dependencies, tests, and run
history. It does not replace mirroring or ingest the source databases. Fabric's
managed dbt job can read the mirrored data exposed through Lakehouse shortcuts
and transform Bronze tables into Silver Delta tables.

### Choose the right engine and source

- **Recommended: Lakehouse dbt job with `dbt-fabricspark`.** Read mirror table
  shortcuts and Bronze Lakehouse tables; write managed Delta tables to
  `SilverLakehouse.dbo`. This uses Spark SQL and preserves the notebook contract.
- **Optional comparison: Warehouse dbt job with `dbt-fabric`.** Read
  same-workspace Lakehouse tables through their SQL analytics endpoints and
  write to a separate Fabric Warehouse. This uses T-SQL and requires adapting
  later labs.

**Do not target a mirrored database or a Lakehouse SQL analytics endpoint for
dbt table writes.** Treat mirrors and their shortcuts as read-only sources.
The Lakehouse adapter executes Spark SQL through Fabric Livy; the Warehouse
adapter cannot write Silver Delta tables through the Lakehouse SQL endpoint.
See Microsoft's [dbt architecture patterns](https://learn.microsoft.com/fabric/data-factory/common-dbt-job-patterns).

### Prepare mirrored and Bronze inputs

1. Keep the Goal 1 SQL and Cosmos mirrors running and verify that the initial
   replication has completed for the tables you need.
2. In `BronzeLakehouse`, use **New shortcut > Microsoft OneLake** to expose
   mirrored tables under **Tables**, not Files. Start with SQL `Parcel` and
   `Assessment`; add the other SQL tables and the Cosmos property-profile
   table as you expand the exercise. Follow
   [Create shortcuts to mirrored tables](https://learn.microsoft.com/fabric/mirroring/explore-onelake-shortcut).
   Record the actual shortcut names and schemas; they need not match the
   mirror's display name.
3. Keep the existing `Files/appeals` ADLS shortcut. For a table-based dbt
   source, use a small ingestion notebook to read the chosen JSON or Parquet
   input and register a raw Delta table such as `appeals_raw` in Bronze.
   Do not assume a Files shortcut is a SQL table, and do not ingest both
   formats as separate copies of the same appeals.
4. Declare the input tables in dbt `sources.yml`, using the actual Lakehouse,
   schema, and table names. Use `source()` for raw inputs and `ref()` between
   dbt models. For a schema-enabled Bronze Lakehouse, the Spark relation is
   `BronzeLakehouse.<schema>.<table>`; older Lakehouses without schemas use
   two-part names. Verify resolution from the job before building models.
   Alternatively, put uniquely named raw shortcuts in `SilverLakehouse.dbo`
   and declare those as sources; shortcuts expose inputs without copying them.
   Never give a raw shortcut the same name as a Silver output model.

### Create and run the job

1. In the Fabric workspace, create a **dbt job**. You need Contributor or
   higher, permission to read the source data, and permission to write to the
   target Lakehouse. If the item or Lakehouse adapter is unavailable in your
   lab environment, use the notebook route and ask the facilitator to check
   availability and permissions.
2. Author or import a dbt project. Under **Adapter settings**, choose
   **Fabric Lakehouse** (`dbt-fabricspark`), connect to `SilverLakehouse`
   using Microsoft Entra authentication, and set the target schema to `dbo`.
   Use the compatible dbt Core runtime; the Fusion preview is not the
   Lakehouse path. Follow
   [Configure a dbt job](https://learn.microsoft.com/fabric/data-factory/dbt-job-configure).
3. Start with `stg_parcel` and `stg_assessment`, then build `dim_parcel` and
   `fact_assessment`. Use table materialization for the final Silver models
   so downstream notebooks can read their Delta files. Avoid custom output
   schemas for this exercise: a model-level `schema: silver` can produce a
   different schema instead of the required `dbo`.
4. Add the remaining models from the mapping below. Apply the transformation
   requirements in this guide, not just column renaming. For assessments,
   derive `assessed_value = land_value + improvement_value`; a computed
   source column might not be replicated by SQL mirroring.
5. Add dbt data tests, then run a build including the selected models and
   tests. Start with the selector `+fact_assessment` to build its upstream
   models, then build all models for the completed route. With a separately
   configured local dbt Core environment, the equivalent commands are
   `dbt build --select +fact_assessment` and `dbt build`.
6. Inspect the job logs and test results. Confirm that the final tables are
   physically in `SilverLakehouse.dbo`, compare row counts with the sources,
   and run the checks below before moving to Goal 3.

These are implementation suggestions, not a supplied runnable dbt project.
If you connect a project from GitHub, the managed job currently requires
`dbt_project.yml` at the repository root; use a separate dbt project repository
rather than assuming this site's notebooks are a dbt project. Keep credentials
in Fabric connections, never in project files. Check the current
[supported adapters and limitations](https://learn.microsoft.com/fabric/data-factory/dbt-job-overview)
and the Microsoft [Lakehouse adapter guide](https://github.com/microsoft/dbt-fabricspark).

### Suggested model mapping and tests

Write each final model below to `SilverLakehouse.dbo`:

- **SQL reference data:** map `Jurisdiction`, `Neighborhood`, and
  `PropertyClass` to `dim_jurisdiction`, `dim_neighborhood`, and
  `dim_property_class`. Trim labels, normalize names, and test unique/non-null
  keys and synthetic jurisdiction flags.
- **SQL properties:** map `Parcel` and `Building` to `dim_parcel` and
  `dim_building`. Type keys and coordinates; test building-to-parcel relationships.
- **SQL facts:** map `Assessment`, `Sale`, and `TaxRate` to `fact_assessment`,
  `fact_sale`, and `fact_tax_rate`. Cast dates/decimals and recompute assessed
  value. Test assessment uniqueness on `(parcel_id, tax_year)` and rate
  uniqueness on `(tax_year, property_class_code)`.
- **Cosmos profiles:** produce `property_profile` and `fact_inspection`.
  Inspect the actual mirrored schema; flatten structs or parse JSON as
  appropriate, and use Spark SQL `explode` for inspections.
- **Bronze appeals:** map `appeals_raw` to `fact_appeal`. Type dates, preserve
  narrative, and test unique/non-null `appeal_id`, synthetic flags, and valid
  parcel relationships.

Use built-in `not_null`, `unique`, and `relationships` tests where applicable.
Use singular SQL tests that return failing rows for composite-key duplicates,
negative monetary values, missing narratives, and false or null synthetic
flags. Reject or quarantine null business keys. Collapse exact duplicate rows;
for conflicting rows with the same key, define a deterministic winner using
a real ordering column or fail the check rather than arbitrarily keeping one.
See [dbt data tests](https://docs.getdbt.com/docs/build/data-tests).

### Suggested hackathon progression

Start small: replace only the SQL Parcel/Assessment notebook transformations
with dbt, while retaining notebooks for Cosmos and appeals. Do not then run
the SQL notebook unchanged: it overwrites the same outputs. Either let dbt own
all SQL Silver models or adapt the notebook to skip the dbt-owned tables.
Keep one writer per table, including on later reruns.

For the full route, move the remaining SQL, Cosmos, and appeal conformance into
dbt while retaining notebooks for raw-file ingestion and Goal 3 AI enrichment.
The AI cells must consume the dbt-produced `fact_appeal` without rerunning the
notebook's Silver ingestion cells and overwriting it.

Finally, orchestrate **source-readiness checks and raw-file ingestion > dbt
job and tests > Goal 3 AI enrichment > Goal 4 Gold build** in a Fabric pipeline
with success dependencies. Mirroring is continuous: a pipeline's start does
not guarantee a fresh or transactionally consistent snapshot across sources.
Check replication status and a source watermark where available before the
dbt step. For independent runs, use the dbt job's native schedule. Both options
are described in the [orchestration guidance](https://learn.microsoft.com/fabric/data-factory/common-dbt-job-patterns#choose-an-orchestration-model).

## Transformation requirements

### SQL

- convert names to `snake_case`
- trim strings and cast dates, booleans, and decimals explicitly
- reject null business keys
- deduplicate by the documented primary keys
- retain `is_synthetic`

### Cosmos DB

- map `id` and `parcelId` to one canonical `parcel_id`
- flatten jurisdiction, site, building, location, and current assessment
- preserve longitude before latitude from the GeoJSON coordinate array
- explode `inspections[]` into one row per inspection
- retain arrays only when downstream analysis needs them

### ADLS

- choose JSON or Parquet as the authoritative Bronze read
- cast submission and resolution dates
- preserve the original narrative unchanged
- validate `appeal_id`, `parcel_id`, `reason_code`, and `synthetic`
- prevent duplicate appeal IDs

## Quality checks

- every Silver parcel key exists in the SQL parcel source
- every Cosmos profile is synthetic and has a GeoJSON point
- every appeal is synthetic and has a nonempty narrative
- assessment values, sale prices, and requested adjustments are nonnegative
- inspection and appeal records join to valid parcel IDs

Reference: [Use notebooks in Fabric](https://learn.microsoft.com/fabric/data-engineering/how-to-use-notebook)

---

**Navigation:** [Previous: Goal 1](Fabric%20Hackathon%20-%20Goal%201.md) | [Next: Goal 3](Fabric%20Hackathon%20-%20Goal%203.md)
