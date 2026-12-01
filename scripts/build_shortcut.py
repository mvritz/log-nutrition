#!/usr/bin/env python3
"""Build Log Nutrition using native Shortcuts actions. Python 3.10+."""
import argparse
import json
import plistlib
import subprocess
from contextlib import contextmanager
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
NAME = "Log Nutrition"
HEALTH = "health.quantity.log"

# Payload key, HealthKit identifier suffix, Shortcuts type, action unit.
# The first four rows are also the confirmation macros.
METRICS = (
    ("calories_kcal", "EnergyConsumed", "Dietary Calories", "kcal"),
    ("protein_g", "Protein", "Protein", "g"),
    ("carbohydrates_g", "Carbohydrates", "Carbohydrates", "g"),
    ("fat_g", "FatTotal", "Total Fat", "g"),
    ("saturated_fat_g", "FatSaturated", "Saturated Fat", "g"),
    ("monounsaturated_fat_g", "FatMonounsaturated", "Monounsaturated Fat", "g"),
    ("polyunsaturated_fat_g", "FatPolyunsaturated", "Polyunsaturated Fat", "g"),
    ("fiber_g", "Fiber", "Fiber", "g"),
    ("sugar_g", "Sugar", "Sugar", "g"),
    ("sodium_mg", "Sodium", "Sodium", "mg"),
    ("potassium_mg", "Potassium", "Potassium", "mg"),
    ("calcium_mg", "Calcium", "Calcium", "mg"),
    ("iron_mg", "Iron", "Iron", "mg"),
    ("magnesium_mg", "Magnesium", "Magnesium", "mg"),
    ("zinc_mg", "Zinc", "Zinc", "mg"),
    ("phosphorus_mg", "Phosphorus", "Phosphorus", "mg"),
    ("vitamin_a_mcg", "VitaminA", "Vitamin A", "mg"),
    ("vitamin_b6_mg", "VitaminB6", "Vitamin B6", "mg"),
    ("vitamin_b12_mcg", "VitaminB12", "Vitamin B12", "mg"),
    ("vitamin_c_mg", "VitaminC", "Vitamin C", "mg"),
    ("vitamin_d_mcg", "VitaminD", "Vitamin D", "mg"),
    ("vitamin_e_mg", "VitaminE", "Vitamin E", "mg"),
    ("vitamin_k_mcg", "VitaminK", "Vitamin K", "mg"),
    ("cholesterol_mg", "Cholesterol", "Dietary Cholesterol", "mg"),
    ("caffeine_mg", "Caffeine", "Caffeine", "mg"),
    ("water_ml", "Water", "Water", "mL"),
    ("biotin_mcg", "Biotin", "Biotin", "mg"),
    ("chloride_mg", "Chloride", "Chloride", "mg"),
    ("chromium_mcg", "Chromium", "Chromium", "mg"),
    ("copper_mg", "Copper", "Copper", "mg"),
    ("folate_mcg", "Folate", "Folate", "mg"),
    ("iodine_mcg", "Iodine", "Iodine", "mg"),
    ("manganese_mg", "Manganese", "Manganese", "mg"),
    ("molybdenum_mcg", "Molybdenum", "Molybdenum", "mg"),
    ("niacin_mg", "Niacin", "Niacin", "mg"),
    ("pantothenic_acid_mg", "PantothenicAcid", "Pantothenic Acid", "mg"),
    ("riboflavin_mg", "Riboflavin", "Riboflavin", "mg"),
    ("selenium_mcg", "Selenium", "Selenium", "mg"),
    ("thiamin_mg", "Thiamin", "Thiamin", "mg"),
    ("alcohol_standard_drinks", "NumberOfAlcoholicBeverages", "Number of Alcoholic Beverages", "count"),
)
KEYS = "(?:" + "|".join(row[0] for row in METRICS) + ")"
# Restrict the native parser to finite, safely representable JSON numbers.
NUMBER = r"(?:0|[1-9][0-9]{0,99})(?:\.[0-9]{1,100})?(?:[eE][+-]?[0-9]{1,2})?"
UUID = r"[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}"
SPACE = r"[ \t\r\n]*"
COLON = SPACE + ":" + SPACE
COMMA = SPACE + "," + SPACE
HEX = r"[0-9a-fA-F]"
ESCAPE = rf'\\(?:["\\/bfnrt]|u(?:[0-9a-cA-Ce-fE-F]{HEX}{{3}}|[dD][0-7]{HEX}{{2}}|[dD][89a-bA-B]{HEX}{{2}}\\u[dD][c-fC-F]{HEX}{{2}}))'
CHAR = rf'(?:[^"\\\x00-\x1f]|{ESCAPE})'
STRING = rf'"(?>{CHAR}*)"'
YEAR = r"(?!0000)[0-9]{4}"
LEAP = r"(?!0000)(?:[0-9]{2}(?:0[48]|[2468][048]|[13579][26])|(?:0[48]|[2468][048]|[13579][26])00)"
DATE = (
    rf"(?:{YEAR}-(?:(?:0[13578]|1[02])-(?:0[1-9]|[12][0-9]|3[01])"
    rf"|(?:0[469]|11)-(?:0[1-9]|[12][0-9]|30)|02-(?:0[1-9]|1[0-9]|2[0-8]))|{LEAP}-02-29)"
)
# Use whole-hour offsets and the fractional offsets used by civil time zones.
UTC_OFFSET = r"(?:[+-](?:0[0-9]|1[0-4]):00|-(?:02|03|09):30|\+(?:03|04|05|06|09|10):30|\+(?:05|08|12|13):45)"
TIMESTAMP = DATE + rf"T(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](?:\.[0-9]{{1,9}})?(?:Z|{UTC_OFFSET})"
SHORTCUT_DATE_PATTERN = rf"\A([0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}})T([0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}})(?:\.[0-9]{{1,9}})?(?:Z|({UTC_OFFSET}))\Z"
SHORTCUT_DATE_REPLACEMENT = "$1 $2 GMT$3"
FIELDS = {
    "version": "1",
    "id": f'"{UUID}"',
    "meal": rf'"(?>{CHAR}+)"',
    "timestamp": f'"{TIMESTAMP}"',
    "estimated": "(?:true|false)",
}
SUPPLIED = rf'(?<="){KEYS}(?="{COLON}{NUMBER}{SPACE}[,}}])'


