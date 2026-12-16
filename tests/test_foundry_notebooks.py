import ast
from contextlib import contextmanager
import json
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest
from unittest.mock import patch

import openai


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / "Notebooks"
FOUNDRY = "3a - ADLS Appeals with Foundry AI.ipynb"


def load_notebook(name):
    return json.loads((NOTEBOOKS / name).read_text(encoding="utf-8"))


def code_cell(name, identifier):
    return "".join(next(cell for cell in load_notebook(name)["cells"] if cell.get("id") == identifier)["source"])


def helpers():
    namespace = {}
    exec(code_cell(FOUNDRY, "foundry-parameters"), namespace)
    exec(code_cell(FOUNDRY, "foundry-helpers"), namespace)
    namespace["chat_deployment"] = "lab-deployment"
    return namespace


def configuration(**overrides):
    return {
        "configuration_source": "manual",
        "foundry_endpoint": "https://lab.openai.azure.com",
        "chat_deployment": "lab-deployment",
        "key_vault_uri": "https://lab.vault.azure.net/",
        "foundry_key_secret_name": "foundry-key",
        **overrides,
    }


SIGNALS = {
    "sentiment": "negative", "summary": "The appeal requests a floor-area correction.",
    "reasonCode": "DATA_CORRECTION", "followUpRequired": True,
}


def completion(signals=None, finish="stop", refusal=None):
    return {
        "id": "test", "object": "chat.completion", "created": 1,
        "model": "lab-model-version",
        "choices": [{
            "index": 0, "finish_reason": finish,
            "message": {
                "role": "assistant", "refusal": refusal,
                "content": json.dumps(SIGNALS if signals is None else signals),
            },
        }],
    }


@contextmanager
def model_server(responses):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append({"path": self.path, "body": body})
            status, response = responses[min(len(requests) - 1, len(responses) - 1)]
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("retry-after-ms", "1")
            self.send_header("Content-Length", str(len(json.dumps(response).encode())))
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with openai.OpenAI(
            base_url=f"http://127.0.0.1:{server.server_port}/openai/v1/",
            api_key="local-test-not-a-secret", timeout=5, max_retries=3,
        ) as client:
            yield client, requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


