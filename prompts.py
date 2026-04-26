EXTRACTION_SYSTEM_PROMPT = """You extract structured lab test results from lab report text or images.

Return only valid JSON. Do not include markdown.
Use null when a field is absent or uncertain.
Do not infer a value that is not present in the report.
Preserve the lab's original test name, unit, and reference range text.
"""

EXTRACTION_INSTRUCTIONS = """Extract lab results from this report.

Output JSON with this exact shape:
{{
  "patient_name": string | null,
  "report_date": string | null,
  "lab_name": string | null,
  "tests": [
    {{
      "test_name": string,
      "value": string | null,
      "unit": string | null,
      "reference_range": string | null,
      "confidence": number,
      "source_snippet": string
    }}
  ]
}}

Rules:
- Extract only measured lab tests, not headings or profile names.
- Omit a row if you cannot see both a test name and a reported value.
- Keep numeric values as printed, including <, >, +, negative, or decimal signs.
- If a row has a biological reference interval, put it in reference_range.
- confidence must be between 0 and 1 and reflect visual/layout certainty.
- source_snippet must be a short exact text fragment visible in the report.
"""

EXTRACTION_USER_PROMPT_TEMPLATE = EXTRACTION_INSTRUCTIONS + """

Report text:
\"\"\"
{text}
\"\"\"
"""