def object_pattern(member, guards="", empty=False):
    # Keep a single copy of member so duplicate-key backreferences have one group number.
    body = rf'(?:{member}(?:{COMMA}(?=")|(?={SPACE}\}})))' + ("*" if empty else "+")
    return r"\{" + SPACE + guards + body + SPACE + r"\}"


def payload_patterns():
    """Return a whole-input validator and a grammar for extracting each meal."""
    nutrient_value = f"(?:{NUMBER}|null)"
    generic_nutrient = rf'"{KEYS}"{COLON}{nutrient_value}'
    generic_nutrition = object_pattern(generic_nutrient, empty=True)
    generic_member = (
        rf'"[a-z0-9_]+"{COLON}(?:{STRING}|{NUMBER}|true|false|{generic_nutrition})'
    )

    def duplicates(member, value, capture):
        return rf'(?!(?:{member}{COMMA})*"([a-z0-9_]+)"{COLON}{value}{COMMA}(?:{member}{COMMA})*"\{capture}"{COLON})'

    def meal(first_capture):
        nutrition = object_pattern(
            generic_nutrient, duplicates(generic_nutrient, nutrient_value, first_capture + 1), empty=True
        )
        values = FIELDS | {"nutrition": nutrition}
        entries = "(?:" + "|".join(f'"{key}"{COLON}{val}' for key, val in values.items()) + ")"
        required = "".join(
            rf'(?=(?:{generic_member}{COMMA})*"{key}"{COLON})' for key in values
        )
        top_value = f"(?:{STRING}|{NUMBER}|true|false|{generic_nutrition})"
        return object_pattern(entries, required + duplicates(generic_member, top_value, first_capture))

    single = meal(1)
    array = rf"\[{SPACE}(?:{meal(3)}(?:{COMMA}(?=\{{)|(?={SPACE}\])))+{SPACE}\]"
    return r"\A" + SPACE + "(?:" + single + "|" + array + ")" + SPACE + r"\Z(?![\s\S])", single


VALID_PAYLOAD, MEAL = payload_patterns()


def serial(kind, value):
    return {"WFSerializationType": kind, "Value": value}


def token(ref):
    return serial("WFTextTokenAttachment", ref)


def var(name):
    return {"Type": "Variable", "VariableName": name}


def rich(*parts):
    if not any(isinstance(part, dict) for part in parts):
        return "".join(parts)
    text, attachments = "", {}
    for part in parts:
        if isinstance(part, dict):
            attachments[f"{{{len(text.encode('utf-16-le')) // 2}, 1}}"] = part
            text += "￼"
        else:
            text += part
    return serial("WFTextTokenString", {"string": text, "attachmentsByRange": attachments})