class FoundryTests(unittest.TestCase):
    def setUp(self):
        self.ns = helpers()

    def test_notebooks_parse_and_reference_copies_match(self):
        for name in [
            "3 - ADLS Appeals to Silver and AI.ipynb", FOUNDRY,
            "4 - Property Assessment Gold Marts.ipynb",
        ]:
            with self.subTest(notebook=name):
                attendee = (NOTEBOOKS / name).read_bytes()
                self.assertEqual(attendee, (NOTEBOOKS / "Answers" / name).read_bytes())
                for cell in json.loads(attendee)["cells"]:
                    source = "".join(cell["source"])
                    if cell["cell_type"] == "code" and not source.startswith("%%"):
                        ast.parse(source)

    def test_manual_configuration_never_opens_a_library(self):
        config = self.ns["resolve_configuration"](configuration(), SimpleNamespace())
        self.assertEqual(config["foundry_endpoint"], "https://lab.openai.azure.com/openai/v1/")
        for endpoint in [
            "https://lab.services.ai.azure.com/openai/v1/",
            " https://lab.openai.azure.com/ ",
        ]:
            self.ns["normalize_endpoint"](endpoint)
        for endpoint in [
            "", "http://lab.openai.azure.com", "https://example.test",
            "https://lab.services.ai.azure.com/api/projects/lab",
            "https://lab.openai.azure.com/openai/deployments/model",
            "https://lab.openai.azure.com/?api-key=should-not-be-here",
            "https://user:password@lab.openai.azure.com",
        ]:
            with self.subTest(endpoint=endpoint), self.assertRaises(ValueError):
                self.ns["normalize_endpoint"](endpoint)
        with self.assertRaisesRegex(ValueError, "four nonsecret"):
            self.ns["resolve_configuration"](configuration(chat_deployment=""), SimpleNamespace())

    def test_explicit_library_configuration_and_safe_missing_values(self):
        values = configuration()
        library = SimpleNamespace(getVariable=lambda name: values[name])
        utils = SimpleNamespace(variableLibrary=SimpleNamespace(getLibrary=lambda name: library))
        resolved = self.ns["resolve_configuration"](
            {**values, "configuration_source": "variable_library", "variable_library_name": "lab"}, utils)
        self.assertEqual(resolved["chat_deployment"], "lab-deployment")

        def missing(name):
            raise KeyError("sensitive exception text")

        library.getVariable = missing
        with self.assertRaisesRegex(ValueError, "active Variable Library") as error:
            self.ns["resolve_configuration"](
                {**values, "configuration_source": "variable_library", "variable_library_name": "lab"}, utils)
        self.assertNotIn("sensitive", str(error.exception))

    def test_one_structured_request_with_bounded_sdk_retries(self):
        throttle = {"error": {"message": "retry", "type": "rate_limit", "code": "rate_limit"}}
        with model_server([(429, throttle), (200, completion())]) as (client, calls):
            result = self.ns["request_signals"](client, "Synthetic narrative")
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0]["path"], "/openai/v1/chat/completions")
        schema = calls[0]["body"]["response_format"]["json_schema"]
        self.assertTrue(schema["strict"])
        self.assertFalse(schema["schema"]["additionalProperties"])
        self.assertEqual(result["ai_follow_up"], "urgent_follow_up")
        self.assertEqual(result["ai_model"], "lab-model-version")

    def test_throttling_exhaustion_preserves_an_explicit_failure(self):
        throttle = {"error": {"message": "sensitive response text", "code": "rate_limit"}}
        row = SimpleNamespace(appeal_id="a1", narrative="Synthetic", narrative_sha256="hash")
        with model_server([(429, throttle)]) as (client, calls):
            result = self.ns["enrich_appeal"](client, row, "config-hash")
        self.assertEqual(len(calls), 4)
        self.assertEqual(result["ai_status"], "failed")
        self.assertIsNone(result["ai_sentiment"])
        self.assertIsNone(result["ai_follow_up"])
        self.assertIn("throttled", result["ai_error"])
        self.assertNotIn("sensitive", result["ai_error"])

    def test_refusals_truncation_and_invalid_schema_are_not_classifications(self):
        invalid = [
            completion(finish="length"), completion(refusal="Cannot comply"),
            completion({**SIGNALS, "followUpRequired": "false"}),
            completion({**SIGNALS, "summary": " "}),
            completion({**SIGNALS, "sentiment": "invented"}),
            completion({**SIGNALS, "unexpected": True}),
        ]
        row = SimpleNamespace(appeal_id="a1", narrative="Synthetic", narrative_sha256="hash")
        for response in invalid:
            with self.subTest(response=response):
                message = SimpleNamespace(**response["choices"][0]["message"])
                choice = SimpleNamespace(message=message, finish_reason=response["choices"][0]["finish_reason"])
                client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
                    create=lambda **kwargs: SimpleNamespace(choices=[choice], model="test"))))
                result = self.ns["enrich_appeal"](client, row, "config")
                self.assertEqual(result["ai_status"], "failed")
                self.assertIsNone(result["ai_follow_up"])
                self.assertIn("invalid_output", result["ai_error"])

    def test_configuration_changes_invalidate_success_cache(self):
        signature = self.ns["configuration_signature"]
        original = signature("https://lab.openai.azure.com/openai/v1/", "model-a")
        self.assertNotEqual(original, signature("https://lab.openai.azure.com/openai/v1/", "model-b"))
        self.ns["system_prompt"] += " Updated instructions."
        self.assertNotEqual(original, signature("https://lab.openai.azure.com/openai/v1/", "model-a"))

    def test_preflight_uses_key_vault_and_sanitizes_access_failures(self):
        self.ns["config"] = configuration()
        client = SimpleNamespace(close=lambda: None)
        credentials = SimpleNamespace(getSecret=lambda vault, name: "local-test-not-a-secret")
        self.ns["notebookutils"] = SimpleNamespace(credentials=credentials)
        self.ns["request_signals"] = lambda current, narrative: SIGNALS
        with patch("openai.OpenAI", return_value=client) as factory:
            exec(code_cell(FOUNDRY, "foundry-preflight"), self.ns)
        self.assertEqual(factory.call_args.kwargs["max_retries"], 3)
        self.assertNotIn("secret", self.ns)

        def forbidden(vault, name):
            raise RuntimeError("sensitive underlying exception")

        credentials.getSecret = forbidden
        with self.assertRaisesRegex(RuntimeError, "secret-read permissions") as error:
            exec(code_cell(FOUNDRY, "foundry-preflight"), self.ns)
        self.assertNotIn("sensitive", str(error.exception))

    def test_foundry_ingestion_skips_all_builtin_ai_imports_and_evaluation(self):
        notebook = load_notebook("3 - ADLS Appeals to Silver and AI.ipynb")
        namespace = {"ai_provider": "foundry"}
        ai_cells = [
            "".join(cell["source"]) for cell in notebook["cells"]
            if cell["cell_type"] == "code" and "".join(cell["source"]).startswith('if ai_provider == "fabric":')
        ]
        self.assertEqual(len(ai_cells), 2)
        for source in ai_cells:
            exec(source, namespace)
        self.assertNotIn("pdf", namespace)
        self.assertNotIn("evaluation", namespace)


