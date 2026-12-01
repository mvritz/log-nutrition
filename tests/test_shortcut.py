import json
import plistlib
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_shortcut as b


class PayloadTests(unittest.TestCase):
    def setUp(self):
        self.raw = (ROOT / "examples/single-meal.json").read_text()
        self.meal = json.loads(self.raw)

    def accepts(self, raw):
        return re.fullmatch(b.VALID_PAYLOAD, raw) is not None

    def test_examples_and_known_zero(self):
        for path in (ROOT / "examples").glob("*.json"):
            self.assertTrue(self.accepts(path.read_text()), path.name)
        meal = self.meal | {"meal": '🍚 with "salmon" and braces {}', "nutrition": {
            "fat_g": 0, "sugar_g": None, "water_ml": 2.5e2,
        }}
        raw = json.dumps(meal)
        self.assertTrue(self.accepts(raw))
        self.assertEqual(re.findall(b.SUPPLIED, raw), ["fat_g", "water_ml"])
        self.assertTrue(self.accepts(json.dumps(meal | {"nutrition": {}})))
        self.assertTrue(self.accepts(raw.replace("250.0", "2.5e+2")))

    def test_invalid_quantities(self):
        for bad in (-1, "0", True, {}, [], float("nan"), float("inf"), 1e100):
            with self.subTest(bad=bad):
                self.assertFalse(self.accepts(json.dumps(self.meal | {"nutrition": {"protein_g": bad}})))

    def test_calories_and_potassium_require_a_supplied_number(self):
        cases = [
            ({}, []),
            ({"calories_kcal": 215}, ["calories_kcal"]),
            ({"potassium_mg": 430}, ["potassium_mg"]),
            ({"calories_kcal": 0, "potassium_mg": None}, ["calories_kcal"]),
            ({"calories_kcal": None, "potassium_mg": 0}, ["potassium_mg"]),
            ({"calories_kcal": 215, "potassium_mg": 430}, ["calories_kcal", "potassium_mg"]),
        ]
        for nutrition, expected in cases:
            with self.subTest(nutrition=nutrition):
                raw = json.dumps(self.meal | {"nutrition": nutrition})
                self.assertTrue(self.accepts(raw))
                self.assertEqual(re.findall(b.SUPPLIED, raw), expected)

    def test_new_fields_accept_numbers_and_skip_missing_or_null_values(self):
        fields = [
            "biotin_mcg", "chloride_mg", "chromium_mcg", "copper_mg", "folate_mcg",
            "iodine_mcg", "manganese_mg", "molybdenum_mcg", "niacin_mg",
            "pantothenic_acid_mg", "riboflavin_mg", "selenium_mcg", "thiamin_mg",
            "alcohol_standard_drinks",
        ]
        for value, expected in [(0.5, fields), (None, [])]:
            nutrition = dict.fromkeys(fields, value)
            raw = json.dumps(self.meal | {"nutrition": nutrition})
            self.assertTrue(self.accepts(raw))
            self.assertEqual(re.findall(b.SUPPLIED, raw), expected)
        self.assertEqual(re.findall(b.SUPPLIED, json.dumps(self.meal | {"nutrition": {}})), [])

    def test_invalid_structure(self):
        invalid = [
            "",
            "[]",
            "x" + self.raw,
            self.raw + "extra",
            "[" + self.raw + ",]",
            self.raw.replace('"version": 1', '"version": 1, "version": 1'),
            self.raw.replace('"protein_g": 48', '"protein_g": 48, "protein_g": 9'),
            self.raw.replace('"protein_g": 48', '"not_a_nutrient_g": 48'),
            self.raw.replace('"protein_g": 48', '"protein_g": null, "protein_g": 7'),
            self.raw.replace('"version": 1,', ''),
            self.raw.replace('"meal": "Chicken and rice"', '"meal": ""'),
            self.raw.replace('"version": 1', '"version": 2'),
            self.raw.replace(self.meal["id"], "../../another-file"),
            "[" + self.raw + "," + self.raw.replace('"calories_kcal": 650', '"calories_kcal": -1') + "]",
        ]
        for raw in invalid:
            with self.subTest(raw=raw[:100]):
                self.assertFalse(self.accepts(raw))

    def test_timestamps(self):
        for stamp in ["2000-02-29T23:59:59Z", "2024-02-29T08:00:00.123+05:30"]:
            self.assertTrue(self.accepts(json.dumps(self.meal | {"timestamp": stamp})))
        for stamp in ["2026-02-29T08:00:00Z", "1900-02-29T08:00:00Z", "2026-11-31T08:00:00Z",
                      "2026-11-30T08:00:00", "2026-11-30T24:00:00Z", "2026-11-30T13:00:00+25:00",
                      "2026-11-30T13:00:00+14:15", "2026-11-30T13:00:00-05:07"]:
            self.assertFalse(self.accepts(json.dumps(self.meal | {"timestamp": stamp})))

    def test_health_timestamp_text_retains_time_and_offset(self):
        for stamp, expected in [
            ("2025-01-20T19:53:00-05:00", "2025-01-20 19:53:00 GMT-05:00"),
            ("2026-06-30T19:53:41-04:00", "2026-06-30 19:53:41 GMT-04:00"),
            ("2026-11-30T00:53:00Z", "2026-11-30 00:53:00 GMT"),
            ("2026-11-30T19:53:00.125+05:45", "2026-11-30 19:53:00 GMT+05:45"),
        ]:
            with self.subTest(stamp=stamp):
                self.assertTrue(self.accepts(json.dumps(self.meal | {"timestamp": stamp})))
                template = re.sub(r"\$(\d)", lambda m: r"\g<" + m[1] + ">", b.SHORTCUT_DATE_REPLACEMENT)
                self.assertEqual(re.sub(b.SHORTCUT_DATE_PATTERN, template, stamp), expected)


