"""Prepare a standalone private Kaggle notebook from an explicit source allowlist."""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
from pathlib import Path
from textwrap import dedent
import zipfile

import nbformat


def prepare(output: Path) -> Path:
    root = Path(__file__).resolve().parents[1]
    notebook = nbformat.read(root / "notebooks/cellgemma_stresstest_kaggle.ipynb", as_version=4)
    files = sorted((root / "src/cellgemma_stresstest").glob("*.py"))
    files += [root / "pyproject.toml", root / "README.md", root / "LICENSE"]
    files += sorted((root / "docs").glob("*.md"))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            if path.is_symlink() or root not in path.resolve().parents:
                raise ValueError("Embedded source must stay within the project")
            info = zipfile.ZipInfo(path.relative_to(root).as_posix(), date_time=(2026, 12, 3, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())
    payload = buffer.getvalue()
    encoded = base64.b64encode(payload).decode("ascii")
    digest = hashlib.sha256(payload).hexdigest()
    bootstrap = dedent('''
        # Embedded project source only. No credentials, weights, or study data.
        import base64
        import hashlib
        import io
        import zipfile

        _source_archive = base64.b64decode(EMBEDDED_SOURCE)
        if hashlib.sha256(_source_archive).hexdigest() != EMBEDDED_SHA256:
            raise ValueError('Embedded source checksum mismatch')
        PROJECT_ROOT.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(_source_archive)) as _archive:
            _root = PROJECT_ROOT.resolve()
            for _name in _archive.namelist():
                _target = (_root / _name).resolve()
                if _root not in _target.parents:
                    raise ValueError('Unsafe embedded archive path')
            _archive.extractall(_root)
        print('Embedded project source verified and extracted.')
        del _source_archive
    ''').strip()
    bootstrap = bootstrap.replace("EMBEDDED_SOURCE", repr(encoded)).replace("EMBEDDED_SHA256", repr(digest))
    index = next(i for i, cell in enumerate(notebook.cells) if "parameters" in cell.metadata.get("tags", []))
    notebook.cells.insert(index + 1, nbformat.v4.new_code_cell(bootstrap))
    notebook.cells[0].source += (
        "\n\n**Standalone Kaggle edition:** package source is embedded with a SHA-256 check. "
        "No code dataset attachment is required for the default CPU synthetic check. "
        "Real BF16 mode still requires compatible hardware and a measured study bundle."
    )
    for cell in notebook.cells:
        if cell.cell_type == "markdown":
            cell.source = cell.source.replace("Attach the allowlisted project archive and your study bundle.",
                                              "Project source is embedded. Attach your study bundle for real BF16 mode.")
        else:
            cell.outputs = []
            cell.execution_count = None
            compile(cell.source, "standalone-notebook-cell", "exec")
    notebook.metadata["cellgemma_stresstest"] = {
        "source_archive_sha256": digest, "n_embedded_files": len(files),
        "default_mode": "cpu-synthetic-software-check", "contains_credentials": False,
    }
    nbformat.validate(notebook)
    output.mkdir(parents=True, exist_ok=False)
    path = output / "cellgemma_stresstest.ipynb"
    nbformat.write(notebook, path)
    print(f"Prepared {path}; {len(files)} source files embedded; default mode is CPU synthetic")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    prepare(parser.parse_args().output)
