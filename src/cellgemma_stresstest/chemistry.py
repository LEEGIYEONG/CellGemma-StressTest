"""Optional structural stratification against evaluation-study TRAIN compounds."""

from __future__ import annotations


def structural_annotations(compounds: dict, reference_ids: set[str]) -> dict[str, dict]:
    try:
        from rdkit import Chem, DataStructs
        from rdkit.Chem import rdFingerprintGenerator
        from rdkit.Chem.Scaffolds import MurckoScaffold
    except ImportError as exc:
        raise ValueError("Chemical analysis requires the chemistry extra (RDKit), or --skip-chemistry") from exc

    generator = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048, includeChirality=True)
    fingerprints, scaffolds = {}, {}
    for key, row in compounds.items():
        mol = Chem.MolFromSmiles(row["smiles"])
        if mol is None:
            raise ValueError(f"Invalid SMILES for compound {key}")
        fingerprints[key] = generator.GetFingerprint(mol)
        scaffolds[key] = MurckoScaffold.MurckoScaffoldSmiles(mol=mol, includeChirality=True)
    reference_scaffolds = {scaffolds[key] for key in reference_ids if scaffolds[key]}
    results = {}
    for key in compounds:
        ranked = sorted(((float(DataStructs.TanimotoSimilarity(fingerprints[key], fingerprints[ref])), ref)
                         for ref in reference_ids), key=lambda pair: (-pair[0], pair[1]))
        similarity, nearest = ranked[0]
        results[key] = {
            "max_tanimoto_study_train": similarity,
            "nearest_study_train_compound": nearest,
            "similarity_bin": "low_lt_0.3" if similarity < 0.3 else (
                "medium_0.3_to_0.6" if similarity < 0.6 else "high_ge_0.6"),
            "murcko_scaffold": scaffolds[key],
            "scaffold_status": ("acyclic_no_scaffold" if not scaffolds[key] else (
                "present_in_study_train" if scaffolds[key] in reference_scaffolds
                else "absent_from_study_train")),
        }
    return results