class BuildTests(unittest.TestCase):
    def test_artifacts_match_generator(self):
        self.assertEqual(json.loads((ROOT / "schema/nutrition.schema.json").read_text()), b.schema())
        self.assertEqual(plistlib.loads((ROOT / "LogNutrition.unsigned.shortcut").read_bytes()), b.build())
        self.assertTrue((ROOT / "LogNutrition.shortcut").read_bytes().startswith(b"AEA1"))

    def test_action_wiring(self):
        workflow = b.build()
        self.assertEqual(workflow["WFWorkflowTypes"], ["ActionExtension"])
        self.assertEqual(workflow["WFWorkflowInputContentItemClasses"], ["WFStringContentItem"])

        def references(value):
            if isinstance(value, dict):
                if value.get("Type") == "ActionOutput":
                    yield value["OutputUUID"]
                for item in value.values():
                    yield from references(item)
            elif isinstance(value, list):
                for item in value:
                    yield from references(item)

        stack, outputs, logged = [], {}, []
        for row in workflow["WFWorkflowActions"]:
            action = row["WFWorkflowActionIdentifier"]
            p = row["WFWorkflowActionParameters"]
            self.assertTrue(set(references(p)).issubset(outputs), p)
            if "UUID" in p:
                self.assertNotIn(p["UUID"], outputs)
                outputs[p["UUID"]] = row
            if "GroupingIdentifier" in p:
                group = (action, p["GroupingIdentifier"])
                mode = p["WFControlFlowMode"]
                if mode == 0:
                    stack.append(group)
                elif mode == 1:
                    self.assertEqual(stack[-1], group)
                else:
                    self.assertEqual(stack.pop(), group)
            if action.endswith("." + b.HEALTH):
                logged.append(p)
        self.assertFalse(stack)
        self.assertEqual(len(logged), 40)
        for (key, _, kind, unit), p in zip(b.METRICS, logged):
            self.assertEqual(p["WFQuantitySampleType"], kind)
            dates = set(references(p["WFQuantitySampleDate"]))
            self.assertEqual(len(dates), 1)
            date_action = outputs[dates.pop()]
            self.assertEqual(date_action["WFWorkflowActionIdentifier"], "is.workflow.actions.text.replace")
            date_params = date_action["WFWorkflowActionParameters"]
            self.assertEqual(date_params["WFReplaceTextFind"], b.SHORTCUT_DATE_PATTERN)
            self.assertEqual(date_params["WFReplaceTextReplace"], b.SHORTCUT_DATE_REPLACEMENT)
            date_input, = references(date_params["WFInput"])
            self.assertEqual(outputs[date_input]["WFWorkflowActionParameters"]["WFDictionaryKey"], "timestamp")
            self.assertEqual(p["WFQuantitySampleQuantity"]["Value"]["Unit"], unit)
            source = outputs[p["WFQuantitySampleQuantity"]["Value"]["Magnitude"]["OutputUUID"]]
            if key.endswith("_mcg"):
                self.assertEqual(source["WFWorkflowActionParameters"]["WFMathOperand"], 1000)
            else:
                self.assertTrue(source["WFWorkflowActionIdentifier"].endswith(".getvalueforkey"))

    def test_probe_has_no_health_or_file_actions(self):
        actions = b.build(probe=True)["WFWorkflowActions"]
        self.assertFalse(any(
            "health." in a["WFWorkflowActionIdentifier"] or "documentpicker" in a["WFWorkflowActionIdentifier"]
            for a in actions
        ))

    def test_calories_potassium_and_alcohol_read_matching_keys_from_nutrition(self):
        actions = plistlib.loads((ROOT / "LogNutrition.unsigned.shortcut").read_bytes())["WFWorkflowActions"]
        params = [action["WFWorkflowActionParameters"] for action in actions]
        by_id = {p["UUID"]: p for p in params if "UUID" in p}
        expected = {"Dietary Calories": ("calories_kcal", "kcal"), "Potassium": ("potassium_mg", "mg"),
                    "Number of Alcoholic Beverages": ("alcohol_standard_drinks", "count")}
        for kind, (key, unit) in expected.items():
            with self.subTest(kind=kind):
                index, sample = next((i, p) for i, p in enumerate(params) if p.get("WFQuantitySampleType") == kind)
                self.assertTrue(actions[index]["WFWorkflowActionIdentifier"].endswith("." + b.HEALTH))
                condition = params[index - 1]
                self.assertEqual(condition["WFConditionalActionString"], key)
                key_ref = condition["WFInput"]["Variable"]["Value"]
                amount = sample["WFQuantitySampleQuantity"]["Value"]
                self.assertEqual(amount["Unit"], unit)
                lookup = by_id[amount["Magnitude"]["OutputUUID"]]
                self.assertEqual(lookup["WFDictionaryKey"], b.rich(key_ref))
                parent_lookup = by_id[lookup["WFInput"]["Value"]["OutputUUID"]]
                self.assertEqual(parent_lookup["WFDictionaryKey"], "nutrition")


if __name__ == "__main__":
    unittest.main()
