"""Create a source-only archive; never enumerate arbitrary workspace files."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def package(root: Path, output: Path) -> list[str]:
    root = root.resolve()
    candidates = [root / name for name in ("README.md", "LICENSE", "pyproject.toml", ".gitignore", ".gitattributes",
                                           "AGENTS.md", "agent.md", "skill.md")]
    for folder, pattern in (("src", "*.py"), ("tests", "*.py"), ("scripts", "*.py"),
                            ("docs", "*.md"), ("notebooks", "*.ipynb"), (".github", "*.yml")):
        candidates.extend((root / folder).rglob(pattern))
    candidates.extend((root / ".agents" / "skills").rglob("SKILL.md"))
    candidates.extend((root / ".agents" / "skills").rglob("openai.yaml"))
    files = sorted({path for path in candidates if path.is_file()}, key=lambda path: path.as_posix())
    manifest = {}
    for path in files:
        if path.is_symlink() or root not in path.resolve().parents:
            raise ValueError(f"Source archive cannot follow symlink/outside-root path: {path.name}")
        # Exact allowlist extensions do not make arbitrary source content safe:
        # maintainers still review edited source before uploading it.
        manifest[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(root).as_posix())
        archive.writestr("source-manifest.json", json.dumps(manifest, indent=2) + "\n")
    return list(manifest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    files = package(Path(__file__).resolve().parents[1], args.output)
    print(f"Created {args.output} with {len(files)} allowlisted source files; no upload performed")
