from __future__ import annotations

import os
from typing import Any

from extractor.pdf import ReportInput

DEFAULT_MODEL = "openai/gpt-5.4-nano"
GPT_5_4_NANO_INPUT_PER_1M = 0.20
GPT_5_4_NANO_CACHED_INPUT_PER_1M = 0.02
GPT_5_4_NANO_OUTPUT_PER_1M = 1.25


def validate_result(payload: dict[str, Any], report: ReportInput) -> dict[str, Any]:
    llm_metadata = payload.pop("_llm_metadata", {})
    tests = payload.get("tests")
    if not isinstance(tests, list):
        tests = []
        payload["tests"] = tests

    warnings = list(report.warnings)
    if not report.text.strip() and not report.image_urls:
        warnings.append("No report content extracted.")

    malformed_test_count = 0
    for test in tests:
        if not isinstance(test, dict):
            malformed_test_count += 1
            continue
        issues = validate_test(test)
        test["validation"] = {
            "status": "review" if issues else "ok",
            "issues": issues,
        }

    if malformed_test_count:
        warnings.append(f"{malformed_test_count} test rows were not JSON objects and could not be validated.")

    metadata = {
        "input_method": report.method,
        "warnings": warnings,
        "test_count": len(tests),
        "model": os.getenv("AI_GATEWAY_MODEL", DEFAULT_MODEL),
    }
    if llm_metadata:
        metadata["llm"] = _with_cost_estimate(llm_metadata)
    payload["metadata"] = metadata
    return payload


def validate_test(test: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    name = str(test.get("test_name") or "").lower()
    unit = str(test.get("unit") or "").lower()
    value = _parse_number(test.get("value"))

    if not test.get("test_name"):
        issues.append("missing_test_name")
    if test.get("value") in (None, ""):
        issues.append("missing_value")
    if not test.get("source_snippet"):
        issues.append("missing_source_snippet")
    if test.get("confidence") is not None:
        try:
            confidence = float(test["confidence"])
            if not 0 <= confidence <= 1:
                issues.append("invalid_confidence")
            elif confidence < 0.65:
                issues.append("low_llm_confidence")
        except (TypeError, ValueError):
            issues.append("invalid_confidence")

    if value is None:
        return issues

    if "hemoglobin" in name or name in {"hb", "hgb"}:
        if "g/dl" in unit and not 3 <= value <= 25:
            issues.append("physiologically_implausible_hemoglobin_g_dl")
    if "glucose" in name and ("mg/dl" in unit or unit == "") and not 20 <= value <= 800:
        issues.append("physiologically_implausible_glucose_mg_dl")
    if ("tsh" in name or "thyroid stimulating" in name) and value > 200:
        issues.append("physiologically_implausible_tsh")
    if "platelet" in name or name == "plt":
        if _is_absolute_cell_count_unit(unit):
            if not 10_000 <= value <= 1_500_000:
                issues.append("physiologically_implausible_platelet_absolute_count")
        elif value > 2000:
            issues.append("platelet_value_may_have_wrong_unit_or_decimal")
    if "wbc" in name or "white blood" in name or "leucocyte" in name:
        if _is_absolute_cell_count_unit(unit):
            if not 500 <= value <= 100_000:
                issues.append("physiologically_implausible_wbc_absolute_count")
        elif value > 500:
            issues.append("wbc_value_may_have_wrong_unit_or_decimal")

    return issues


def _parse_number(value: Any) -> float | None:
    if value is None:
        return None
    token = str(value).strip().replace(",", "")
    token = token.lstrip("<>~= ")
    try:
        return float(token.split()[0])
    except (IndexError, ValueError):
        return None


def _is_absolute_cell_count_unit(unit: str) -> bool:
    return any(
        token in unit
        for token in (
            "/cmm",
            "cumm",
            "cells/mcl",
            "cells/microliter",
            "cells/ul",
        )
    )


def _with_cost_estimate(llm_metadata: dict[str, Any]) -> dict[str, Any]:
    usage = llm_metadata.get("usage") or {}
    input_tokens = _int_or_zero(usage.get("prompt_tokens") or usage.get("input_tokens"))
    output_tokens = _int_or_zero(usage.get("completion_tokens") or usage.get("output_tokens"))
    cached_input_tokens = _cached_input_tokens(usage)
    uncached_input_tokens = max(input_tokens - cached_input_tokens, 0)
    estimated_cost = (
        uncached_input_tokens * GPT_5_4_NANO_INPUT_PER_1M
        + cached_input_tokens * GPT_5_4_NANO_CACHED_INPUT_PER_1M
        + output_tokens * GPT_5_4_NANO_OUTPUT_PER_1M
    ) / 1_000_000
    return {
        **llm_metadata,
        "estimated_cost_usd": round(estimated_cost, 8),
        "pricing": {
            "input_per_1m_tokens_usd": GPT_5_4_NANO_INPUT_PER_1M,
            "cached_input_per_1m_tokens_usd": GPT_5_4_NANO_CACHED_INPUT_PER_1M,
            "output_per_1m_tokens_usd": GPT_5_4_NANO_OUTPUT_PER_1M,
        },
    }


def _cached_input_tokens(usage: dict[str, Any]) -> int:
    prompt_details = usage.get("prompt_tokens_details")
    if isinstance(prompt_details, dict):
        return _int_or_zero(prompt_details.get("cached_tokens"))
    input_details = usage.get("input_tokens_details")
    if isinstance(input_details, dict):
        return _int_or_zero(input_details.get("cached_tokens"))
    return 0


def _int_or_zero(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0
