import ast
import copy
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
NAME = "2 - Cosmos Property Profiles to Silver.ipynb"


def notebook(answer=False):
    folder = ROOT / "Notebooks"
    if answer:
        folder /= "Answers"
    return json.loads((folder / NAME).read_text(encoding="utf-8"))


def code(identifier, answer=False):
    return "".join(next(cell for cell in notebook(answer)["cells"] if cell["id"] == identifier)["source"])


class CosmosNotebookTests(unittest.TestCase):
    def test_exactly_first_three_code_cells_are_exercises_with_a_complete_reference(self):
        attendee = [cell for cell in notebook()["cells"] if cell["cell_type"] == "code"]
        answer = [cell for cell in notebook(True)["cells"] if cell["cell_type"] == "code"]
        self.assertEqual(len(attendee), 7)
        self.assertTrue(all(not cell["source"] for cell in attendee[:3]))
        self.assertTrue(all(cell["source"] for cell in attendee[3:]))
        self.assertTrue(all(cell["source"] for cell in answer))
        self.assertEqual(attendee[3:], answer[3:])
        prompts = [cell for cell in notebook()["cells"] if "```text" in "".join(cell["source"])]
        self.assertEqual(len(prompts), 3)
        for cell in answer:
            source = "".join(cell["source"])
            if source.startswith("%%configure"):
                self.assertEqual(json.loads(source.split("\n", 1)[1]),
                                 {"defaultLakehouse": {"name": "SilverLakehouse"}})
            else:
                ast.parse(source)

    def resolver(self, pages):
        responses = []
        for page in pages:
            response = Mock()
            response.json.return_value = page
            responses.append(response)
        requests = SimpleNamespace(get=Mock(side_effect=responses))
        namespace = {
            "requests": requests, "workspace_id": "workspace-test",
            "notebookutils": SimpleNamespace(credentials=SimpleNamespace(
                getToken=lambda audience: "local-test-token")),
        }
        source = ast.parse(code("cosmos-reader", True))
        functions = [node for node in source.body if isinstance(node, ast.FunctionDef)]
        exec(compile(ast.Module(body=functions, type_ignores=[]), "<resolver>", "exec"), namespace)
        return namespace["resolve_item_id"], requests.get

    def test_mirror_discovery_searches_all_pages_without_following_external_urls(self):
        resolve, get = self.resolver([
            {"value": [], "continuationToken": "next-page",
             "continuationUri": "https://not-a-fabric-endpoint.test"},
            {"value": [{"displayName": "Lab mirror", "type": "MirroredDatabase", "id": "mirror-test"}]},
        ])
        self.assertEqual(resolve("Lab mirror", "MirroredDatabase"), "mirror-test")
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args_list[0].args[0], get.call_args_list[1].args[0])
        self.assertEqual(get.call_args_list[1].kwargs["params"]["continuationToken"], "next-page")
        self.assertEqual(get.call_args_list[1].kwargs["timeout"], 60)

    def test_ambiguous_names_and_repeated_pagination_tokens_stop_discovery(self):
        item = {"displayName": "Mirror", "type": "MirroredDatabase", "id": "one"}
        cases = [
            ([{"value": [], "continuationToken": "again"},
              {"value": [], "continuationToken": "again"}], "repeated"),
            ([{"value": [item], "continuationToken": "next"},
              {"value": [{**item, "id": "two"}]}], "found 2"),
            ([{"value": [{**item, "type": "Lakehouse"}]}], "found 0"),
        ]
        for pages, expected in cases:
            with self.subTest(expected=expected):
                resolve, _ = self.resolver(pages)
                with self.assertRaisesRegex(ValueError, expected):
                    resolve("Mirror", "MirroredDatabase")


DOCUMENT = {
    "id": "SUD-00001", "parcelId": "SUD-00001", "documentType": "propertyProfile",
    "synthetic": True, "neighborhoodId": "LAKE", "neighborhoodName": "Lake Junction",
    "jurisdiction": {"countryCode": "CA", "regionCode": "ON", "currencyCode": "CAD"},
    "location": {"type": "Point", "coordinates": [-81.06, 46.43]},
    "site": {
        "syntheticAddress": "101 Boreal Avenue", "propertyClassCode": "RES",
        "zoningCode": "R-1", "lotAreaSquareMetres": 429,
    },
    "building": {"type": "residence", "yearBuilt": 1956, "floorAreaSquareMetres": 86, "condition": "good"},
    "currentAssessment": {"taxYear": 2026, "assessedValue": 220000, "confidenceScore": 0.82},
    "inspections": [{
        "inspectionId": "INS-00001-01", "inspectionDate": "2026-01-12",
        "inspectionType": "exteriorReview", "condition": "good",
        "observations": ["building condition reviewed"], "followUpRequired": True,
    }],
}


