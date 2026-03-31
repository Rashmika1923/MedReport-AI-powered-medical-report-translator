import json
import os
import re
import math

# ---------------------------------------------------------------------------
# Try to import Gemini SDK (optional — app works without it via local analyzer)
# ---------------------------------------------------------------------------
try:
    import google.generativeai as genai

    GEMINI_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    if GEMINI_KEY:
        genai.configure(api_key=GEMINI_KEY)
        GEMINI_AVAILABLE = True
    else:
        GEMINI_AVAILABLE = False
except ImportError:
    GEMINI_AVAILABLE = False

# ---------------------------------------------------------------------------
# Load lab reference data
# ---------------------------------------------------------------------------
_REF_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "lab_reference.json")
try:
    with open(_REF_PATH, "r") as f:
        LAB_REF = json.load(f)
except Exception:
    LAB_REF = {}

# Flatten reference for quick lookup — key is lowercase test name
FLAT_REF = {}
for category, tests in LAB_REF.items():
    for test_name, info in tests.items():
        FLAT_REF[test_name.lower()] = info
        # Also add the plain_name as an alias
        if "plain_name" in info:
            plain = info["plain_name"].split("(")[0].strip().lower()
            FLAT_REF[plain] = info


# ===================================================================
#  GEMINI-POWERED ANALYZER  (primary path — free tier)
# ===================================================================

SYSTEM_PROMPT = """You are MediClear — a compassionate AI medical report translator.
Your job is to take raw lab report text and translate it into simple, warm, plain English
that a patient with no medical background can fully understand.

CRITICAL ACCURACY RULES:
- Extract the EXACT numerical values from the report — do NOT invent or guess values
- Use standard, medically accepted reference ranges for each test
- Classify each result ACCURATELY: normal, slightly_low, slightly_high, low, or high
- Never use medical jargon without immediately explaining it in simple words
- Be reassuring but honest — don't hide concerning results, but don't cause panic
- Always remind users this is NOT medical advice and they should consult their doctor
- Be specific — say exactly what each number means for this person
- Keep explanations under 2 sentences each
- For Indian patients, mention context like Vitamin D/B12 deficiency being very common in India where relevant
- If gender/age is provided, use age and gender-specific reference ranges
"""


def analyze_report(report_text, patient_name="", patient_age="", patient_gender=""):
    """Analyze a lab report — tries Gemini first, falls back to local analyzer."""

    # --- Try Gemini API first ---
    if GEMINI_AVAILABLE:
        result, err = _analyze_with_gemini(report_text, patient_name, patient_age, patient_gender)
        if result and not err:
            return result, None
        # If Gemini fails, fall through to local

    # --- Fallback: Local rule-based analyzer ---
    return _analyze_locally(report_text, patient_name, patient_age, patient_gender)


def _analyze_with_gemini(report_text, patient_name, patient_age, patient_gender):
    """Use Google Gemini (free tier) to analyze the report."""
    patient_context = ""
    if patient_name or patient_age or patient_gender:
        patient_context = f"\nPatient context: Name={patient_name}, Age={patient_age}, Gender={patient_gender}"

    prompt = f"""Here is a lab report to translate into plain English for a patient:{patient_context}

LAB REPORT TEXT:
{report_text}

Respond ONLY with a valid JSON object. No text before or after the JSON. No markdown code blocks.
Use exactly this structure:

{{
  "patient_summary": "2-3 warm, reassuring sentences summarizing the overall health picture in plain English",
  "overall_status": "Healthy | Mostly Good | Some Areas Need Attention | Please See Your Doctor",
  "overall_color": "green | yellow | orange | red",
  "report_type": "CBC | Metabolic | Lipid Panel | Thyroid | Comprehensive | Other",
  "parameters": [
    {{
      "name": "Test name as written in report",
      "plain_name": "Simple human-friendly name (e.g. Blood Sugar)",
      "value": "The actual value with unit",
      "normal_range": "The normal range for this test",
      "status": "normal | slightly_low | slightly_high | low | high",
      "status_label": "Normal | Slightly Low | Slightly High | Low | High",
      "plain_explanation": "Exactly what this result means for this patient in 1-2 plain sentences. Be specific and practical.",
      "what_it_measures": "What this test actually measures, in simple terms. 1 sentence."
    }}
  ],
  "key_concerns": ["List only the genuinely concerning findings as short plain English points. Empty array if all normal."],
  "good_news": ["List the results that are healthy/normal as short positive points. At least 1 if anything is normal."],
  "doctor_questions": [
    "Specific, relevant question 1 this patient should ask their doctor based on their actual results",
    "Specific, relevant question 2",
    "Specific, relevant question 3"
  ],
  "lifestyle_tips": [
    "Practical, actionable tip 1 based on actual results",
    "Practical tip 2",
    "Practical tip 3"
  ],
  "disclaimer": "This translation is for educational purposes only and is not medical advice. Please consult your doctor or healthcare provider for proper diagnosis and treatment."
}}"""

    try:
        model = genai.GenerativeModel(
            model_name="gemini-2.0-flash",
            system_instruction=SYSTEM_PROMPT,
        )
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(
                temperature=0.3,
                max_output_tokens=3000,
            ),
        )
        raw = response.text.strip()

        # Strip markdown code blocks if present
        raw = re.sub(r'^```json\s*', '', raw)
        raw = re.sub(r'^```\s*', '', raw)
        raw = re.sub(r'\s*```$', '', raw)
        raw = raw.strip()

        return json.loads(raw), None

    except json.JSONDecodeError as e:
        return None, f"AI response parsing error: {str(e)}"
    except Exception as e:
        return None, f"AI service error: {str(e)}"


