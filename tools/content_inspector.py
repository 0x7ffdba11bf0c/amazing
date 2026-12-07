"""Inspect JSON-backed content counts and identifiers."""

from pathlib import Path
import json


def main() -> int:
    content_dir = Path(__file__).resolve().parents[1] / "content"
    print("A-Maze-ing content inspector")
    for path in sorted(content_dir.glob("*.json")):
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as error:
            print(f"  {path.name}: INVALID ({error})")
            continue
        if isinstance(document, list):
            identifiers = [
                str(item.get("key", "?"))
                for item in document
                if isinstance(item, dict)
            ]
            preview = ", ".join(identifiers[:8])
            if len(identifiers) > 8:
                preview += ", ..."
            print(
                f"  {path.name}: {len(document)} entries"
                f"{' - ' + preview if preview else ''}"
            )
        else:
            print(f"  {path.name}: INVALID root")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