@unittest.skipUnless(os.environ.get("RUN_SPARK_TESTS") == "1", "Spark integration runs in CI with Java 17")
class SparkFoundryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from delta import configure_spark_with_delta_pip
        from pyspark.sql import SparkSession

        cls.temp = tempfile.TemporaryDirectory()
        builder = (SparkSession.builder.master("local[2]").appName("foundry-notebook-tests")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "2")
            .config("spark.sql.warehouse.dir", str(Path(cls.temp.name) / "warehouse"))
            .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
            .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog"))
        cls.spark = configure_spark_with_delta_pip(builder).getOrCreate()
        cls.spark.sparkContext.setLogLevel("ERROR")
        cls.spark.sql("CREATE SCHEMA IF NOT EXISTS dbo")

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()
        cls.temp.cleanup()

    def setUp(self):
        self.ns = helpers()
        self.ns.update(configuration(), spark=self.spark, display=lambda frame: None)
        self.utils = SimpleNamespace()
        self.module_patch = patch.dict("sys.modules", {"notebookutils": self.utils})
        self.module_patch.start()
        self.addCleanup(self.module_patch.stop)
        for name in ["fact_appeal_foundry_ai", "fact_appeal_foundry_ai_sample", "appeal_foundry_ai_checkpoint"]:
            self.spark.sql(f"DROP TABLE IF EXISTS dbo.{name}")
        self.write_source([
            ("a1", "Synthetic first narrative.", "DATA_CORRECTION", "negative", True),
            ("a2", "Synthetic second narrative.", "DATA_CORRECTION", "negative", True),
        ])

    def write_source(self, rows):
        frame = self.spark.createDataFrame(
            rows, "appeal_id string, narrative string, reason_code string, ground_truth_sentiment string, synthetic boolean")
        frame.write.format("delta").mode("overwrite").saveAsTable("dbo.fact_appeal")

    def source(self):
        exec(code_cell(FOUNDRY, "foundry-source"), self.ns)

    def run_enrichment(self, client):
        self.ns["client"] = client
        exec(code_cell(FOUNDRY, "foundry-run"), self.ns)

    def test_source_rejects_unknown_synthetic_flags_duplicates_and_blank_text(self):
        cases = [
            [("a1", "Synthetic", "DATA_CORRECTION", "neutral", None)],
            [("a1", "Synthetic", "DATA_CORRECTION", "neutral", False)],
            [("a1", " ", "DATA_CORRECTION", "neutral", True)],
            [("a1", "One", "DATA_CORRECTION", "neutral", True),
             ("a1", "Two", "DATA_CORRECTION", "neutral", True)],
        ]
        for rows in cases:
            with self.subTest(rows=rows):
                self.write_source(rows)
                with self.assertRaises(ValueError):
                    self.source()

    def test_samples_full_run_resume_failures_and_gold_gates(self):
        self.ns["sample_size"] = 1
        self.source()
        with model_server([(200, completion())]) as (client, calls):
            self.run_enrichment(client)
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.spark.table("dbo.fact_appeal_foundry_ai_sample").count(), 1)
        self.assertFalse(self.spark.catalog.tableExists("dbo.fact_appeal_foundry_ai"))

        self.ns["run_mode"] = "full"
        self.source()
        forbidden = {"error": {"message": "not printed", "code": "forbidden"}}
        with model_server([(403, forbidden)]) as (client, calls):
            self.run_enrichment(client)
        self.assertEqual(len(calls), 1)
        output = self.spark.table("dbo.fact_appeal_foundry_ai")
        self.assertEqual(output.count(), 2)
        self.assertEqual(output.filter("ai_status = 'failed'").count(), 1)
        self.assertEqual(output.filter("ai_status = 'success'").count(), 1)
        self.ns["appeal_ai_source_table"] = "fact_appeal_foundry_ai"
        exec(code_cell("4 - Property Assessment Gold Marts.ipynb", "gold-ai-validation"), self.ns)
        validate = self.ns["validate_ai_for_gold"]
        base = self.spark.table("dbo.fact_appeal")
        with self.assertRaisesRegex(ValueError, "failed"):
            validate(output, base)

        self.source()
        with model_server([(200, completion())]) as (client, calls):
            self.run_enrichment(client)
        self.assertEqual(len(calls), 1)
        output = self.spark.table("dbo.fact_appeal_foundry_ai")
        validate(output, base)
        self.source()
        with model_server([(200, completion())]) as (client, calls):
            self.run_enrichment(client)
        self.assertEqual(calls, [])
        exec(code_cell(FOUNDRY, "foundry-evaluation"), self.ns)
        with self.assertRaisesRegex(ValueError, "sample"):
            validate(self.spark.table("dbo.fact_appeal_foundry_ai_sample"), base)
        with self.assertRaisesRegex(ValueError, "cover"):
            validate(output.limit(1), base)

        self.write_source([
            ("a1", "Changed synthetic narrative.", "DATA_CORRECTION", "negative", True),
            ("a2", "Synthetic second narrative.", "DATA_CORRECTION", "negative", True),
        ])
        with self.assertRaisesRegex(ValueError, "cover"):
            validate(output, self.spark.table("dbo.fact_appeal"))
        self.source()
        with model_server([(200, completion())]) as (client, calls):
            self.run_enrichment(client)
        self.assertEqual(len(calls), 1)
        validate(self.spark.table("dbo.fact_appeal_foundry_ai"), self.spark.table("dbo.fact_appeal"))


if __name__ == "__main__":
    unittest.main()