# ===================================================================
#  LOCAL RULE-BASED ANALYZER  (fallback — works without any API key)
# ===================================================================

# Regex patterns to extract lab values from report text
_VALUE_PATTERNS = [
    # "Hemoglobin: 13.5 g/dL" — colon/equals separated
    r'(?P<name>[A-Za-z][A-Za-z0-9 /\.\-\(\)]+?)\s*[:=]\s*(?P<value>[\d]+\.?\d*)\s*(?P<unit>[A-Za-z/%µμ³²⁶⁰·×x]+(?:/[A-Za-z/%µμ³²⁶⁰·×x²³]+)?)?',
    # "Hemoglobin          13.5       g/dL"  (table-like with spaces)
    r'(?P<name>[A-Za-z][A-Za-z0-9 /\.\-\(\)]{2,30}?)\s{2,}(?P<value>[\d]+\.?\d*)\s+(?P<unit>[A-Za-z/%µμ³²⁶⁰·×x]+(?:/[A-Za-z/%µμ³²⁶⁰·×x²³]+)?)',
]

# Common aliases → standard names in our reference
_ALIASES = {
    "hb": "hemoglobin", "hgb": "hemoglobin", "haemoglobin": "hemoglobin",
    "wbc count": "wbc", "white blood cell": "wbc", "white blood cells": "wbc",
    "total wbc": "wbc", "rbc count": "rbc", "red blood cell": "rbc",
    "red blood cells": "rbc", "total rbc": "rbc",
    "platelet count": "platelets", "plt": "platelets",
    "hct": "hematocrit", "pcv": "hematocrit", "packed cell volume": "hematocrit",
    "fasting glucose": "glucose", "blood sugar": "glucose", "fbs": "glucose",
    "fasting blood sugar": "glucose", "random glucose": "glucose",
    "blood glucose": "glucose", "sugar": "glucose",
    "glycated hemoglobin": "hba1c", "glycosylated hemoglobin": "hba1c",
    "hba1c %": "hba1c", "a1c": "hba1c",
    "serum creatinine": "creatinine", "s. creatinine": "creatinine",
    "blood urea nitrogen": "bun", "urea": "bun",
    "sgpt": "alt", "sgot": "ast", "alanine transaminase": "alt",
    "aspartate transaminase": "ast", "alanine aminotransferase": "alt",
    "total cholesterol": "total cholesterol", "cholesterol": "total cholesterol",
    "t. cholesterol": "total cholesterol",
    "ldl cholesterol": "ldl", "ldl-c": "ldl",
    "hdl cholesterol": "hdl", "hdl-c": "hdl",
    "tg": "triglycerides", "triglyceride": "triglycerides",
    "thyroid stimulating hormone": "tsh", "t.s.h": "tsh",
    "vit d": "vitamin d", "25 hydroxy vitamin d": "vitamin d",
    "25-oh vitamin d": "vitamin d", "vitamin d3": "vitamin d",
    "vit b12": "vitamin b12", "b12": "vitamin b12", "cyanocobalamin": "vitamin b12",
    "serum iron": "iron", "s. iron": "iron",
    "s. uric acid": "uric acid", "serum uric acid": "uric acid",
    "gfr": "egfr", "glomerular filtration rate": "egfr",
    "estimated gfr": "egfr",
    "na": "sodium", "na+": "sodium",
    "k": "potassium", "k+": "potassium",
    "neut": "neutrophils", "neutrophil": "neutrophils",
    "lymph": "lymphocytes", "lymphocyte": "lymphocytes",
    "mcv": "mcv",
    "urine protein": "protein", "urine ph": "ph",
}


