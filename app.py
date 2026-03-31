from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS
from utils.pdf_reader import extract_text_from_pdf
from utils.ai_analyzer import analyze_report, compare_two_reports
from dotenv import load_dotenv
import os
import json
import uuid
from datetime import datetime

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "medireport-dev-secret-2024")
CORS(app)

# In-memory store for demo (replace with Firebase in production)
report_store = {}


def get_user_id():
    if "user_id" not in session:
        session["user_id"] = str(uuid.uuid4())
    return session["user_id"]


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    user_id = get_user_id()
    error = None
    result = None

    patient_name = request.form.get("patient_name", "").strip()
    patient_age = request.form.get("patient_age", "").strip()
    patient_gender = request.form.get("patient_gender", "").strip()

    # Get report text
    report_text = ""
    input_method = request.form.get("input_method", "upload")

    if input_method == "upload":
        file = request.files.get("report_file")
        if not file or file.filename == "":
            return render_template("index.html", error="Please select a PDF file to upload.")
        if not file.filename.lower().endswith(".pdf"):
            return render_template("index.html", error="Only PDF files are supported. Please upload a .pdf file.")
        report_text, error = extract_text_from_pdf(file)

    elif input_method == "paste":
        report_text = request.form.get("report_text", "").strip()
        if not report_text:
            return render_template("index.html", error="Please paste your report text.")

    if error:
        return render_template("index.html", error=error)

    if not report_text:
        return render_template("index.html", error="No report content found. Please try again.")

    # Call AI
    result, ai_error = analyze_report(report_text, patient_name, patient_age, patient_gender)

    if ai_error or not result:
        return render_template("index.html",
            error=f"Analysis failed: {ai_error}. Please check your API key and try again.")

    # Store report
    report_id = str(uuid.uuid4())[:8]
    if user_id not in report_store:
        report_store[user_id] = []

    report_entry = {
        "id": report_id,
        "timestamp": datetime.now().strftime("%d %b %Y, %I:%M %p"),
        "patient_name": patient_name or "Patient",
        "report_type": result.get("report_type", "Lab Report"),
        "overall_status": result.get("overall_status", ""),
        "overall_color": result.get("overall_color", "green"),
        "analysis": result
    }
    report_store[user_id].append(report_entry)

    return render_template("result.html",
        data=result,
        report_id=report_id,
        patient_name=patient_name or "Patient",
        timestamp=report_entry["timestamp"]
    )


@app.route("/history")
def history():
    user_id = get_user_id()
    reports = report_store.get(user_id, [])
    return render_template("history.html", reports=reports)


@app.route("/compare", methods=["POST"])
def compare():
    user_id = get_user_id()
    reports = report_store.get(user_id, [])
    id1 = request.form.get("report1_id")
    id2 = request.form.get("report2_id")

    r1 = next((r for r in reports if r["id"] == id1), None)
    r2 = next((r for r in reports if r["id"] == id2), None)

    if not r1 or not r2:
        return render_template("history.html", reports=reports,
            error="Could not find the selected reports.")

    comparison, err = compare_two_reports(r1["analysis"], r2["analysis"])
    if err:
        return render_template("history.html", reports=reports,
            error=f"Comparison failed: {err}")

    return render_template("compare.html",
        comparison=comparison,
        report1=r1,
        report2=r2
    )


@app.route("/report/<report_id>")
def view_report(report_id):
    user_id = get_user_id()
    reports = report_store.get(user_id, [])
    report = next((r for r in reports if r["id"] == report_id), None)
    if not report:
        return redirect(url_for("index"))
    return render_template("result.html",
        data=report["analysis"],
        report_id=report_id,
        patient_name=report["patient_name"],
        timestamp=report["timestamp"]
    )


if __name__ == "__main__":
    print("\n✅  MediClear is running!")
    print("📋  Open your browser at: http://localhost:5000\n")
    app.run(debug=True, port=5000)
