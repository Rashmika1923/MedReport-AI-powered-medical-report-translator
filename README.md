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
## Important Notes

- This tool is for **educational purposes only** — not medical advice
- Always consult a qualified doctor for diagnosis and treatment
- Reports are not permanently stored between browser sessions in the demo version