def _normalize_name(raw_name):
    """Normalize a test name to match our reference database."""
    cleaned = raw_name.strip().lower()
    cleaned = re.sub(r'\s+', ' ', cleaned)
    # Remove trailing punctuation
    cleaned = cleaned.rstrip(':= ')
    # Check aliases
    if cleaned in _ALIASES:
        return _ALIASES[cleaned]
    # Try partial match on aliases
    for alias, standard in _ALIASES.items():
        if alias in cleaned or cleaned in alias:
            return standard
    return cleaned


def _extract_parameters(report_text):
    """Parse lab values from report text."""
    found = {}

    # Valid unit tokens (common medical units)
    _VALID_UNITS = {
        "g/dl", "mg/dl", "ng/ml", "pg/ml", "miu/l", "u/l", "meq/l",
        "mmol/l", "µg/dl", "fl", "x", "%", "iu/l", "ml/min",
        "ml/min/1.73m²", "cells/µl", "x10³/µl", "x10⁶/µl",
        "g/l", "µmol/l", "nmol/l", "ug/dl", "iu/ml",
    }

    for pattern in _VALUE_PATTERNS:
        for match in re.finditer(pattern, report_text, re.IGNORECASE):
            raw_name = match.group("name").strip()
            value_str = match.group("value").strip()
            raw_unit = match.group("unit").strip() if match.group("unit") else ""

            # Skip junk matches
            if len(raw_name) < 2 or len(raw_name) > 40:
                continue
            # Skip if value is unreasonable
            try:
                value = float(value_str)
            except ValueError:
                continue
            if value <= 0 or value > 100000:
                continue

            # Clean unit — only keep if it looks like a valid unit
            # Strip any trailing text that might be the next test name
            clean_unit = raw_unit.split()[0] if raw_unit else ""
            # If the "unit" is actually a test name (long alpha string), discard it
            if clean_unit and len(clean_unit) > 1 and clean_unit.isalpha() and clean_unit.lower() not in {
                "g", "mg", "ng", "pg", "ml", "dl", "fl", "l", "u", "x", "meq", "iu",
                "mmol", "µg", "ug", "nmol", "µmol", "cells",
            }:
                # Check if it's a compound unit like g/dL, mg/dL
                if "/" not in clean_unit and "%" not in clean_unit:
                    clean_unit = ""

            norm_name = _normalize_name(raw_name)
            # Avoid duplicates — keep first match
            if norm_name not in found:
                found[norm_name] = {
                    "original_name": raw_name,
                    "value": value,
                    "unit": clean_unit,
                }

    return found


def _classify_value(value, ref_range):
    """Classify a value against a reference range."""
    min_val = ref_range.get("min", 0)
    max_val = ref_range.get("max", 999999)

    if min_val <= value <= max_val:
        return "normal", "Normal"

    if value < min_val:
        pct_below = ((min_val - value) / min_val) * 100 if min_val > 0 else 100
        if pct_below <= 15:
            return "slightly_low", "Slightly Low"
        else:
            return "low", "Low"

    if value > max_val:
        pct_above = ((value - max_val) / max_val) * 100 if max_val > 0 else 100
        if pct_above <= 15:
            return "slightly_high", "Slightly High"
        else:
            return "high", "High"

    return "normal", "Normal"


def _get_ref_range(ref_info, gender):
    """Get the appropriate reference range based on gender."""
    if "both" in ref_info:
        return ref_info["both"]
    g = gender.lower() if gender else ""
    if g in ("male", "m") and "male" in ref_info:
        return ref_info["male"]
    elif g in ("female", "f") and "female" in ref_info:
        return ref_info["female"]
    # Default: try male, then female, then both
    return ref_info.get("male", ref_info.get("female", ref_info.get("both", {})))