@unittest.skipUnless(os.environ.get("RUN_SPARK_TESTS") == "1", "Spark integration runs in CI with Java 17")
class SparkCosmosTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from delta import configure_spark_with_delta_pip
        from pyspark.sql import SparkSession

        cls.temp = tempfile.TemporaryDirectory()
        builder = (SparkSession.builder.master("local[2]").appName("cosmos-notebook-tests")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "2")
            .config("spark.sql.ansi.enabled", "true")
            .config("spark.sql.warehouse.dir", str(Path(cls.temp.name) / "warehouse"))
            .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
            .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog"))
        cls.spark = configure_spark_with_delta_pip(builder).getOrCreate()
        cls.spark.sparkContext.setLogLevel("ERROR")
        cls.spark.sql("CREATE SCHEMA IF NOT EXISTS dbo")
        cls.source_schema = cls.spark.read.json(
            cls.spark.sparkContext.parallelize([json.dumps(DOCUMENT)])).schema

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()
        cls.temp.cleanup()

    def setUp(self):
        self.ns = {"spark": self.spark}
        exec(code("cosmos-normalize").split('\nif "raw" not in globals():')[0], self.ns)
        exec(code("cosmos-profiles").rsplit("\nprofiles = build_profiles", 1)[0], self.ns)
        exec(code("cosmos-inspections").rsplit("\ninspections = build_inspections", 1)[0], self.ns)
        exec(code("cosmos-publish").rsplit("\npublish_silver(", 1)[0], self.ns)
        self.attached = SimpleNamespace(displayName="SilverLakehouse")
        utils = SimpleNamespace(lakehouse=SimpleNamespace(get=lambda: self.attached))
        self.modules = patch.dict("sys.modules", {"notebookutils": utils})
        self.modules.start()
        self.addCleanup(self.modules.stop)
        for table in ["property_profile", "fact_inspection"]:
            self.spark.sql(f"DROP TABLE IF EXISTS dbo.{table}")
        self.keys = self.spark.createDataFrame([("SUD-00001",), ("SUD-00002",), ("SUD-00003",)], "parcel_id string")
        self.keys.write.format("delta").mode("overwrite").saveAsTable("dbo.dim_parcel")

    def raw(self, documents, strings=False):
        from pyspark.sql import types as T

        if not strings:
            return self.spark.createDataFrame(documents, self.source_schema)
        groups = self.ns["nested_schemas"]
        schema = T.StructType([
            T.StructField(field.name, T.StringType() if field.name in groups else field.dataType)
            for field in self.source_schema.fields
        ])
        rows = [
            {**document, **{
                key: json.dumps(document[key]) if document.get(key) is not None else None
                for key in groups
            }} for document in documents
        ]
        return self.spark.createDataFrame(rows, schema)

    def transform(self, frame):
        documents = self.ns["normalize_documents"](frame)
        return (documents, self.ns["build_profiles"](documents), self.ns["build_inspections"](documents))

    def test_json_strings_and_typed_documents_produce_the_same_silver_rows(self):
        typed = self.transform(self.raw([DOCUMENT]))
        strings = self.transform(self.raw([DOCUMENT], strings=True))
        for index in [1, 2]:
            self.assertEqual(typed[index].collect(), strings[index].collect())
        profile = typed[1].first()
        inspection = typed[2].first()
        self.assertAlmostEqual(profile.longitude, -81.06)
        self.assertAlmostEqual(profile.latitude, 46.43)
        self.assertEqual(profile.current_assessed_value, 220000)
        self.assertEqual(inspection.observations, ["building condition reviewed"])
        self.assertTrue(inspection.follow_up_required)
        self.ns["validate_silver"](*typed, self.keys)

    def test_empty_missing_histories_and_exact_duplicates_do_not_lose_profiles(self):
        empty = {**DOCUMENT, "id": "SUD-00002", "parcelId": "SUD-00002", "inspections": []}
        absent = {**DOCUMENT, "id": "SUD-00003", "parcelId": "SUD-00003", "inspections": None}
        repeated = copy.deepcopy(DOCUMENT)
        repeated["inspections"] *= 2
        transformed = self.transform(self.raw([repeated, repeated, empty, absent], strings=True))
        counts = self.ns["validate_silver"](*transformed, self.keys)
        self.assertEqual(counts, {"profiles": 3, "inspections": 1, "follow_up": 1})
        raw = self.raw([absent]).drop("inspections", "parcelId")
        transformed = self.transform(raw)
        self.assertEqual(transformed[1].first().parcel_id, "SUD-00003")
        self.assertEqual(transformed[2].count(), 0)
        self.ns["validate_silver"](*transformed, self.keys)

    def test_invalid_source_flags_keys_json_and_short_coordinates_are_actionable(self):
        from pyspark.sql import functions as F

        invalid = [
            ({**DOCUMENT, "synthetic": None}, "explicitly synthetic"),
            ({**DOCUMENT, "synthetic": False}, "explicitly synthetic"),
            ({**DOCUMENT, "id": "different"}, "id and parcelId disagree"),
            ({**DOCUMENT, "location": {"type": "Point", "coordinates": [-81.06]}}, "GeoJSON"),
        ]
        for document, message in invalid:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    self.ns["normalize_documents"](self.raw([document]))
        malformed = self.raw([DOCUMENT], strings=True).withColumn("building", F.lit("{not-json"))
        with self.assertRaisesRegex(ValueError, "Nested Cosmos JSON"):
            self.ns["normalize_documents"](malformed)
        with self.assertRaisesRegex(ValueError, "Missing required"):
            self.ns["normalize_documents"](self.raw([DOCUMENT]).drop("jurisdiction"))

    def test_conflicting_parcel_and_inspection_versions_are_not_arbitrarily_dropped(self):
        changed = copy.deepcopy(DOCUMENT)
        changed["building"]["condition"] = "poor"
        with self.assertRaisesRegex(ValueError, "Conflicting profiles"):
            self.transform(self.raw([DOCUMENT, changed]))
        changed = copy.deepcopy(DOCUMENT)
        changed["inspections"].append({
            **changed["inspections"][0], "observations": ["different observations"]})
        transformed = self.transform(self.raw([changed]))
        with self.assertRaisesRegex(ValueError, "Conflicting inspection"):
            self.ns["validate_silver"](*transformed, self.keys)

    def test_checks_precede_both_overwrites_and_valid_outputs_publish_to_delta(self):
        from pyspark.sql import functions as F

        transformed = self.transform(self.raw([DOCUMENT], strings=True))
        sentinel = self.spark.createDataFrame([("unchanged",)], "marker string")
        for table in ["property_profile", "fact_inspection"]:
            sentinel.write.format("delta").mode("overwrite").saveAsTable(f"dbo.{table}")
        documents, profiles, inspections = transformed
        bad = inspections.withColumn("inspection_date", F.lit(None).cast("date"))
        with self.assertRaisesRegex(ValueError, "valid date"):
            self.ns["publish_silver"](documents, profiles, bad)
        for table in ["property_profile", "fact_inspection"]:
            self.assertEqual(self.spark.table(f"dbo.{table}").first().marker, "unchanged")
        self.attached.displayName = "WrongLakehouse"
        with self.assertRaisesRegex(ValueError, "Attach SilverLakehouse"):
            self.ns["publish_silver"](*transformed)
        self.attached.displayName = "SilverLakehouse"
        self.ns["publish_silver"](*transformed)
        self.assertEqual(self.spark.table("dbo.property_profile").count(), 1)
        self.assertEqual(self.spark.table("dbo.fact_inspection").count(), 1)
        self.assertEqual(self.spark.table("dbo.fact_inspection").schema["observations"].dataType.simpleString(),
                         "array<string>")
        unknown = self.keys.filter(F.col("parcel_id") != "SUD-00001")
        with self.assertRaisesRegex(ValueError, "do not exist"):
            self.ns["validate_silver"](*transformed, unknown)


if __name__ == "__main__":
    unittest.main()
