from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from depthloom import REPO_ROOT
from depthloom.personas import REQUIRED_SOURCE_COLUMNS, iter_persona_bundles
from depthloom.utils import load_markdown


def load_schema(name: str, root: Path = REPO_ROOT) -> dict[str, Any]:
    return json.loads((root / "schemas" / name).read_text(encoding="utf-8"))


def _schema_errors(document: Any, schema_name: str, label: str) -> list[str]:
    validator = Draft202012Validator(load_schema(schema_name))
    errors = sorted(validator.iter_errors(document), key=lambda item: list(item.path))
    return [f"{label}: {error.message}" for error in errors]


def validate_eval_prompt(prompt: dict[str, Any], persona_id: str, path: Path, line_number: int) -> list[str]:
    errors: list[str] = []
    for field in ["id", "persona_id", "category", "prompt"]:
        if not prompt.get(field):
            errors.append(f"{path}:{line_number} missing field `{field}`")
    if prompt.get("persona_id") and prompt["persona_id"] != persona_id:
        errors.append(f"{path}:{line_number} persona_id mismatch: {prompt['persona_id']} != {persona_id}")
    return errors


def validate_markdown_assets(persona_root: Path) -> list[str]:
    errors: list[str] = []
    for folder_name in ["normalized", "public"]:
        base = persona_root / "knowledge" / folder_name
        if not base.exists():
            continue
        for markdown_path in base.glob("**/*.md"):
            if markdown_path.name == "README.md":
                continue
            metadata, _ = load_markdown(markdown_path)
            for key in ["persona_id", "source_id", "source_type", "title", "citation_label", "origin"]:
                if key not in metadata:
                    errors.append(f"{markdown_path} missing front matter `{key}`")
    return errors


def validate_chunk_assets(persona_root: Path) -> list[str]:
    errors: list[str] = []
    chunk_root = persona_root / "knowledge" / "chunks"
    if not chunk_root.exists():
        return errors

    for chunk_path in chunk_root.glob("**/*.jsonl"):
        with chunk_path.open("r", encoding="utf-8") as handle:
            for line_number, raw_line in enumerate(handle, start=1):
                line = raw_line.strip()
                if not line:
                    continue
                data = json.loads(line)
                for key in ["id", "persona_id", "source_id", "citation_label", "document_name", "text"]:
                    if not data.get(key):
                        errors.append(f"{chunk_path}:{line_number} missing `{key}`")
    return errors


def validate_theme_assets(persona_root: Path) -> list[str]:
    errors: list[str] = []
    theme_root = persona_root / "themes"
    if not theme_root.exists():
        return errors

    for theme_path in theme_root.glob("*.md"):
        if theme_path.name == "README.md":
            continue
        metadata, _ = load_markdown(theme_path)
        for key in ["persona_id", "theme_id", "title", "source_ids"]:
            if key not in metadata:
                errors.append(f"{theme_path} missing front matter `{key}`")
        if metadata.get("source_ids") and not isinstance(metadata["source_ids"], list):
            errors.append(f"{theme_path} front matter `source_ids` must be a list")
    return errors


def validate_repo(root: Path = REPO_ROOT) -> list[str]:
    bundles = iter_persona_bundles(root)
    if not bundles:
        return ["No persona bundles found."]

    errors: list[str] = []
    source_validator = Draft202012Validator(load_schema("source_record.schema.json"))
    for bundle in bundles:
        persona_label = str(bundle.root / "persona.yaml")
        errors.extend(_schema_errors(bundle.spec, "persona.schema.json", persona_label))
        if bundle.spec.get("id") != bundle.persona_id:
            errors.append(f"{persona_label}: id must equal directory name `{bundle.persona_id}`")

        manifest_path = bundle.root / "sources_manifest.csv"
        for index, source in enumerate(bundle.sources_manifest, start=2):
            missing_columns = [column for column in REQUIRED_SOURCE_COLUMNS if column not in source]
            if missing_columns:
                errors.append(f"{manifest_path}:{index} missing columns {', '.join(missing_columns)}")
                continue
            for error in source_validator.iter_errors(source):
                errors.append(f"{manifest_path}:{index} {error.message}")
            if source.get("persona_id") != bundle.persona_id:
                errors.append(
                    f"{manifest_path}:{index} persona_id mismatch: {source.get('persona_id')} != {bundle.persona_id}"
                )

        eval_path = bundle.root / "eval_prompts.jsonl"
        with eval_path.open("r", encoding="utf-8") as handle:
            for line_number, raw_line in enumerate(handle, start=1):
                if not raw_line.strip():
                    continue
                prompt = json.loads(raw_line)
                errors.extend(validate_eval_prompt(prompt, bundle.persona_id, eval_path, line_number))

        errors.extend(validate_markdown_assets(bundle.root))
        errors.extend(validate_chunk_assets(bundle.root))
        errors.extend(validate_theme_assets(bundle.root))

    return errors