def _generate_explanation(ref_info, status, value, unit, patient_name):
    """Generate a personalized plain-English explanation based on actual value & status."""
    name_prefix = patient_name if patient_name and patient_name != "Patient" else "Your"
    if name_prefix != "Your":
        name_prefix = f"{name_prefix}'s"

    if status == "normal":
        return f"{name_prefix} {ref_info.get('plain_name', 'result')} is at {value} {unit}, which is within the healthy range. {ref_info.get('what_it_does', '')}"
    elif status in ("slightly_low", "low"):
        return f"{name_prefix} level at {value} {unit} is below the normal range. {ref_info.get('low_means', 'This may need attention.')}"
    elif status in ("slightly_high", "high"):
        return f"{name_prefix} level at {value} {unit} is above the normal range. {ref_info.get('high_means', 'This may need monitoring.')}"
    return f"The value is {value} {unit}."


def _generate_doctor_questions(abnormal_params):
    """Generate specific doctor questions based on actual abnormal findings."""
    questions = []

    concern_areas = {}
    for p in abnormal_params:
        ref = p.get("_ref", {})
        category = ref.get("category", "General")
        if category not in concern_areas:
            concern_areas[category] = []
        concern_areas[category].append(p)

    # Generate questions based on actual findings
    for category, params in concern_areas.items():
        names = [p.get("plain_name", p["name"]) for p in params]
        names_str = ", ".join(names[:2])

        if any(s in ["low", "high"] for p in params for s in [p["status"]]):
            questions.append(f"My {names_str} results are outside the normal range — should I be concerned, and what follow-up tests do you recommend?")
        else:
            questions.append(f"My {names_str} results are slightly off — should I make any dietary or lifestyle changes?")

    if not questions:
        questions.append("My lab results look normal overall — are there any trends I should be aware of?")

    # Add general follow-up questions
    questions.append("Based on these results, when should I get my next blood test done?")
    if len(questions) < 3:
        questions.append("Are there any preventive measures I should take based on my current health profile?")

    return questions[:3]


def _generate_lifestyle_tips(params_data):
    """Generate lifestyle tips based on actual findings."""
    tips = []

    for p in params_data:
        ref = p.get("_ref", {})
        name_lower = p.get("_norm_name", "").lower()
        status = p["status"]

        if name_lower in ("vitamin d",) and status in ("low", "slightly_low"):
            tips.append("Try to get 15-20 minutes of sunlight daily (before 10 AM or after 4 PM). Vitamin D deficiency is extremely common — a supplement of 1000-2000 IU daily can help, but check with your doctor for the right dose.")
        elif name_lower in ("vitamin b12",) and status in ("low", "slightly_low"):
            tips.append("Include more dairy, eggs, and fortified cereals in your diet. If you're vegetarian, B12 supplements are especially important as plant foods don't contain enough B12.")
        elif name_lower in ("hemoglobin", "iron") and status in ("low", "slightly_low"):
            tips.append("Include iron-rich foods like spinach, lentils (dal), dates, and jaggery in your daily diet. Pair them with Vitamin C (lemon, amla) to boost iron absorption.")
        elif name_lower in ("glucose", "hba1c") and status in ("high", "slightly_high"):
            tips.append("Reduce refined carbs and sugary foods. Choose whole grains over white rice/bread, walk for 30 minutes after meals, and consider reducing portion sizes to help control blood sugar.")
        elif name_lower in ("total cholesterol", "ldl", "triglycerides") and status in ("high", "slightly_high"):
            tips.append("Cut back on fried foods and saturated fats. Include more nuts, olive oil, and fatty fish. Regular exercise — even a brisk 30-minute walk daily — can significantly improve cholesterol levels.")
        elif name_lower == "hdl" and status in ("low", "slightly_low"):
            tips.append("To raise your good cholesterol (HDL): exercise regularly, eat healthy fats (nuts, avocados, olive oil), and avoid trans fats found in processed/fried foods.")
        elif name_lower == "tsh" and status in ("high", "slightly_high"):
            tips.append("An elevated TSH may indicate an underactive thyroid. Ensure adequate iodine intake (iodized salt), manage stress, and get regular sleep. Your doctor may recommend thyroid medication.")
        elif name_lower == "tsh" and status in ("low", "slightly_low"):
            tips.append("A low TSH may suggest an overactive thyroid. Limit caffeine, manage stress with yoga or meditation, and discuss with your doctor whether medication adjustments are needed.")
        elif name_lower in ("creatinine", "bun", "egfr") and status in ("high", "slightly_high", "low"):
            tips.append("Stay well-hydrated by drinking 2-3 liters of water daily. Limit salt intake and reduce processed foods to support kidney health. Regular monitoring is important.")
        elif name_lower in ("alt", "ast") and status in ("high", "slightly_high"):
            tips.append("Elevated liver enzymes can be caused by fatty foods, alcohol, or certain medications. Reduce fried food and alcohol intake, and include liver-friendly foods like green vegetables and turmeric.")
        elif name_lower == "uric acid" and status in ("high", "slightly_high"):
            tips.append("Reduce intake of red meat, organ meats, and shellfish. Stay well-hydrated and limit alcohol and sugary drinks to help lower uric acid levels and prevent gout.")

    # Remove duplicates while preserving order
    seen = set()
    unique_tips = []
    for tip in tips:
        if tip not in seen:
            seen.add(tip)
            unique_tips.append(tip)

    # If not enough specific tips, add general ones
    if len(unique_tips) < 2:
        unique_tips.append("Stay hydrated with 2-3 liters of water daily, get 7-8 hours of sleep, and aim for at least 30 minutes of physical activity most days of the week.")
    if len(unique_tips) < 3:
        unique_tips.append("Eat a balanced diet rich in fruits, vegetables, whole grains, and lean protein. Manage stress through regular breaks, meditation, or activities you enjoy.")

    return unique_tips[:3]


