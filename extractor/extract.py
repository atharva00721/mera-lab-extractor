from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Callable

from extractor.pdf import ReportInput, prepare_report_input
from extractor.validate import validate_result
from prompts import EXTRACTION_INSTRUCTIONS, EXTRACTION_SYSTEM_PROMPT, EXTRACTION_USER_PROMPT_TEMPLATE


def extract_structured(report: ReportInput) -> dict[str, Any]:
    from ai_gateway import chat_completion, chat_messages

    if report.image_urls:
        content: list[dict[str, Any]] = [{"type": "text", "text": EXTRACTION_INSTRUCTIONS}]
        content.extend({"type": "image_url", "image_url": {"url": image_url}} for image_url in report.image_urls)
        messages = [
            {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
            {"role": "user", "content": content},
        ]
        response = _chat_json(lambda **kwargs: chat_messages(messages, **kwargs))
        payload = _loads_json_object(response.choices[0].message.content or "{}")
        _attach_llm_metadata(payload, response)
        return payload

    prompt = EXTRACTION_USER_PROMPT_TEMPLATE.format(text=report.text[:45000])
    response = _chat_json(
        lambda **kwargs: chat_completion(prompt, system=EXTRACTION_SYSTEM_PROMPT, **kwargs)
    )
    payload = _loads_json_object(response.choices[0].message.content or "{}")
    _attach_llm_metadata(payload, response)
    return payload


def run(input_path: Path, output_path: Path | None, *, text_only_pdf: bool) -> dict[str, Any]:
    report = prepare_report_input(input_path, text_only_pdf=text_only_pdf)
    if not report.text.strip() and not report.image_urls:
        payload: dict[str, Any] = {"patient_name": None, "report_date": None, "lab_name": None, "tests": []}
    else:
        payload = extract_structured(report)

    result = validate_result(payload, report)
    encoded = json.dumps(result, ensure_ascii=False, indent=2)
    if output_path:
        output_path.write_text(encoded + "\n", encoding="utf-8")
    else:
        print(encoded)
    return result


def main() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(override=True)
    except ModuleNotFoundError:
        pass

    parser = argparse.ArgumentParser(description="Extract structured lab results from a report file.")
    parser.add_argument("input", type=Path, help="PDF, image, or text lab report")
    parser.add_argument("-o", "--output", type=Path, help="Write JSON to this path")
    parser.add_argument("--text-only-pdf", action="store_true", help="Use selectable PDF text instead of vision")
    args = parser.parse_args()
    run(args.input, args.output, text_only_pdf=args.text_only_pdf)


def _chat_json(call: Callable[..., Any]):
    try:
        return call(
            temperature=0,
            response_format={"type": "json_object"},
        )
    except Exception as exc:
        if "response_format" not in str(exc).lower():
            raise
        return call(temperature=0)


def _loads_json_object(content: str) -> dict[str, Any]:
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise
        parsed = json.loads(content[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("LLM response must be a JSON object.")
    return parsed


def _attach_llm_metadata(payload: dict[str, Any], response: Any) -> None:
    usage = getattr(response, "usage", None)
    if not usage:
        return
    if hasattr(usage, "model_dump"):
        usage_data = usage.model_dump(mode="json", exclude_none=True)
    elif isinstance(usage, dict):
        usage_data = usage
    else:
        usage_data = {
            "prompt_tokens": getattr(usage, "prompt_tokens", None),
            "completion_tokens": getattr(usage, "completion_tokens", None),
            "total_tokens": getattr(usage, "total_tokens", None),
        }
    payload["_llm_metadata"] = {"usage": usage_data}
