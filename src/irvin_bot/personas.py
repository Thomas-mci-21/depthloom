from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from irvin_bot import REPO_ROOT
from irvin_bot.utils import load_yaml, read_jsonl

REQUIRED_SOURCE_COLUMNS = [
    "id",
    "persona_id",
    "source_type",
    "title",
    "author_or_speaker",
    "origin",
    "rights_flag",
    "citation_label",
    "ingest_status",
    "notes",
]


@dataclass
class PersonaBundle:
    persona_id: str
    root: Path
    spec: dict[str, Any]
    sources_manifest: list[dict[str, str]]
    eval_prompts: list[dict[str, Any]]


def personas_root(root: Path = REPO_ROOT) -> Path:
    return root / "personas"


def persona_dir(persona_id: str, root: Path = REPO_ROOT) -> Path:
    return personas_root(root) / persona_id


def load_sources_manifest(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return [dict(row) for row in reader]


def load_persona_bundle(persona_id: str, root: Path = REPO_ROOT) -> PersonaBundle:
    bundle_root = persona_dir(persona_id, root)
    if not bundle_root.exists():
        raise FileNotFoundError(f"Persona directory not found: {bundle_root}")

    spec = load_yaml(bundle_root / "persona.yaml")
    sources_manifest = load_sources_manifest(bundle_root / "sources_manifest.csv")
    eval_prompts = read_jsonl(bundle_root / "eval_prompts.jsonl")
    return PersonaBundle(
        persona_id=persona_id,
        root=bundle_root,
        spec=spec,
        sources_manifest=sources_manifest,
        eval_prompts=eval_prompts,
    )


def iter_persona_bundles(root: Path = REPO_ROOT) -> list[PersonaBundle]:
    bundles: list[PersonaBundle] = []
    for persona_yaml in sorted(personas_root(root).glob("*/persona.yaml")):
        bundles.append(load_persona_bundle(persona_yaml.parent.name, root))
    return bundles


def find_source_record(bundle: PersonaBundle, source_id: str) -> dict[str, str]:
    for record in bundle.sources_manifest:
        if record.get("id") == source_id:
            return record
    raise KeyError(f"Source record not found: {bundle.persona_id}/{source_id}")
