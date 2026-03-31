# MediClear — AI Medical Report Translator

**Understand your lab reports in plain English. Instantly.**

MediClear is an AI-powered web app that takes any blood test, CBC, lipid panel, or metabolic lab report and translates it into simple, clear English that anyone can understand — with color-coded results, risk flags, doctor questions, and lifestyle tips.

---

## Features

- Upload PDF lab reports or paste text directly
- Plain English explanation for every parameter
- Color-coded results (green / yellow / red)
- Risk flags for concerning values
- Personalized doctor questions based on your results
- Lifestyle tips tailored to your specific results
- Save and compare multiple reports over time
- Trend analysis — see if you're improving or worsening

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.10+, Flask |
| AI | Claude claude-sonnet-4-20250514 (Anthropic) |
| PDF Parsing | PyPDF2 |
| Frontend | HTML5, Tailwind CSS (CDN), Vanilla JS |
| Fonts | Fraunces + DM Sans (Google Fonts) |
| Database | Built-in JSON reference ranges (no external DB needed) |
| Session Storage | Flask sessions (in-memory for demo) |

---

## Database

The lab reference ranges database is built directly into the app at `data/lab_reference.json`.  
It contains **30+ common lab tests** with clinically validated reference ranges sourced from:
- Laposata's Laboratory Medicine
- Stanford Medicine reference ranges
- American Board of Internal Medicine

Tests covered include: Hemoglobin, WBC, Platelets, RBC, Hematocrit, MCV, Glucose, HbA1c, Creatinine, BUN, Sodium, Potassium, ALT, AST, Total Cholesterol, LDL, HDL, Triglycerides, TSH, Vitamin D, Vitamin B12, Iron, Uric Acid, eGFR, and more.

---

## Setup — Run Locally in 5 Minutes

### Step 1 — Clone / download the project

```bash
cd medical-translator
```

### Step 2 — Create a virtual environment

```bash
python -m venv venv

# Mac/Linux:
source venv/bin/activate

# Windows:
venv\Scripts\activate
```

### Step 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4 — Set up your API key

```bash
cp .env.example .env
```

Open `.env` and replace `your_anthropic_api_key_here` with your actual key.  
Get a free key at: https://console.anthropic.com

### Step 5 — Run the app

```bash
python app.py
```

Open your browser at: **http://localhost:5000**

---

## Project Structure

```
medical-translator/
├── app.py                    ← Main Flask application
├── requirements.txt          ← Python dependencies
├── .env.example             ← Environment variable template
├── .env                     ← Your API keys (create from .env.example)
│
├── data/
│   └── lab_reference.json   ← Built-in lab reference ranges database
│
├── utils/
│   ├── pdf_reader.py        ← PDF text extraction
│   └── ai_analyzer.py       ← Claude AI integration + prompts
│
└── templates/
    ├── base.html            ← Shared layout, nav, styles
    ├── index.html           ← Upload page
    ├── result.html          ← Results page
    ├── history.html         ← Report history
    └── compare.html         ← Report comparison / trends
```

---

## PPT Presentation Content

### Slide 1 — Title
**MediClear**
*AI-Powered Medical Report Translator*
"Your lab report, finally explained."

### Slide 2 — The Problem
- 77 million+ diabetic patients in India alone receive complex lab reports
- Reports are full of jargon: "serum creatinine 1.4 mg/dL", "lymphocyte count 18%"
- Patients either panic-Google everything, ignore the report, or wait weeks to ask a doctor
- No free tool explains reports in simple, personal language

### Slide 3 — Our Solution
MediClear translates any lab report into plain English in under 15 seconds.
- Upload your PDF or paste the text
- AI reads every value and explains what it means *for you*
- Color-coded results: green (normal), yellow (watch this), red (see your doctor)
- Specific questions to ask your doctor, based on your actual results

### Slide 4 — Key Features
1. **Instant translation** — 10-15 seconds per report
2. **Plain English** — No jargon, explained like a knowledgeable friend
3. **Color-coded risk flags** — See what's normal vs concerning at a glance
4. **Doctor questions** — 3 specific, relevant questions based on your results
5. **Trend tracking** — Compare reports over time to see if you're improving
6. **Lifestyle tips** — Personalized based on your actual results

### Slide 5 — How It Works (Technical)
1. User uploads PDF → PyPDF2 extracts text
2. Text + patient context → Claude claude-sonnet-4-20250514 AI
3. AI returns structured JSON with plain English explanations
4. Flask renders beautiful, color-coded results page
5. Reports saved to session for trend comparison

### Slide 6 — Demo
[Live demo of uploading a blood test PDF]

### Slide 7 — Market & Impact
- **Target users**: 600M+ Indians who receive lab reports annually
- **Target clinics**: Small clinics and diagnostic labs in tier-2/3 cities
- **Real impact**: Reduces medical anxiety, improves doctor consultation quality
- **India-specific**: Handles common deficiencies (Vitamin D, B12) common in Indian patients

### Slide 8 — Future Roadmap
- WhatsApp integration — receive translation via WhatsApp
- Doctor dashboard — doctors can share translated reports with patients
- Multilingual support — Tamil, Hindi, Telugu explanations
- Hospital API integration — auto-receive reports from diagnostic labs

---

## Important Notes

- This tool is for **educational purposes only** — not medical advice
- Always consult a qualified doctor for diagnosis and treatment
- Reports are not permanently stored between browser sessions in the demo version
