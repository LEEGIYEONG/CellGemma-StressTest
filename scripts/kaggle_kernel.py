"""Authenticate in-process and push/check the prepared private Kaggle kernel.

Credentials are never copied into the kernel folder, metadata, or logs.
The provided credential file is consumed only for authenticated API operations.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
from pathlib import Path
import sys


def extract_token(text: str) -> str:
    """Extract data only; never execute surrounding examples or shell commands."""
    tokens = set(re.findall(r"\bKGAT_[A-Za-z0-9_-]+\b", text))
    if len(tokens) != 1:
        raise ValueError("Credential file must contain exactly one distinct Kaggle access token")
    return tokens.pop()


def redact_error(text: str) -> str:
    return re.sub(r"KGAT_[A-Za-z0-9_-]+", "[REDACTED]", text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["authenticate", "push", "status", "output", "pull", "info", "quota"])
    parser.add_argument("--credentials", type=Path, required=True)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--slug", default="cellgemma-stresstest-bf16-companion")
    parser.add_argument("--title", default="CellGemma StressTest BF16 Companion")
    parser.add_argument("--gpu", action="store_true")
    parser.add_argument("--internet", action="store_true")
    parser.add_argument("--run-timeout", type=int, default=1200,
                        help="Kaggle execution time limit in seconds, not an HTTP timeout")
    parser.add_argument("--version", type=int, help="Pin read operations to one Kaggle execution version")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    runtime = root / "runs/kaggle-runtime"
    if runtime.is_dir():
        sys.path.insert(0, str(runtime))
    credential_text = args.credentials.read_text(encoding="utf-8-sig")
    raw = extract_token(credential_text)
    del credential_text
    config = root / "runs/kaggle-config"
    config.mkdir(parents=True, exist_ok=True)
    os.environ["KAGGLE_API_TOKEN"] = raw
    os.environ["KAGGLE_CONFIG_DIR"] = str(config)
    # Keep library auth help/debug output away from logs; report only safe errors.
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from kaggle import api
            if not getattr(api, "_authenticated", False):
                api.authenticate()
        owner = api.get_config_value("username")
        if not owner:
            raise ValueError("Authentication did not resolve an account username")
        args.folder.mkdir(parents=True, exist_ok=True)
        auth_path = args.folder / "account.json"
        auth_path.write_text(json.dumps({"username": owner}, indent=2) + "\n", encoding="utf-8")
        if args.action == "authenticate":
            print(json.dumps({"authenticated": True, "username": owner}))
            return
        metadata_path = args.folder / "kernel-metadata.json"
        if args.version is not None and (args.version < 1 or args.action in {'push','authenticate'}):
            raise ValueError('--version is a positive version for read operations only')
        def requested_ref(metadata):
            owner_slug,kernel_slug,_=api.parse_kernel_string(metadata['id'])
            return f'{owner_slug}/{kernel_slug}/{args.version}' if args.version is not None else metadata['id']
        if args.action == "push":
            receipt_path = args.folder / "push-receipt.json"
            if receipt_path.exists():
                raise ValueError("Push receipt already exists; inspect status instead of pushing a duplicate version")
            notebook_path = args.folder / "cellgemma_stresstest.ipynb"
            notebook_text = notebook_path.read_text(encoding="utf-8")
            if raw in notebook_text:
                raise ValueError("Credential detected in notebook; refusing upload")
            if not re.fullmatch(r"[a-z0-9-]+", args.slug):
                raise ValueError("Kernel slug must contain lowercase letters, digits and hyphens")
            metadata = {"id": f"{owner}/{args.slug}",
                        "title": args.title, "code_file": notebook_path.name,
                        "language": "python", "kernel_type": "notebook", "is_private": True,
                        "enable_gpu": args.gpu, "enable_tpu": False, "enable_internet": args.internet,
                        "dataset_sources": [], "competition_sources": [], "kernel_sources": []}
            metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
            # A push runs the selected notebook. GPU/Internet changes are explicit flags.
            if not 60 <= args.run_timeout <= 43200:
                raise ValueError('Execution timeout must be between60 and43200 seconds')
            response = api.kernels_push(str(args.folder), timeout=str(args.run_timeout))
            result = {"ref": metadata["id"], "url": getattr(response, "url", None),
                      "version_number": getattr(response, "version_number", None),
                      "error": getattr(response, "error", None), "is_private": True,
                      "enable_gpu": args.gpu, "enable_internet": args.internet,
                      "execution_timeout_seconds":args.run_timeout}
            receipt_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(result))
        elif args.action == "quota":
            from kagglesdk.kernels.types.kernels_api_service import ApiGetAcceleratorQuotaStatisticsRequest
            with api.build_kaggle_client() as client:
                response=client.kernels.kernels_api_client.get_accelerator_quota_statistics(ApiGetAcceleratorQuotaStatisticsRequest())
            q=response.gpu_quota
            hours=lambda value:value.total_seconds()/3600 if value is not None else None
            result=dict(gpu_hours_total=hours(q.total_time_allowed),gpu_hours_used=hours(q.time_used),
                        gpu_hours_reserved=hours(q.time_reserved),refresh_time=str(response.quota_refresh_time))
            (args.folder/'quota.json').write_text(json.dumps(result,indent=2)+'\n')
            print(json.dumps(result))
        elif args.action == "info":
            from kagglesdk.kernels.types.kernels_api_service import ApiGetKernelRequest
            import hashlib
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            owner_slug, kernel_slug, parsed_version = api.parse_kernel_string(requested_ref(metadata))
            request = ApiGetKernelRequest()
            request.user_name, request.kernel_slug = owner_slug, kernel_slug
            if parsed_version:request.version_label=api._kernel_version_label(parsed_version)
            with api.build_kaggle_client() as client:
                response = client.kernels.kernels_api_client.get_kernel(request)
            server = response.metadata
            source = response.blob.source
            def code_hashes(notebook):
                return [hashlib.sha256((''.join(c['source']) if isinstance(c['source'],list) else c['source']).encode()).hexdigest()
                        for c in notebook['cells'] if c['cell_type']=='code']
            remote = json.loads(source)
            local = json.loads((args.folder/'cellgemma_stresstest.ipynb').read_text(encoding='utf-8'))
            destination = args.folder/'remote-source'
            destination.mkdir(exist_ok=True)
            (destination/'latest.ipynb').write_text(source,encoding='utf-8')
            result = dict(ref=server.ref,requested_version=args.version,current_version_number=server.current_version_number,
                          last_run_time=str(server.last_run_time),machine_shape=server.machine_shape,
                          is_private=server.is_private,executable_cells_identical=code_hashes(remote)==code_hashes(local),
                          remote_code_cell_sha256=code_hashes(remote))
            (args.folder/'remote-info.json').write_text(json.dumps(result,indent=2)+'\n')
            print(json.dumps(result))
        elif args.action == "status":
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            response = api.kernels_status(requested_ref(metadata))
            status = getattr(response, "status", None)
            result = {"ref": requested_ref(metadata), "status": str(status),
                      "failure_message": getattr(response, "failure_message", None)}
            (args.folder / "status.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(result))
        elif args.action == "pull":
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            destination = args.folder / "remote-source"
            api.kernels_pull(requested_ref(metadata), path=str(destination), metadata=True, quiet=True)
            print(json.dumps({"pulled_to": str(destination),
                              "files": [p.name for p in destination.iterdir() if p.is_file()]}))
        else:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            destination = args.folder / "downloaded-output"
            page_token = None
            visited = set()
            while True:
                _, next_token = api.kernels_output(
                    requested_ref(metadata), path=str(destination), force=False, quiet=True,
                    file_pattern=r"((summary|bf16_probe|input_provenance|loaded_model|generation|duplicate_audit|runtime|plan|completion|diagnostics)\.json|trajectories\.jsonl|prefix-\d+\.(npz|json)|responses\.jsonl|response\.txt|predictions(\.metadata\.json|\.npz)|official_prediction\.npz|report\.(html|md)|artifacts\.zip|\.log)$",
                    page_token=page_token, page_size=100)
                if not next_token:
                    break
                if next_token in visited:
                    raise ValueError("Repeated output pagination token; stopped to avoid a loop")
                visited.add(next_token)
                page_token = next_token
            print(json.dumps({"downloaded_to": str(destination),
                              "files": [p.relative_to(destination).as_posix() for p in destination.rglob("*") if p.is_file()]}))
    except Exception as exc:
        message = redact_error(str(exc).replace(raw, "[REDACTED]"))
        response = getattr(exc, "response", None)
        if response is not None:
            # API errors often hide the actionable validation message in JSON.
            # Never include request headers, credentials, or arbitrary response HTML.
            try:
                body = response.json()
                details = {k:body[k] for k in ('message','error','errors','detail') if k in body}
                message += ' ' + redact_error(json.dumps(details).replace(raw, '[REDACTED]'))[:1500]
            except (ValueError, TypeError):
                pass
        print(json.dumps({"error_type": type(exc).__name__, "message": message[:1500]}), file=sys.stderr)
        raise SystemExit(1)
    finally:
        os.environ.pop("KAGGLE_API_TOKEN", None)


if __name__ == "__main__":
    main()