def _analyze_locally(report_text, patient_name="", patient_age="", patient_gender=""):
    """
    Comprehensive local rule-based analyzer.
    Dynamically parses the report, matches values against reference ranges,
    and generates personalized explanations. Never returns static data.
    """
    try:
        extracted = _extract_parameters(report_text)
        if not extracted:
            return None, "Could not extract any lab values from the report text. Please ensure the report contains test names and numerical values (e.g., 'Hemoglobin: 13.5 g/dL')."

        parameters = []
        abnormal_params = []
        normal_count = 0
        concern_count = 0
        serious_count = 0
        categories_found = set()

        for norm_name, data in extracted.items():
            ref_info = FLAT_REF.get(norm_name)
            if not ref_info:
                # Unknown parameter — still include it with generic info
                param = {
                    "name": data["original_name"],
                    "plain_name": data["original_name"].title(),
                    "value": f"{data['value']} {data['unit']}".strip(),
                    "normal_range": "Refer to your lab's reference range",
                    "status": "normal",
                    "status_label": "Review with Doctor",
                    "plain_explanation": f"Your {data['original_name']} result is {data['value']} {data['unit']}. We don't have this test in our reference database — please discuss this value with your doctor.",
                    "what_it_measures": f"This test measures {data['original_name'].lower()} levels in your body.",
                    "_ref": {},
                    "_norm_name": norm_name,
                }
                parameters.append(param)
                continue

            # Get gender-appropriate range
            ref_range = _get_ref_range(ref_info, patient_gender)
            if not ref_range:
                continue

            status, status_label = _classify_value(data["value"], ref_range)
            unit = data["unit"] or ref_range.get("unit", "")
            range_str = f"{ref_range.get('min', '?')} – {ref_range.get('max', '?')} {unit}"

            explanation = _generate_explanation(ref_info, status, data["value"], unit, patient_name)
            categories_found.add(ref_info.get("category", "General"))

            param = {
                "name": data["original_name"],
                "plain_name": ref_info.get("plain_name", data["original_name"].title()),
                "value": f"{data['value']} {unit}".strip(),
                "normal_range": range_str,
                "status": status,
                "status_label": status_label,
                "plain_explanation": explanation,
                "what_it_measures": ref_info.get("what_it_does", f"This test measures {data['original_name'].lower()} levels."),
                "_ref": ref_info,
                "_norm_name": norm_name,
            }
            parameters.append(param)

            if status == "normal":
                normal_count += 1
            elif status in ("slightly_low", "slightly_high"):
                concern_count += 1
                abnormal_params.append(param)
            else:
                serious_count += 1
                abnormal_params.append(param)

        # Determine overall status
        total = len(parameters)
        if serious_count >= 3 or (serious_count > 0 and concern_count >= 2):
            overall_status = "Please See Your Doctor"
            overall_color = "red"
        elif serious_count > 0:
            overall_status = "Some Areas Need Attention"
            overall_color = "orange"
        elif concern_count > 0:
            overall_status = "Mostly Good"
            overall_color = "yellow"
        else:
            overall_status = "Healthy"
            overall_color = "green"

        # Generate patient summary
        name_to_use = patient_name if patient_name else "Your"
        if name_to_use != "Your":
            possessive = f"{name_to_use}'s"
        else:
            possessive = "Your"

        if overall_color == "green":
            patient_summary = f"Great news! {possessive} lab results look healthy across the board. All {total} parameters tested are within normal ranges. Keep up the good work with your current diet and lifestyle!"
        elif overall_color == "yellow":
            patient_summary = f"{possessive} results are mostly in good shape. Out of {total} parameters, {normal_count} are normal and {concern_count} are slightly outside the ideal range — nothing alarming, but worth keeping an eye on. A few small lifestyle tweaks could help."
        elif overall_color == "orange":
            patient_summary = f"{possessive} results show some areas that need attention. While {normal_count} out of {total} parameters are normal, there are {serious_count + concern_count} results that could benefit from a discussion with your doctor. Don't worry — many of these can be improved with the right guidance."
        else:
            patient_summary = f"{possessive} results show several values outside the normal range. It's important to discuss these with your doctor soon — they can help create a plan to address these findings. Remember, lab results are just one piece of the health puzzle."

        # Key concerns and good news
        key_concerns = []
        good_news = []

        for p in parameters:
            if p["status"] in ("low", "high"):
                key_concerns.append(f"{p['plain_name'].split('(')[0].strip()} is {p['status_label'].lower()} at {p['value']}")
            elif p["status"] in ("slightly_low", "slightly_high"):
                key_concerns.append(f"{p['plain_name'].split('(')[0].strip()} is {p['status_label'].lower()} at {p['value']}")
            elif p["status"] == "normal":
                good_news.append(f"{p['plain_name'].split('(')[0].strip()} is in the healthy range")

        if not key_concerns:
            key_concerns = []
        if not good_news:
            good_news = ["No critical issues detected in the tested parameters"]

        # Determine report type
        if len(categories_found) > 2:
            report_type = "Comprehensive"
        elif "CBC" in categories_found and len(categories_found) == 1:
            report_type = "CBC"
        elif "Urine" in categories_found:
            report_type = "Comprehensive"
        else:
            report_type = list(categories_found)[0] if categories_found else "Other"

        # Doctor questions
        doctor_questions = _generate_doctor_questions(abnormal_params)

        # Lifestyle tips
        lifestyle_tips = _generate_lifestyle_tips(parameters)

        # Clean up internal keys from output
        clean_params = []
        for p in parameters:
            clean_p = {k: v for k, v in p.items() if not k.startswith("_")}
            clean_params.append(clean_p)

        result = {
            "patient_summary": patient_summary,
            "overall_status": overall_status,
            "overall_color": overall_color,
            "report_type": report_type,
            "parameters": clean_params,
            "key_concerns": key_concerns,
            "good_news": good_news,
            "doctor_questions": doctor_questions,
            "lifestyle_tips": lifestyle_tips,
            "disclaimer": "This translation is for educational purposes only and is not medical advice. Please consult your doctor or healthcare provider for proper diagnosis and treatment.",
        }
        return result, None

    except Exception as e:
        return None, f"Analysis error: {str(e)}"