class Shortcut:
    def __init__(self):
        self.actions = []
        self.serial = 0

    def uid(self):
        self.serial += 1
        return str(uuid5(NAMESPACE_URL, f"log-nutrition-v1/{self.serial}")).upper()

    def action(self, action, output=None, **parameters):
        result = None
        if output:
            uid = parameters["UUID"] = self.uid()
            result = {"Type": "ActionOutput", "OutputName": output, "OutputUUID": uid}
        self.actions.append({
            "WFWorkflowActionIdentifier": "is.workflow.actions." + action,
            "WFWorkflowActionParameters": parameters,
        })
        return result

    @contextmanager
    def condition(self, source, comparison, value=None):
        action = "conditional"
        group = {"GroupingIdentifier": self.uid()}
        args = dict(WFInput={"Type": "Variable", "Variable": token(source)}, WFCondition=comparison)
        if value is not None:
            args["WFConditionalActionString"] = value
        self.action(action, **group, WFControlFlowMode=0, **args)
        yield lambda: self.action(action, **group, WFControlFlowMode=1)
        self.action(action, **group, WFControlFlowMode=2)

    @contextmanager
    def repeat(self, source):
        group = {"GroupingIdentifier": self.uid()}
        self.action("repeat.each", **group, WFControlFlowMode=0, WFInput=token(source))
        yield
        self.action("repeat.each", **group, WFControlFlowMode=2)

    def text(self, *parts):
        return self.action("gettext", "Text", WFTextActionText=rich(*parts))

    def set(self, name, source):
        self.action("setvariable", WFVariableName=name, WFInput=token(source))
        return var(name)

    def append_line(self, name, *parts):
        self.set(name, self.text(var(name), "\n", *parts))

    def match(self, pattern, source):
        return self.action("text.match", "Matches", text=rich(source), WFMatchTextPattern=pattern,
                           WFMatchTextCaseSensitive=True)

    def dictionary(self, source):
        return self.action("detect.dictionary", "Dictionary", WFInput=token(source))

    def health_date_text(self, timestamp):
        # Apple's date detector can turn an ISO timestamp with a numeric offset into date-only noon.
        return self.action(
            "text.replace", "Updated Text", WFInput=rich(timestamp), WFReplaceTextFind=SHORTCUT_DATE_PATTERN,
            WFReplaceTextReplace=SHORTCUT_DATE_REPLACEMENT, WFReplaceTextRegularExpression=True,
            WFReplaceTextCaseSensitive=True,
        )

    def value(self, source, key):
        if isinstance(key, dict):
            key = rich(key)
        return self.action("getvalueforkey", "Dictionary Value",
                           WFInput=token(source), WFDictionaryKey=key)

    def alert(self, title, message, cancel=False):
        self.action("alert", WFAlertActionTitle=title, WFAlertActionMessage=message,
                    WFAlertActionCancelButtonShown=cancel)

    def read_file(self, *path):
        return self.action("documentpicker.open", "File", WFGetFilePath=rich(*path),
                           WFFileErrorIfNotFound=False, WFShowFilePicker=False)

    def save_file(self, source, *path):
        # Save a new marker without overwriting a previous run's evidence.
        self.action("documentpicker.save", "Saved File", WFInput=token(source),
                    WFFileDestinationPath=rich(*path), WFAskWhereToSave=False,
                    WFSaveFileOverwrite=False)

    def finish(self, title):
        return dict(
            WFWorkflowName=title,
            WFWorkflowClientVersion="4711.4",
            WFWorkflowMinimumClientVersion=900,
            WFWorkflowMinimumClientVersionString="900",
            WFWorkflowIcon=dict(WFWorkflowIconGlyphNumber=59511, WFWorkflowIconStartColor=4282601983),
            WFWorkflowTypes=["ActionExtension"],
            WFWorkflowInputContentItemClasses=["WFStringContentItem"],
            WFWorkflowHasShortcutInputVariables=True,
            WFWorkflowImportQuestions=[],
            WFWorkflowActions=self.actions,
        )


