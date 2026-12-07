"""Low-level persistence paths and atomic file helpers."""

import os
import tempfile
import hashlib
import hmac
import json
from pathlib import Path
from typing import Any, Optional

from saves.schemas import LoadedRecord, SAVE_SLOT_COUNT, SaveStoreError


def backup_path(path: Path) -> Path:
    return path.with_name(path.name + ".bak")


def save_path_for_slot(base_path: Path, slot: int) -> Path:
    if not isinstance(slot, int) or isinstance(slot, bool):
        raise ValueError("Save slot must be an integer")
    if not 1 <= slot <= SAVE_SLOT_COUNT:
        raise ValueError(
            f"Save slot must be between 1 and {SAVE_SLOT_COUNT}"
        )
    if slot == 1:
        return base_path
    return base_path.with_name(
        f"{base_path.stem}.slot{slot}{base_path.suffix}"
    )


def unused_corrupt_path(path: Path) -> Path:
    candidate = path.with_name(path.name + ".corrupt")
    suffix = 1
    while candidate.exists():
        candidate = path.with_name(f"{path.name}.corrupt.{suffix}")
        suffix += 1
    return candidate


def atomic_write_bytes(path: Path, contents: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=path.parent, prefix=f".{path.name}.",
                suffix=".tmp", delete=False) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(contents)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass


def atomic_write(path: Path, contents: str) -> None:
    atomic_write_bytes(path, contents.encode("utf-8"))


def canonical_payload(payload: dict[str, Any]) -> str:
    try:
        return json.dumps(
            payload, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False
        )
    except (TypeError, ValueError) as error:
        raise SaveStoreError(
            f"Record data is not JSON serializable: {error}"
        ) from error


def verified_payload(
        document: dict[str, Any], expected_format: str,
        schema_version: int) -> dict[str, Any]:
    version = document.get("schema_version")
    if not isinstance(version, int) or isinstance(version, bool):
        raise SaveStoreError("Save schema version must be an integer")
    if version != schema_version:
        raise SaveStoreError(
            f"Unsupported save schema version: {version}"
        )
    if document.get("format") != expected_format:
        raise SaveStoreError("Save format identifier is invalid")

    payload = document.get("payload")
    checksum = document.get("checksum")
    if not isinstance(payload, dict) or not isinstance(checksum, str):
        raise SaveStoreError("Save payload or checksum is invalid")
    actual_checksum = hashlib.sha256(
        canonical_payload(payload).encode("utf-8")
    ).hexdigest()
    if not hmac.compare_digest(checksum, actual_checksum):
        raise SaveStoreError("Save integrity check failed")
    return payload


def encode_envelope(
        format_name: str, payload: dict[str, Any],
        schema_version: int) -> str:
    if not isinstance(payload, dict):
        raise SaveStoreError("Save payload must be a JSON object")
    canonical = canonical_payload(payload)
    envelope = {
        "format": format_name,
        "schema_version": schema_version,
        "payload": payload,
        "checksum": hashlib.sha256(
            canonical.encode("utf-8")
        ).hexdigest(),
    }
    try:
        return json.dumps(
            envelope, ensure_ascii=False, separators=(",", ":"),
            allow_nan=False
        )
    except (TypeError, ValueError) as error:
        raise SaveStoreError(
            f"Save data is not JSON serializable: {error}"
        ) from error


def decode_record(
        contents: str, format_name: str, allow_legacy_object: bool,
        legacy_list_key: Optional[str],
        schema_version: int) -> LoadedRecord:
    try:
        document = json.loads(contents)
    except (json.JSONDecodeError, TypeError) as error:
        raise SaveStoreError(
            f"Invalid {format_name} JSON: {error}"
        ) from error

    if isinstance(document, dict) and "schema_version" not in document:
        if not allow_legacy_object:
            raise SaveStoreError(
                f"Unversioned {format_name} is not supported"
            )
        return LoadedRecord(document, migrated=True)
    if isinstance(document, list) and legacy_list_key is not None:
        return LoadedRecord(
            {legacy_list_key: document}, migrated=True
        )
    if not isinstance(document, dict):
        raise SaveStoreError(
            f"{format_name} must contain a JSON object"
        )
    return LoadedRecord(
        verified_payload(document, format_name, schema_version)
    )


def load_record(
        path: Path, format_name: str, allow_legacy_object: bool = False,
        legacy_list_key: Optional[str] = None,
        schema_version: int = 1) -> Optional[LoadedRecord]:
    candidates = (path, backup_path(path))
    failures: list[str] = []
    found = False
    for index, candidate in enumerate(candidates):
        try:
            contents = candidate.read_text(encoding="utf-8")
        except FileNotFoundError:
            continue
        except (OSError, UnicodeError) as error:
            found = True
            failures.append(f"{candidate.name}: {error}")
            continue
        found = True
        try:
            loaded = decode_record(
                contents, format_name, allow_legacy_object,
                legacy_list_key, schema_version
            )
        except (SaveStoreError, UnicodeError) as error:
            failures.append(f"{candidate.name}: {error}")
            continue
        return LoadedRecord(
            loaded.payload,
            migrated=loaded.migrated,
            recovered_from_backup=index == 1,
        )

    if not found:
        return None
    details = "; ".join(failures)
    raise SaveStoreError(
        f"No valid {format_name} record or backup was found: {details}"
    )


def preserve_previous_record(
        path: Path, format_name: str, allow_legacy_object: bool,
        legacy_list_key: Optional[str], schema_version: int,
        atomic_write_bytes_func: Any = atomic_write_bytes) -> None:
    try:
        contents = path.read_bytes()
    except FileNotFoundError:
        return
    try:
        decode_record(
            contents.decode("utf-8"), format_name,
            allow_legacy_object, legacy_list_key, schema_version
        )
    except (SaveStoreError, UnicodeError):
        atomic_write_bytes_func(
            unused_corrupt_path(path), contents
        )
        return
    atomic_write_bytes_func(backup_path(path), contents)


def write_record(
        path: Path, format_name: str, payload: dict[str, Any],
        allow_legacy_object: bool = False,
        legacy_list_key: Optional[str] = None,
        schema_version: int = 1,
        atomic_write_func: Any = atomic_write,
        atomic_write_bytes_func: Any = atomic_write_bytes) -> None:
    contents = encode_envelope(format_name, payload, schema_version)
    preserve_previous_record(
        path, format_name, allow_legacy_object,
        legacy_list_key, schema_version, atomic_write_bytes_func
    )
    atomic_write_func(path, contents)
