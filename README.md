# mera-lab-extractor

Prototype CLI that extracts lab report rows into structured JSON:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
$env:AI_GATEWAY_API_KEY="..."
$env:AI_GATEWAY_MODEL="openai/gpt-5.4-nano"
python main.py sample/file_1.pdf -o outputs/file_1.json
```

Batch mode:

```powershell
python batch.py sample -o outputs
```

## Structure

```text
mera-lab-extractor/
|-- extractor/
|   |-- pdf.py       # PDF/image/text preparation
|   |-- extract.py   # prompt wiring and single-file CLI
|   `-- validate.py  # plausibility checks and cost metadata
|-- ai_gateway.py    # Vercel AI Gateway OpenAI-compatible client
|-- batch.py         # directory runner
|-- main.py          # single report entrypoint
|-- prompts.py       # actual LLM prompts
`-- sample/          # bundled sample reports
```

## Evaluation Notes

**Problem decomposition.** The pipeline is deliberately split into document preparation, LLM extraction, and validation. PDFs/photos are rendered or loaded as images and sent to the multimodal model; text files and `--text-only-pdf` use text input for cheaper debugging. The extractor does not pretend OCR and extraction are the same problem: rendering/input preparation is separate from JSON row extraction.

**Trust calibration.** The LLM is asked for exact source snippets, confidence, and no inferred values. `extractor/validate.py` adds review flags for malformed rows, missing values/snippets, invalid confidence, low confidence, and physiologically suspicious values such as impossible hemoglobin, glucose, TSH, WBC, or platelet scales. It flags instead of silently correcting because wrong medical data should be reviewed.

**Cost awareness.** The default is one multimodal call per report using `openai/gpt-5.4-nano` through Vercel AI Gateway. PDF pages are capped with `LAB_MAX_PDF_PAGES` to limit runaway cost. The 10-report test run cost about `$0.0323` total, averaging about `$0.0032/report`; the cheapest single-test report was about `$0.0007`, and the long Sterling report was about `$0.0115`. At 10,000 reports/day I would route clean digital PDFs through text extraction first, use vision only for scans/photos, and escalate low-confidence reports to stronger models or human review.

**What I did not do.** No UI, deployment, database, queue, custom OCR engine, medical ontology, automatic unit conversion, or table reconstruction. Those are useful production pieces, but they would hide the main prototype judgment inside unnecessary infrastructure.

**Failure modes.** On the 10-report run, the weakest report is `sterling-accuris-pathology-sample-report-unlocked.pdf`: it is 19 pages, only the first 12 pages are sent by default, and it is the highest-cost file. The second weakest is `PL02.PDF`: it extracts many rows, but it is large and has denser layout than the simple Drlogy templates. With more time I would add golden-file evaluation, adaptive page selection, OCR/table extraction fallback, and richer unit/reference-range validation.

The actual prompts are in `prompts.py`. They are short, strict JSON prompts with exact source snippets so each row can be audited against the report instead of trusted blindly.