# ===================================================================
#  COMPARE TWO REPORTS
# ===================================================================

def compare_two_reports(report1, report2):
    """Compare two analyzed reports and return a trend analysis."""

    # --- Try Gemini first ---
    if GEMINI_AVAILABLE:
        result, err = _compare_with_gemini(report1, report2)
        if result and not err:
            return result, None

    # --- Fallback: Local comparison ---
    return _compare_locally(report1, report2)


def _compare_with_gemini(report1, report2):
    """Use Gemini to compare two reports."""
    prompt = f"""Compare these two lab reports from the same patient taken at different times.

OLDER REPORT: {json.dumps(report1, indent=2)}
NEWER REPORT: {json.dumps(report2, indent=2)}

Respond ONLY with valid JSON. No text outside the JSON:
{{
  "trend_summary": "2-3 sentences explaining the overall trend in plain English — is the patient getting better, worse, or stable?",
  "trend_direction": "improving | stable | worsening | mixed",
  "changes": [
    {{
      "parameter": "test name",
      "old_value": "previous value",
      "new_value": "new value",
      "direction": "improved | worsened | stable",
      "significance": "high | medium | low",
      "plain_note": "What this change means in plain English — 1 sentence"
    }}
  ],
  "action_needed": "No action needed | Monitor closely | Book a doctor appointment soon | Seek medical attention",
  "encouragement": "A warm, specific encouraging message based on the actual trends — 1-2 sentences"
}}"""

    try:
        model = genai.GenerativeModel(
            model_name="gemini-2.0-flash",
            system_instruction="You are a compassionate medical report comparison tool. Be accurate, specific, and encouraging.",
        )
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(temperature=0.3, max_output_tokens=1500),
        )
        raw = response.text.strip()
        raw = re.sub(r'^```json\s*', '', raw)
        raw = re.sub(r'^```\s*', '', raw)
        raw = re.sub(r'\s*```$', '', raw)
        return json.loads(raw.strip()), None

    except Exception as e:
        return None, str(e)


