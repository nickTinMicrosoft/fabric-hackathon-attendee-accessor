---
layout: page
title: Goal 3 - Apply AI to assessment appeals
---

# Goal 3: Derive intelligence from appeal narratives

Use Fabric AI functions to transform free-text appeal narratives into governed,
analytics-ready signals. Keep the original narrative and store AI output in new
columns.

## Deliverables

- sentiment label
- concise appeal summary
- normalized appeal-reason classification
- urgency or follow-up indicator
- evaluation against `ground_truth_sentiment`
- enriched Delta table suitable for Gold analytics

## Suggested approach

Continue with
[`3 - ADLS Appeals to Silver and AI.ipynb`](../Notebooks/3%20-%20ADLS%20Appeals%20to%20Silver%20and%20AI.ipynb).

Use the built-in functions appropriate to your Fabric runtime:

- `ai.analyze_sentiment`
- `ai.summarize`
- `ai.classify`
- `ai.extract`

Reference: [AI functions in Fabric](https://learn.microsoft.com/fabric/data-science/ai-functions/overview)

### Alternate Foundry path

For a complete Foundry route, set `ai_provider = "foundry"` in notebook 3
and use **Run all**. This creates `dbo.fact_appeal` without importing or calling
Fabric's built-in AI functions. Then import
[`3a - ADLS Appeals with Foundry AI.ipynb`](../Notebooks/3a%20-%20ADLS%20Appeals%20with%20Foundry%20AI.ipynb)
and attach `SilverLakehouse`. The original `ai_provider = "fabric"` default
continues to run the built-in path.

Notebook 3a uses the OpenAI SDK and Foundry's `/openai/v1/` model endpoint.
It makes one structured-output request per appeal for all four signals.
There is no required Variable Library and no dated `api_version`.

#### Facilitator preparation

- Deploy a chat model that supports strict JSON-schema output, such as a
  compatible `gpt-4o-mini` deployment. Verify its supported parameters and quota.
- Where key authentication is enabled, store the resource key in Azure Key
  Vault. Grant each lab identity secret-read access and confirm that Fabric can
  reach both the vault and the model endpoint. A shared resource key is for this
  controlled synthetic lab only; rotate it and revoke temporary access afterward.
- Supply four nonsecret values for the notebook's setup cell:
  `foundry_endpoint`, `chat_deployment`, `key_vault_uri`, and
  `foundry_key_secret_name`. Do not commit environment-specific values.
- Use the **model resource endpoint**, such as
  `https://<resource>.openai.azure.com/` or
  `https://<resource>.services.ai.azure.com/openai/v1/`, not a Foundry project URL.
- Ensure `openai>=1.99.5,<3` is installed in the Fabric session/environment. If
  needed, run `%pip install "openai>=1.99.5,<3"` in a new Fabric cell and restart
  the session if prompted.

The notebook deliberately does not assume that a Fabric notebook token can
authenticate to Foundry. Entra authentication requires a separately verified
token flow and Foundry permissions; it is not an automatic fallback.

#### Run and recover

1. Fill in the four settings in notebook 3a; keep
   `configuration_source = "manual"`. Use **Run all**. Configuration and source
   checks run before a single synthetic, billable preflight request.
2. The default `run_mode = "sample"` processes five appeals, ordered by ID,
   into `dbo.fact_appeal_foundry_ai_sample`. Review the output and metrics.
   The production/full table is untouched.
3. Set `run_mode = "full"` and run again. Every appeal is retained in
   `dbo.fact_appeal_foundry_ai`, including failed rows with null signals and
   sanitized `ai_error` values. A run with failures ends with an explicit error.
4. Fix any reported access, deployment, network, quota, or model-output issue
   and rerun. Successful requests in `dbo.appeal_foundry_ai_checkpoint` are
   reused for unchanged inputs/configuration; failures are retried. The SDK
   retries transient request failures up to three times. Keep concurrency low
   because attendees share deployment quota.
5. After a successful full run, set notebook 4's
   `appeal_ai_source_table = "fact_appeal_foundry_ai"`. Gold checks coverage,
   current narratives, signal validity, and successful full-run status before
   writing marts. Never point Gold at the sample table.

Each rerun still makes the one synthetic preflight request. Checkpoints include
the narrative hash and an endpoint/deployment/prompt/schema/token-limit
signature. If a deployment is updated in place, use a new `checkpoint_table`
name to force fresh enrichment. Do not run multiple copies concurrently
against the same checkpoint/output tables.

Advanced option: set `configuration_source = "variable_library"` and define
the same four settings in the active value set of `HackathonVariables`. Only
this mode accesses the library; missing values produce a setup error.

References: [Foundry v1 API](https://learn.microsoft.com/azure/foundry/openai/api-version-lifecycle),
[structured outputs](https://learn.microsoft.com/azure/foundry/openai/how-to/structured-outputs),
and [NotebookUtils credentials](https://learn.microsoft.com/fabric/data-engineering/notebookutils/notebookutils-credentials).

## Classification taxonomy

Start with these supplied categories, then document any changes:

- `COMPARABLE_SALES`
- `PROPERTY_CONDITION`
- `DATA_CORRECTION`
- `CLASSIFICATION`
- `RENOVATION_TIMING`
- `INFORMATION_REQUEST`

## Evaluation

The seed data includes `ground_truth_sentiment` for technical evaluation.
Calculate at least:

- total enriched records
- enrichment failure or null rate
- sentiment accuracy
- a confusion matrix by ground-truth and predicted sentiment
- reason-code agreement between the supplied and AI-derived classifications

Review examples where the model disagrees with the label. A useful solution
does not hide uncertain or failed enrichment.

## Responsible AI checks

- Do not infer protected or personal characteristics.
- Do not use sentiment as an automatic approval or rejection rule.
- Treat summaries and classifications as decision support.
- Preserve lineage to the source appeal.
- Include model or function metadata and an enrichment timestamp when possible.

## Optional extensions

- extract property-condition topics
- detect requests needing human follow-up
- generate embeddings for semantic similarity among appeal narratives
- compare sentiment or themes by neighbourhood without ranking individuals

---

**Navigation:** [Previous: Goal 2](Fabric%20Hackathon%20-%20Goal%202.md) | [Next: Goal 4](Fabric%20Hackathon%20-%20Goal%204.md)
