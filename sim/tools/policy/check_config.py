from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml


def check_config(config_dir: Path, vendor_version_path: Path | None = None) -> list[str]:
    errors: list[str] = []
    files = sorted(p for p in config_dir.iterdir() if p.is_file() and p.suffix.lower() in {".json", ".yaml", ".yml"})
    if not files:
        return [f"{config_dir}: no JSON or YAML config files found"]
    parsed: dict[str, object] = {}
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
            if path.suffix.lower() == ".json":
                parsed[path.name] = json.loads(text)
            else:
                parsed[path.name] = yaml.safe_load(text)
        except Exception as exc:
            errors.append(f"{path.name}: parse error: {exc}")
    lock = parsed.get("source.lock.json")
    if isinstance(lock, dict) and vendor_version_path is not None and vendor_version_path.exists():
        version = vendor_version_path.read_text(encoding="utf-8").strip()
        tag = str(lock.get("ez_template", {}).get("tag", "")).lstrip("v")
        if tag and version != tag:
            errors.append(f"source.lock.json ez_template.tag={tag!r} but vendored version={version!r}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config-dir", default=None)
    args = parser.parse_args(argv)
    sim = Path(__file__).resolve().parents[2]
    config_dir = Path(args.config_dir).resolve() if args.config_dir else sim / "config"
    vendor_version = sim / "vendor" / "EZ-Template" / "version"
    errors = check_config(config_dir, vendor_version)
    for error in errors:
        print(error)
    if errors:
        print(f"config_check=fail errors={len(errors)}")
        return 1
    count = len([p for p in config_dir.iterdir() if p.suffix.lower() in {".json", ".yaml", ".yml"}])
    print(f"config_check=ok files={count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
