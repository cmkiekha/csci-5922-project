"""Restore P37's P35 reference from saved tensors; never fit a model.

The changed tensors are replacement parameter values, not arithmetic differences.
The released MOTIF checkpoint supplies unchanged parameters. The saved final
scorer files include both trained parameters and feature-normalization constants.
Requires the project's pinned PyTorch environment and installed MOTIF checkout.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True,
                        help="New, empty P35 reference cache; no existing files are overwritten.")
    args = parser.parse_args()
    pilot = Path(__file__).resolve().parents[1]
    weights = pilot / "reference_weights"
    expected = json.loads((pilot / "provenance/P35_original_archive_SHA256.json").read_text())
    paths = [weights / name for s in (11, 17, 31)
             for name in (f"outer0_motif_changed_{s}.pt", f"scorer_{s}.pt")]
    for path in paths:
        if sha256(path) != expected[f"checkpoints/{path.name}"]:
            raise ValueError(f"Checkpoint hash mismatch: {path.name}")
    cache = args.cache.resolve()
    if cache.exists() and any(cache.iterdir()):
        raise ValueError("Use a new, empty cache to preserve existing experimental files.")
    sys.path.insert(0, str(args.package.resolve()))
    import torch
    from pathway_completion import backbone as B, config as C
    if C.CHECKPOINTS["motif"][1] != "0f2e4f7d21e01dc7c54d10b0db1a5de55c467a76f4ea2708f3ce6556a7654f8c":
        raise ValueError("The configured released MOTIF checkpoint differs from P35/P37.")
    # B.Ranker checks the actual released checkpoint's SHA-256 before loading it.
    restored = {}
    for seed in (11, 17, 31):
        model = B.Ranker("motif", seed)
        full = model.state_dict()
        changed = torch.load(weights / f"outer0_motif_changed_{seed}.pt",
                             map_location="cpu", weights_only=True)
        trainable = {name for name, parameter in model.named_parameters() if parameter.requires_grad}
        if not set(changed).issubset(trainable):
            raise ValueError("Unexpected changed parameters outside the fine-tuned layers/head.")
        for name, tensor in changed.items():
            if name not in full or tensor.shape != full[name].shape or tensor.dtype != full[name].dtype:
                raise ValueError(f"Incompatible parameter: {name}")
            full[name] = tensor
        model.load_state_dict(full, strict=True)
        restored[seed] = model.state_dict()
    cache.mkdir(parents=True, exist_ok=True)
    for seed, state in restored.items():
        torch.save(state, cache / f"net_0_{seed}.pt")
        shutil.copyfile(weights / f"scorer_{seed}.pt", cache / f"scorer_{seed}.pt")
    record = {
        "purpose": "Restore saved P35 reconstructed reference used by P37; no fitting",
        "source_sha256": {p.name: sha256(p) for p in paths},
        "released_motif_sha256": C.CHECKPOINTS["motif"][1],
        "torch_version": str(torch.__version__),
        "outputs_sha256": {p.name: sha256(p) for p in sorted(cache.glob("*.pt"))},
        "note": "Serialized file hashes can differ after restoration; parameter values define the model."
    }
    (cache / "restored_reference.json").write_text(json.dumps(record, indent=2) + "\n")
    print(f"Restored three backbone states and three complete scorer files into {cache}")
    print("No model was trained. Reproduce saved query scores/rankings before new research use.")


if __name__ == "__main__":
    main()
