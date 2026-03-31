import PyPDF2
import io
import re


def extract_text_from_pdf(file_obj):
    """Extract text from an uploaded PDF file object."""
    try:
        reader = PyPDF2.PdfReader(file_obj)
        text_parts = []

        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)

        text = "\n".join(text_parts)

        # Clean up text while PRESERVING lab values and structure
        # Replace multiple spaces (but not newlines) with single space
        text = re.sub(r'[^\S\n]+', ' ', text)
        # Remove excessive blank lines
        text = re.sub(r'\n{4,}', '\n\n', text)
        text = text.strip()

        if len(text) < 30:
            return None, (
                "Could not extract readable text from this PDF. "
                "This might be a scanned/image-based PDF. "
                "Please try the 'Paste Text' tab instead — copy the values "
                "from your report and paste them manually."
            )

        return text, None

    except Exception as e:
        return None, f"Error reading PDF: {str(e)}. Please try again with a different file."


def extract_text_from_manual(form_data):
    """Build a text report from manually entered form data."""
    lines = ["MANUAL LAB REPORT ENTRY\n"]
    for key, value in form_data.items():
        if key.startswith("param_name_"):
            idx = key.replace("param_name_", "")
            name = value
            val = form_data.get(f"param_value_{idx}", "")
            unit = form_data.get(f"param_unit_{idx}", "")
            if name and val:
                lines.append(f"{name}: {val} {unit}")
    return "\n".join(lines), None
