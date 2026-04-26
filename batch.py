from __future__ import annotations

import argparse
import json
from pathlib import Path

from extractor.extract import run
from extractor.pdf import IMAGE_SUFFIXES

SUPPORTED_SUFFIXES = {".pdf", ".txt", ".text", *IMAGE_SUFFIXES}


def main() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(override=True)
    except ModuleNotFoundError:
        pass

    parser = argparse.ArgumentParser(description="Extract structured lab results for every report in a directory.")
    parser.add_argument("input_dir", type=Path, help="Directory containing report files")
    parser.add_argument("-o", "--output-dir", type=Path, default=Path("outputs"), help="Directory for JSON outputs")
    parser.add_argument("--text-only-pdf", action="store_true", help="Use selectable PDF text instead of vision")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    summary = []
    for path in sorted(args.input_dir.iterdir()):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_SUFFIXES:
            continue
        output_path = args.output_dir / f"{path.stem}.json"
        try:
            result = run(path, output_path, text_only_pdf=args.text_only_pdf)
            summary.append({"file": path.name, "status": "ok", "tests": result["metadata"]["test_count"]})
        except Exception as exc:
            summary.append({"file": path.name, "status": "error", "error": str(exc)})

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
