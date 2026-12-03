"""Explicit raw-count import; control matching is supplied, never guessed."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import tempfile

import numpy as np
from scipy import sparse

from .data import (load_bundle, read_csv, read_json, require_unique, sha256,
                   write_csv, write_json)


def normalized_mean(counts, indices: list[int], target_sum: float, chunk_size: int = 256):
    """Mean of per-cell log1p library-normalized expression, not log of pooled counts."""
    total = np.zeros(counts.shape[1], dtype=np.float64)
    for start in range(0, len(indices), chunk_size):
        block = counts[sorted(indices[start:start + chunk_size]), :]
        if sparse.issparse(block):
            block = block.astype(np.float64).tocsr()
            values = block.data
        else:
            block = np.asarray(block, dtype=np.float64)
            values = block
        if not np.all(np.isfinite(values)) or np.any(values < 0) or np.any(values != np.floor(values)):
            raise ValueError("Selected input must contain finite, nonnegative integer raw counts")
        libraries = np.asarray(block.sum(axis=1)).ravel()
        if not np.all(np.isfinite(libraries)) or np.any(libraries <= 0):
            raise ValueError("Selected zero-library cells require upstream QC")
        if sparse.issparse(block):
            block = sparse.diags(target_sum / libraries) @ block
            block.data = np.log1p(block.data)
            total += np.asarray(block.sum(axis=0)).ravel()
        else:
            total += np.log1p(block * (target_sum / libraries[:, None])).sum(axis=0)
    return total / len(indices)


def prepare_counts(counts, genes: list[str], cell_ids: list[str], *, cells: list[dict],
                   conditions: list[dict], compounds: list[dict], pathways: list[dict],
                   config: dict) -> tuple[dict, list[dict], np.ndarray, dict]:
    """Pure conversion core, shared by NPZ and backed AnnData readers."""
    require_unique(genes, "input genes")
    require_unique(cell_ids, "input cell IDs")
    if counts.shape != (len(cell_ids), len(genes)) or len(genes) < 3:
        raise ValueError("Counts dimensions must match cells and >=3 mapped genes")
    if any(g != g.upper() or not g or any(c.isspace() for c in g) for g in genes):
        raise ValueError("Map unique uppercase gene symbols upstream; aliases are not merged automatically")
    require_unique([r['cell_id'] for r in cells], "selected cell IDs")
    require_unique([r['condition_id'] for r in conditions], "condition IDs")
    lookup = {key: i for i, key in enumerate(cell_ids)}
    condition_map = {r['condition_id']: r for r in conditions}
    manifest = dict(config.get('manifest', {}))
    if manifest.get('evidence_kind') not in {'measured', 'synthetic'}:
        raise ValueError("Config manifest must explicitly declare evidence_kind")
    for field in ('counts_provenance', 'control_matching', 'replicate_definition'):
        if not isinstance(config.get(field), str) or not config[field].strip():
            raise ValueError(f"Config requires documented {field}")
    target = float(config.get('target_sum', 10000))
    minimum = config.get('min_cells_per_profile', 20)
    if not np.isfinite(target) or target <= 0 or type(minimum) is not int or minimum < 1:
        raise ValueError("target_sum must be finite positive; min_cells_per_profile must be a positive integer")
    split_unit = config.get('split_unit', 'compound')
    if split_unit not in {'compound', 'condition'}:
        raise ValueError("split_unit must be compound or condition")
    compound_splits = defaultdict(set)
    for row in conditions:
        compound_splits[row['compound_id']].add(row['split'])
        if not row['control_group'].strip():
            raise ValueError("Every condition needs an explicit control_group")
    if split_unit == 'compound' and any(len(s) > 1 for s in compound_splits.values()):
        raise ValueError("Compound appears in both train and test; this is not a compound split")
    controls, treated = defaultdict(list), defaultdict(list)
    for row in cells:
        if row['cell_id'] not in lookup:
            raise ValueError(f"Selected cell absent from counts: {row['cell_id']}")
        if not all(row[k].strip() for k in ('replicate_id', 'control_group', 'context')):
            raise ValueError("Cells require replicate_id, control_group and context")
        time = float(row['time_h'])
        if not np.isfinite(time) or time <= 0:
            raise ValueError("Cell time_h must be finite positive")
        if row['role'] == 'control':
            if row['condition_id'].strip():
                raise ValueError("Control cells use blank condition_id and explicit control_group")
            controls[(row['control_group'], row['replicate_id'], row['context'], time)].append(row['cell_id'])
        elif row['role'] == 'treated':
            condition = condition_map.get(row['condition_id'])
            if condition is None:
                raise ValueError("Treated cell references an unknown condition")
            if (row['context'], time, row['control_group']) != (
                    condition['context'], float(condition['time_h']), condition['control_group']):
                raise ValueError("Treated cell context/time/control_group differs from its condition")
            treated[(row['condition_id'], row['replicate_id'])].append(row['cell_id'])
        else:
            raise ValueError("Cell role must be control or treated")
    profiles, expression, lineage = [], [], []
    used_controls = set()
    cache = {}
    for condition in conditions:
        cid = condition['condition_id']
        replicates = sorted(rep for cond, rep in treated if cond == cid)
        if not replicates:
            raise ValueError(f"No selected treated cells for {cid}")
        for rep in replicates:
            control_key = (condition['control_group'], rep, condition['context'], float(condition['time_h']))
            if control_key not in controls:
                raise ValueError(f"No matched control for {cid} replicate {rep}; cross-replicate pooling is forbidden")
            used_controls.add(control_key)
            for role, members in [('control', controls[control_key]), ('treated', treated[(cid, rep)])]:
                if len(members) < minimum:
                    raise ValueError(f"{cid}/{rep}/{role}: {len(members)} cells below minimum {minimum}")
                # Positional IDs avoid separator collisions in user-provided labels.
                sid = f"P{len(profiles):07d}"
                profiles.append(dict(sample_id=sid, condition_id=cid, role=role, replicate_id=rep))
                key = tuple(sorted(lookup[x] for x in members))
                if key not in cache:
                    cache[key] = normalized_mean(counts, list(key), target)
                expression.append(cache[key])
                lineage.append(dict(sample_id=sid, condition_id=cid, role=role,
                                    replicate_id=rep, n_cells=len(members), cell_ids=sorted(members)))
    if used_controls != set(controls):
        raise ValueError("Selected controls have no matched treated group; remove them explicitly")
    manifest.update(schema_version=1, expression_space='log1p_library_normalized',
                    preprocessing=f"Per-cell library normalization to {target:g}, log1p, then arithmetic mean "
                    "within supplied condition/role/replicate; no OT pairing or paper micro-pseudobulk replication",
                    split_description=f"Explicit supplied {split_unit} split. " + manifest.get('split_description', ''))
    audit = dict(schema_version=1, target_sum=target, min_cells_per_profile=minimum,
                 split_unit=split_unit, input_cells=len(cell_ids), selected_cells=len(cells),
                 excluded_cells=len(cell_ids) - len(cells), n_genes=len(genes), n_profiles=len(profiles),
                 counts_provenance=config['counts_provenance'], control_matching=config['control_matching'],
                 replicate_definition=config['replicate_definition'], profiles=lineage,
                 unique_control_groups=len(controls), control_profile_uses=sum(p['role'] == 'control' for p in profiles),
                 warnings=['Shared controls are reused, not independent experimental replicates.',
                           'Numeric count checks do not establish raw-count provenance or decoder compatibility.',
                           'A study compound split does not establish novelty to CellGemma training.'])
    return manifest, profiles, np.stack(expression), audit


def import_counts(source: Path, metadata: Path, output: Path, *, layer: str = 'X',
                  gene_column: str | None = None) -> Path:
    """Import a reviewed counts NPZ or H5AD plus explicit CSV mapping tables atomically."""
    if output.exists():
        raise ValueError("Import output already exists; choose a new directory")
    config = read_json(metadata / 'import.json')
    cells = read_csv(metadata / 'cells.csv', {'cell_id', 'condition_id', 'role', 'replicate_id',
                                              'control_group', 'context', 'time_h'})
    conditions = read_csv(metadata / 'conditions.csv', {'condition_id', 'compound_id', 'context',
                                                        'dose_um', 'time_h', 'split', 'control_group'})
    compounds = read_csv(metadata / 'compounds.csv', {'compound_id', 'name', 'smiles',
                                                      'training_exposure', 'exposure_evidence'})
    pathways = read_csv(metadata / 'pathways.csv', {'pathway', 'gene', 'weight'})
    hashes = {'counts_source': sha256(source)}
    hashes.update({name: sha256(metadata / name) for name in
                   ('import.json', 'cells.csv', 'conditions.csv', 'compounds.csv', 'pathways.csv')})
    handle = None
    try:
        if source.suffix == '.npz':
            if layer != 'X' or gene_column is not None:
                raise ValueError("layer/gene-column options apply only to H5AD")
            with np.load(source, allow_pickle=False) as raw:
                genes, ids = raw['genes'].astype(str).tolist(), raw['cell_ids'].astype(str).tolist()
                counts = raw['counts'].copy()
        elif source.suffix == '.h5ad':
            try:
                import anndata
            except ImportError as exc:
                raise ValueError('H5AD import requires the optional data extra: pip install -e ".[data]"') from exc
            handle = anndata.read_h5ad(source, backed='r')
            counts = handle.X if layer == 'X' else handle.layers[layer]
            genes = (handle.var_names if gene_column is None else handle.var[gene_column]).astype(str).tolist()
            ids = handle.obs_names.astype(str).tolist()
        else:
            raise ValueError("Counts input must be .npz or uncompressed .h5ad")
        manifest, profiles, values, audit = prepare_counts(
            counts, genes, ids, cells=cells, conditions=conditions, compounds=compounds,
            pathways=pathways, config=config)
        audit.update(source_hashes=hashes, source_format=source.suffix, layer=layer, gene_column=gene_column)
        # All hash-linked audit data travels with the normal six-file bundle.
        manifest['import_provenance'] = audit
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.counts-import-', dir=output.parent) as scratch:
            staging = Path(scratch) / 'bundle'
            staging.mkdir()
            write_json(staging / 'manifest.json', manifest)
            for name, rows in [('conditions', conditions), ('compounds', compounds),
                               ('profiles', profiles), ('pathways', pathways)]:
                write_csv(staging / f'{name}.csv', rows)
            np.savez_compressed(staging / 'expression.npz', genes=np.asarray(genes),
                                sample_ids=np.asarray([p['sample_id'] for p in profiles]), expression=values)
            load_bundle(staging)
            # Rename on the same filesystem; incomplete/invalid bundles are never promoted.
            staging.rename(output)
    finally:
        if handle is not None:
            handle.file.close()
    return output