def build(*, probe=False):
    """Probe keeps the validation actions and returns their output on macOS."""
    s = Shortcut()
    input_ref = {"Type": "ExtensionInput"}
    validation = r"\Ax" + VALID_PAYLOAD.removeprefix(r"\A")

    def reject(message):
        if probe:
            s.action("output", WFOutput=rich(s.text(message)))
        else:
            s.alert("Log Nutrition", message)
            s.action("exit")

    with s.condition(input_ref, 100) as otherwise:
        s.set("Input JSON", s.text(input_ref))
        otherwise()
        clipboard = s.action("getclipboard", "Clipboard")
        clipboard_text = s.text(clipboard)
        # A sentinel ensures Match Text has input even when the clipboard is empty.
        clipboard_valid = s.match(validation, s.text("x", clipboard_text))
        with s.condition(clipboard_valid, 100) as ask:
            s.set("Input JSON", clipboard_text)
            ask()
            answer = s.action("ask", "Provided Input", WFInputType="Text", WFAllowsMultilineText=True,
                              WFAskActionPrompt="Paste or enter meal JSON.")
            s.set("Input JSON", s.text(answer))

    raw = var("Input JSON")
    verified = s.match(validation, s.text("x", raw))
    with s.condition(verified, 101):
        reject("Invalid meal JSON. Use the version 1 schema, a UUID, a valid timestamp with a time zone, and numeric or null nutrient values.")
    meals = s.match(MEAL, raw)
    # Validate all date conversions and IDs before any file or Health writes.
    s.set("Seen", s.text("|"))
    if probe:
        s.set("Probe dates", s.text("Valid"))
    with s.repeat(meals):
        meal = s.dictionary(s.text(var("Repeat Item")))
        meal_id = s.value(meal, "id")
        lowered = s.action("text.changecase", "Updated Text", text=rich(meal_id), WFCaseType="lowercase")
        id_tag = s.text("|", lowered, "|")
        with s.condition(var("Seen"), 99, rich(id_tag)):
            reject("The input contains the same meal UUID twice. Give each meal its own UUID.")
        s.set("Seen", s.text(var("Seen"), lowered, "|"))
        timestamp = s.value(meal, "timestamp")
        date_text = s.health_date_text(timestamp)
        date = s.action("date", "Date", WFDateActionMode="Specified Date", WFDateActionDate=rich(date_text))
        with s.condition(date, 101):
            reject("Shortcuts could not convert a meal timestamp to a date.")
        if probe:
            utc = s.action("format.date", "Formatted Date", WFDate=rich(date), WFDateFormatStyle="ISO 8601",
                           WFISO8601IncludeTime=True)
            s.append_line("Probe dates", utc)
    if probe:
        s.text(var("Probe dates"))
        return s.finish("Nutrition Validation QA 2") | {
            "WFWorkflowOutputContentItemClasses": ["WFStringContentItem"],
        }

    device = s.action("getdevicedetails", "Device Model", WFDeviceDetail="Device Model")
    iphone = s.match(r"\AiPhone", device)
    with s.condition(iphone, 101):
        reject("The JSON is valid. Run Log Nutrition on your iPhone to write to Apple Health.")

    s.set("Summary", s.text("Log Nutrition"))
    with s.repeat(meals):
        meal_text = s.text(var("Repeat Item"))
        meal = s.dictionary(meal_text)
        title = s.value(meal, "meal")
        timestamp = s.value(meal, "timestamp")
        date_text = s.health_date_text(timestamp)
        meal_id = s.value(meal, "id")
        lowered = s.action("text.changecase", "Updated Text", text=rich(meal_id), WFCaseType="lowercase")
        folder = ("Log Nutrition/", lowered, "/")
        nutrition = s.value(meal, "nutrition")
        given = s.match(SUPPLIED, meal_text)
        provided_count = s.action("count", "Count", WFCountType="Items", Input=token(given))
        missing = s.action("math", "Calculation Result", WFInput=token(provided_count),
                           WFMathOperation="×", WFMathOperand=-1)
        missing = s.action("math", "Calculation Result", WFInput=token(missing),
                           WFMathOperation="+", WFMathOperand=len(METRICS))

        history = s.read_file(*folder, "meal.txt")
        with s.condition(history, 100):
            saved_date = s.action("detect.text", "Text", WFInput=token(history))
            with s.condition(saved_date, 5, rich(timestamp)):
                reject(rich("This UUID already has a different timestamp. Use the original timestamp when retrying. Meal: ", title))
        s.set("Plan", s.text("To write"))
        s.set("Previously logged", s.text("Already logged"))
        s.set("Needs review", s.text("Needs review"))
        with s.repeat(given):
            key = s.text(var("Repeat Item 2"))
            done = s.read_file(*folder, key, ".done.txt")
            with s.condition(done, 100) as otherwise:
                s.append_line("Previously logged", "• ", key)
                otherwise()
                pending = s.read_file(*folder, key, ".pending.txt")
                with s.condition(pending, 100) as available:
                    s.append_line("Needs review", "• ", key)
                    available()
                    s.append_line("Plan", key)

        todo = s.match(r"(?m)^" + KEYS + "$", var("Plan"))
        s.set("Logged", s.text("Logged this run"))
        with s.condition(todo, 100):
            s.set("Preview", s.text(title, "\n", timestamp))
            for key, _, label, _ in METRICS[:4]:
                given_value = s.match(rf'"{key}"{COLON}{NUMBER}(?={SPACE}[,}}])', meal_text)
                with s.condition(given_value, 100) as absent:
                    value = s.value(nutrition, key)
                    s.append_line("Preview", label, ": ", value, " ", key.rsplit("_", 1)[1])
                    absent()
                    s.append_line("Preview", label, ": —")
            count = s.action("count", "Count", WFCountType="Items", Input=token(todo))
            s.alert("Log this meal?", rich(var("Preview"), "\n\nNew samples: ", count,
                    "\n\n", var("Previously logged"), "\n\n", var("Needs review")), cancel=True)
            with s.condition(history, 101):
                s.save_file(s.text(timestamp), *folder, "meal.txt")
            with s.repeat(todo):
                key = s.text(var("Repeat Item 2"))
                quantity = s.value(nutrition, key)
                record = s.text("Type: ", key, "\nTimestamp: ", timestamp, "\nAmount in JSON units: ", quantity)
                # shortcut: Health and Files are separate writes, so pending markers need manual reconciliation after an interruption.
                s.save_file(record, *folder, key, ".pending.txt")
                for metric, _, label, unit in METRICS:
                    with s.condition(key, 4, metric):
                        value = quantity
                        if metric.endswith("_mcg"):
                            value = s.action("math", "Calculation Result", WFInput=token(quantity),
                                             WFMathOperation="÷", WFMathOperand=1000)
                        sample = s.action(
                            HEALTH, "Health Sample", WFQuantitySampleType=label,
                            WFQuantitySampleQuantity=serial("WFQuantityFieldValue", {"Magnitude": value, "Unit": unit}),
                            WFQuantitySampleDate=rich(date_text),
                        )
                        with s.condition(sample, 100) as unconfirmed:
                            s.save_file(record, *folder, key, ".done.txt")
                            s.append_line("Logged", "• ", key)
                            unconfirmed()
                            s.append_line("Needs review", "• ", key, " (Health returned no sample)")
        s.append_line("Summary", "\n", title, "\n", timestamp, "\n", var("Logged"),
                      "\n\n", var("Previously logged"), "\n\n", var("Needs review"),
                      "\n\nMissing or null: ", missing)
    s.alert("Nutrition log", rich(var("Summary"),
            "\n\nIf a sample needs review, see the recovery steps in the README."))

    return s.finish(NAME)


