# Fabric notebooks

Import these notebooks into a Fabric workspace and run them in order. Each
notebook exposes logical Fabric item names near the top so it can be adapted to
the lab without embedding Azure server, database, or storage names.

| Order | Notebook | Purpose |
|---|---|---|
| 1 | `1 - SQL Assessment to Silver.ipynb` | Conform mirrored SQL parcel, assessment, sale, and reference tables |
| 2 | `2 - Cosmos Property Profiles to Silver.ipynb` | Three Copilot setup/read exercises, then supplied normalization, profile/inspection transformations, checks, and Delta writes |
| 3 | `3 - ADLS Appeals to Silver and AI.ipynb` | Load appeals; `ai_provider = "fabric"` enriches with built-in AI, `"foundry"` runs ingestion only |
| 3a | `3a - ADLS Appeals with Foundry AI.ipynb` | Foundry structured enrichment with one setup cell, Key Vault authentication, sample/full modes, and resumable checkpoints |
| 4 | `4 - Property Assessment Gold Marts.ipynb` | Build joined analytical marts in the Gold Lakehouse |
| 5 | `5 - Property Assessment Data Agent Lab.ipynb` | Build the Gold ontology, configure agent grounding, and evaluate relationship-aware questions |

Completed reference versions are available in [`Answers`](Answers/). Notebook 2
in the main folder leaves **only the first three code cells** empty for Copilot:
configure Silver, set two parameters, and read the mirror. Every later cell
contains runnable answer code. The answer notebook fills in those same three
setup cells and shares all downstream code with the attendee notebook.

After generating and running the first three cells, run the supplied cells
unchanged. They normalize nested JSON strings or typed structs/arrays, validate
keys/synthetic flags/coordinates, and build `dbo.property_profile` and
`dbo.fact_inspection`. Both outputs are checked before either overwrite starts.
Run notebook 1 first: `dbo.dim_parcel` supplies the authoritative parcel keys.
If a generated setup cell fails, use the matching reference cell rather than
repeatedly rewriting the supplied transformations with `/fix`.

## Expected workspace items

- an Azure SQL mirrored database
- a Cosmos DB mirrored database
- `BronzeLakehouse` with an `appeals` shortcut
- `SilverLakehouse` with Lakehouse schemas enabled
- `GoldLakehouse` with Lakehouse schemas enabled
- `PropertyAssessmentOntology` created during Goal 4
- a Foundry model deployment and Key Vault secret/read permissions for notebook 3a
- optionally `HackathonVariables` only if notebook 3a selects `variable_library` configuration

If your facilitator uses different Fabric item names, change the parameter cell
in the relevant notebook. Do not insert source credentials into notebook cells.

## Foundry quick start

1. Run notebook 3 with `ai_provider = "foundry"`; this skips built-in AI calls.
2. In notebook 3a, fill in `foundry_endpoint`, `chat_deployment`, `key_vault_uri`,
   and `foundry_key_secret_name`. No API key, library, or API version is needed
   in the setup cell. Use `openai>=1.99.5,<3` in the Fabric environment.
3. Run all cells in the default sample mode. Review
   `dbo.fact_appeal_foundry_ai_sample`, then set `run_mode = "full"` and rerun.
4. Resolve any failures and rerun; successful checkpoints are reused. After a
   successful full run, choose `fact_appeal_foundry_ai` in notebook 4.

See [Goal 3](../Documents/Fabric%20Hackathon%20-%20Goal%203.md) for facilitator
permissions, supported endpoint formats, quota handling, and cache invalidation.
Do not run two copies concurrently against the same checkpoint/output tables.

## Safety

All records are synthetic. Notebook outputs are analytical demonstrations and
must not be used for real property valuation, taxation, or appeal decisions.