def _compare_locally(report1, report2):
    """Local comparison of two analyzed reports."""
    try:
        params1 = {p["name"].lower(): p for p in report1.get("parameters", [])}
        params2 = {p["name"].lower(): p for p in report2.get("parameters", [])}

        changes = []
        improved = 0
        worsened = 0
        stable_count = 0

        for name, p2 in params2.items():
            p1 = params1.get(name)
            if not p1:
                continue

            # Extract numeric values
            try:
                v1 = float(re.search(r'[\d.]+', p1["value"]).group())
                v2 = float(re.search(r'[\d.]+', p2["value"]).group())
            except (AttributeError, ValueError):
                continue

            s1 = p1.get("status", "normal")
            s2 = p2.get("status", "normal")

            status_order = {"normal": 0, "slightly_low": 1, "slightly_high": 1, "low": 2, "high": 2}
            severity1 = status_order.get(s1, 0)
            severity2 = status_order.get(s2, 0)

            if severity2 < severity1:
                direction = "improved"
                improved += 1
            elif severity2 > severity1:
                direction = "worsened"
                worsened += 1
            else:
                direction = "stable"
                stable_count += 1

            significance = "low"
            if abs(severity2 - severity1) >= 2:
                significance = "high"
            elif abs(severity2 - severity1) == 1:
                significance = "medium"

            if direction != "stable" or significance != "low":
                changes.append({
                    "parameter": p2.get("plain_name", p2["name"]),
                    "old_value": p1["value"],
                    "new_value": p2["value"],
                    "direction": direction,
                    "significance": significance,
                    "plain_note": f"Your {p2.get('plain_name', p2['name']).split('(')[0].strip()} has {'improved' if direction == 'improved' else 'changed'} from {p1['value']} to {p2['value']}."
                })

        if improved > worsened:
            trend_direction = "improving"
            trend_summary = f"Overall positive trend! {improved} parameters have improved since your last test, while {worsened} need attention. Your health appears to be moving in the right direction."
        elif worsened > improved:
            trend_direction = "worsening"
            trend_summary = f"{worsened} parameters have moved outside the healthy range compared to your previous test. It would be a good idea to discuss these changes with your doctor."
        elif improved == worsened and improved > 0:
            trend_direction = "mixed"
            trend_summary = f"Mixed results — {improved} parameters improved while {worsened} moved in a less favorable direction. Overall, your health profile shows some fluctuation."
        else:
            trend_direction = "stable"
            trend_summary = f"Your results are largely stable compared to your previous test. {stable_count} parameters remained consistent, which is generally a positive sign."

        if worsened >= 3:
            action_needed = "Book a doctor appointment soon"
        elif worsened > 0:
            action_needed = "Monitor closely"
        else:
            action_needed = "No action needed"

        encouragement = "Every lab test gives you valuable insight into your health journey. "
        if trend_direction == "improving":
            encouragement += "Your improvements show that your efforts are paying off — keep it up!"
        elif trend_direction == "stable":
            encouragement += "Stable results mean your body is maintaining well. Keep up your healthy habits!"
        else:
            encouragement += "Remember that one set of results doesn't define your health — work with your doctor on a plan."

        return {
            "trend_summary": trend_summary,
            "trend_direction": trend_direction,
            "changes": changes,
            "action_needed": action_needed,
            "encouragement": encouragement,
        }, None

    except Exception as e:
        return None, str(e)
