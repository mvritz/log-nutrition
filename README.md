# Log Nutrition

**[Download the signed shortcut](https://github.com/mvritz/log-nutrition/releases/latest)**

Log up to 40 nutrition metrics in Apple Health from meal JSON using Shortcuts on your iPhone. Review the meal, its timestamp and four macros, then confirm. The shortcut writes each supplied quantity as a separate native Apple Health sample. It requires Shortcuts, Health, and your personal iCloud Drive for retry records.

## Install and sync

1. Download the signed `.shortcut` asset from the [latest release](https://github.com/mvritz/log-nutrition/releases/latest). On iPhone, save it to Files and tap it, then choose **Add Shortcut**. Check that the shortcut is named **Log Nutrition** so the URLs below work.
2. To import from a Mac, double-click the signed file in Finder and choose **Add Shortcut**. Use the same Apple Account on both devices and turn on **iCloud Sync** for Shortcuts. On iPhone, go to **Settings → Apps → Shortcuts → iCloud Sync**. On Mac, check **Shortcuts → Settings → General → iCloud Sync**. Open Shortcuts on iPhone and check that **Log Nutrition** appears. You only need to import once.
3. Turn on **iCloud Drive** on iPhone. During the first confirmed run, allow Shortcuts to use its iCloud Drive folder and approve the Health write permissions for the nutrients you want to log. To review Health access later, open **Health → profile picture → Apps and Services → Shortcuts**, or use **Health → Data Access & Devices** in Settings if shown by your iOS version.
4. Run the logger on an unlocked iPhone. The Mac is useful for editing, signing and syncing the shortcut.

[Apple’s Mac import instructions](https://support.apple.com/guide/shortcuts-mac/apd02bffbaac/mac) · [iCloud sync on iPhone](https://support.apple.com/guide/shortcuts/apdb3a4240b0/ios) · [iCloud sync on Mac](https://support.apple.com/guide/shortcuts-mac/sync-shortcuts-apdb3a4240b0/mac) · [Health data access](https://support.apple.com/guide/security/sec88be9900f/web)

## Use with ChatGPT

Attach the [nutrition schema](https://github.com/mvritz/log-nutrition/blob/main/schema/nutrition.schema.json) ([raw JSON](https://raw.githubusercontent.com/mvritz/log-nutrition/main/schema/nutrition.schema.json)) in the ChatGPT app. Copy this prompt, then describe your meals, portion sizes, and when you ate.

```text
Estimate my meal nutrition using the attached Log Nutrition schema.
Use one object for one meal or an array for multiple meals. Give each meal a UUID
and reuse it for retries. Use the time I ate with its UTC offset. Set estimated
to true for estimates. Omit unknown values or set them to null. Use numbers
without units. Use zero only for a known zero.

Show the meal JSON in a fenced JSON code block so I can copy it if needed.
On the next line, outside every code block, render this as a clickable Markdown link:

[Log Nutrition](https://www.moriware.com/log-nutrition#data=ENCODED_JSON)

Replace ENCODED_JSON with the exact meal JSON, minified and percent-encoded once
as a single URL component. Use the HTTPS link above.
```

On iPhone, tap **Log Nutrition** below the JSON. Choose **Open** if prompted and review the shortcut preview.

For a manual run, copy just the JSON and run **Log Nutrition**. If there is no shared input, the shortcut tries the clipboard and prompts for text if the clipboard fails validation. The examples are synthetic. Use your own meal details for a real log.

- **Home Screen**. Open the shortcut editor and choose **Add to Home Screen** in the shortcut details or share menu.
- **Share Sheet**. Select the JSON text in an app that offers text sharing, tap **Share**, and choose **Log Nutrition**.
- **Action Button**. Go to **Settings → Action Button**, swipe to **Shortcut**, tap **Choose a Shortcut**, then choose **Log Nutrition**. Press and hold the button to run it. [Apple’s Action Button instructions](https://support.apple.com/guide/shortcuts/run-shortcuts-with-the-action-button-apdfea15680b/ios)
- **Shortcuts URL**. Use one of these forms. For the second, percent encode the complete JSON as the value of the **text** parameter. Use the clipboard form for large or private payloads. [Apple’s Shortcuts URL scheme](https://support.apple.com/guide/shortcuts/run-a-shortcut-from-a-url-apd624386f42/ios)

```text
shortcuts://run-shortcut?name=Log%20Nutrition&input=clipboard
shortcuts://run-shortcut?name=Log%20Nutrition&input=text&text=<percent-encoded-JSON>
```

The shortcut validates the entire payload before it begins logging. The timestamp must include seconds and a real time zone offset or `Z`. Health samples are written to whole-second precision. Meal IDs must be UUIDs and unique within a batch. Unknown keys, duplicate JSON keys, negative quantities and numeric strings are rejected. The native validator expects the version as the JSON integer `1`, literal field names, and amounts whose scientific-notation exponent has at most two digits. Missing and null quantities are counted as skipped. Zero is a supplied amount.

## Supported nutrients

The shortcut contains a native Log Health Sample action for each of the 40 types below. Fields ending in `_mcg` take micrograms in JSON and are divided by 1,000 before the action writes milligrams. For `alcohol_standard_drinks`, supply the number of standard alcoholic drinks, including fractions if known.

| Input unit | JSON keys |
| --- | --- |
| kcal | `calories_kcal` |
| g | `protein_g`, `carbohydrates_g`, `fat_g`, `saturated_fat_g`, `monounsaturated_fat_g`, `polyunsaturated_fat_g`, `fiber_g`, `sugar_g` |
| mg | `sodium_mg`, `potassium_mg`, `calcium_mg`, `iron_mg`, `magnesium_mg`, `zinc_mg`, `phosphorus_mg`, `vitamin_b6_mg`, `vitamin_c_mg`, `vitamin_e_mg`, `cholesterol_mg`, `caffeine_mg`, `chloride_mg`, `copper_mg`, `manganese_mg`, `niacin_mg`, `pantothenic_acid_mg`, `riboflavin_mg`, `thiamin_mg` |
| mcg | `vitamin_a_mcg`, `vitamin_b12_mcg`, `vitamin_d_mcg`, `vitamin_k_mcg`, `biotin_mcg`, `chromium_mcg`, `folate_mcg`, `iodine_mcg`, `molybdenum_mcg`, `selenium_mcg` |
| mL | `water_ml` |
| Standard drinks | `alcohol_standard_drinks` |

The meal name and estimate flag are payload metadata. Native Log Health Sample writes individual quantities with a timestamp. It does not create a named meal in Health or attach the estimate flag to samples. The shortcut makes no web requests. The meal JSON you choose to give ChatGPT is subject to your ChatGPT settings.

The map was checked against [Apple’s public HealthKit types](https://developer.apple.com/documentation/healthkit/nutrition-type-identifiers), the iOS 27 Simulator’s ActionKit unit table and the native actions in three published iPhone exports. Alcohol Consumption uses Apple Health’s standard-drink count. [Nosh To Health export](https://www.icloud.com/shortcuts/232ec511534142669b0d0ff44ccd1e48) · [Nutrients Tracker export](https://www.icloud.com/shortcuts/b617f3d672ca4dacadef8f2b610f4172) · [Log Drink export](https://www.icloud.com/shortcuts/d97d81e29beb4aeb973457db232005ce)

## Retrying a meal

The shortcut uses **Files → iCloud Drive → Shortcuts → Log Nutrition → <meal UUID>**. A meal record stores the original timestamp. Each attempted nutrient has a `.pending.txt` marker. When the native action returns a Health sample, a separate `.done.txt` marker records success. Keep these files to prevent duplicates. Run one instance at a time and let iCloud sync before moving to another iPhone.

If an action returns an error, Shortcuts can stop the run before showing the final summary. Earlier successful writes remain saved. A subsequent run skips completed nutrients and lists unresolved ones under **Needs review**. Cancel at a meal prompt to stop the rest of the batch. Previously confirmed meals stay logged.

1. Keep the original JSON, including the same UUID and timestamp. Open the meal’s folder in Files. Focus on nutrients with a `.pending.txt` file and no `.done.txt`.
2. In Health, open the nutrient and choose **Show All Data**. Compare the timestamp, amount, and source with the pending record. Health may display the amount in a different unit, so check the unit as well.
3. If you can verify that Shortcuts already wrote the sample, rename its marker from `<key>.pending.txt` to `<key>.done.txt`. If you can verify the sample is absent, move only that pending marker to Recently Deleted, correct any Health permissions, and retry. Leave the marker in place if the outcome is uncertain.
4. Rerun the original JSON to finish unused nutrients. To correct an amount that was already written, edit your records in Health. Reusing the UUID intentionally skips a nutrient that has already been logged.

Health and iCloud Drive commit separately. The markers prevent blind retries after a crash, but cannot provide a joint transaction or protect against deleted history and concurrent runs from different devices.

## Rebuild and sign

On a Mac with Python 3.10 or newer, run these commands from the extracted project folder:

```sh
python3 scripts/build_shortcut.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

The builder writes `LogNutrition.unsigned.shortcut`, regenerates the JSON schema and runs Apple’s Shortcuts CLI. To sign the existing unsigned file manually:

```sh
shortcuts sign --mode anyone \
  --input LogNutrition.unsigned.shortcut \
  --output LogNutrition.shortcut
```

The signed file is the installation copy. Use `--unsigned-only` with the builder if you only want to regenerate the editable build artifacts.

## Verification

The signed file was imported into Shortcuts on macOS and appeared in the library as **Log Nutrition**. The local tests passed, including single and batch JSON, invalid types, Gregorian dates and offsets, and references in the generated workflow. Apple Foundation’s ICU engine also accepted the valid examples and rejected malformed ones. The signed and unsigned shortcuts contain no personal payload.

The full logging run has not been verified on physical hardware. That check should cover the exact timestamp in Health, Health permissions, retry marker creation and recovery, iCloud sync, and the launch methods.
