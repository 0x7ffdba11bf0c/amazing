"""Small validated JSON registry for data-driven game content."""

import json
from pathlib import Path
from typing import Any, Mapping


class ContentValidationError(ValueError):
    """Raised when a content file or definition is invalid."""


def load_json_registry(
        path: Path, required_fields: tuple[str, ...],
        id_field: str = "key",
        field_types: Mapping[str, type] | None = None) -> tuple[
            dict[str, Any], ...]:
    """Load a JSON object list and validate identifiers and required fields."""
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ContentValidationError(
            f"Content file not found: {path}"
        ) from error
    except (json.JSONDecodeError, UnicodeError, OSError) as error:
        raise ContentValidationError(
            f"Invalid content file {path}: {error}"
        ) from error
    if not isinstance(document, list):
        raise ContentValidationError(
            f"{path}: content root must be a JSON array"
        )

    identifiers: set[str] = set()
    definitions: list[dict[str, Any]] = []
    for index, definition in enumerate(document):
        location = f"{path}: item {index}"
        if not isinstance(definition, dict):
            raise ContentValidationError(
                f"{location}: definition must be a JSON object"
            )
        missing = [
            field for field in required_fields
            if field not in definition
        ]
        if missing:
            raise ContentValidationError(
                f"{location}: missing fields: {', '.join(missing)}"
            )
        for field, expected_type in (field_types or {}).items():
            if field not in definition:
                continue
            value = definition[field]
            if expected_type is int:
                valid = type(value) is int
            else:
                valid = isinstance(value, expected_type)
            if not valid:
                raise ContentValidationError(
                    f"{location}: field {field} must be "
                    f"{expected_type.__name__}"
                )
        identifier = definition.get(id_field)
        if not isinstance(identifier, str) or not identifier:
            raise ContentValidationError(
                f"{location}: field {id_field} must be a non-empty string"
            )
        if identifier in identifiers:
            raise ContentValidationError(
                f"{path}: duplicate {id_field}: {identifier}"
            )
        identifiers.add(identifier)
        definitions.append(definition)
    return tuple(definitions)