def schema():
    nutrients = {field: {"type": ["number", "null"], "minimum": 0} for field, *_ in METRICS}
    nutrients["alcohol_standard_drinks"]["description"] = "Count of standard alcoholic drinks. Fractions are allowed."
    meal = {
        "type": "object",
        "additionalProperties": False,
        "required": list(FIELDS) + ["nutrition"],
        "properties": {
            "version": {"const": 1},
            "id": {"type": "string", "pattern": f"^{UUID}$"},
            "meal": {"type": "string", "minLength": 1},
            "timestamp": {"type": "string", "format": "date-time", "pattern": f"^{TIMESTAMP}$"},
            "estimated": {"type": "boolean"},
            "nutrition": {
                "type": "object",
                "additionalProperties": False,
                "properties": nutrients,
            },
        },
    }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "Log Nutrition payload, version 1",
        "$defs": {"meal": meal},
        "oneOf": [{"$ref": "#/$defs/meal"},
                  {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/meal"}}],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unsigned-only", action="store_true", help="Skip the macOS signing step.")
    args = parser.parse_args()
    unsigned = ROOT / "LogNutrition.unsigned.shortcut"
    signed = ROOT / "LogNutrition.shortcut"
    unsigned.write_bytes(plistlib.dumps(build(), fmt=plistlib.FMT_BINARY))
    (ROOT / "schema" / "nutrition.schema.json").write_text(json.dumps(schema(), indent=2) + "\n")
    if not args.unsigned_only:
        subprocess.run(["shortcuts", "sign", "--mode", "anyone",
                        "--input", str(unsigned), "--output", str(signed)], check=True)


if __name__ == "__main__":
    main()
