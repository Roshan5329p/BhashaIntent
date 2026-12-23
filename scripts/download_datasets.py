"""Download licensed external datasets for BhashaIntent multilingual training.

Downloads into data/external/ (gitignored):
  - Amazon MASSIVE v1.1 (CC-BY-4.0): hi-IN, te-IN, en-US
  - LingoIITGN IndicTalk (CC-BY-4.0): hindi, telugu
  - Optional: Google Dakshina v1.0 (CC BY-SA 4.0) hi/te transliteration lexicons (--include-dakshina)

Skips and documents:
  - AI4Bharat/indicnlp_catalog (meta-catalog; heterogeneous per-resource licenses)
  - Telugu-English Code-Mixed Medical Task-Oriented Dialog Dataset (S0885230822000729)
    (paywalled / unclear redistribution license + medical domain mismatch)
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
from typing import Any

import httpx
from huggingface_hub import hf_hub_download

REPO_ROOT = Path(__file__).resolve().parent.parent
EXTERNAL_DIR = REPO_ROOT / "data" / "external"

MASSIVE_URL = "https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz"
MASSIVE_LOCALES = ("hi-IN.jsonl", "te-IN.jsonl", "en-US.jsonl")
DAKSHINA_URL = "https://storage.googleapis.com/gresearch/dakshina/dakshina_dataset_v1.0.tar"
DAKSHINA_TARGETS = (
    "hi/lexicons/hi.translit.sampled.train.tsv",
    "te/lexicons/te.translit.sampled.train.tsv",
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _count_lines(path: Path) -> int:
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        return sum(1 for line in fh if line.strip())


def download_massive(out_dir: Path) -> dict[str, Any]:
    massive_dir = out_dir / "massive"
    massive_dir.mkdir(parents=True, exist_ok=True)

    existing = [massive_dir / name for name in MASSIVE_LOCALES]
    if all(p.exists() and p.stat().st_size > 0 for p in existing):
        print("[massive] Already extracted; skipping download.")
    else:
        tar_path = massive_dir / "amazon-massive-dataset-1.1.tar.gz"
        print(f"[massive] Downloading {MASSIVE_URL} ...")
        with httpx.stream("GET", MASSIVE_URL, follow_redirects=True, timeout=180.0) as resp:
            resp.raise_for_status()
            with tar_path.open("wb") as fh:
                for chunk in resp.iter_bytes(chunk_size=1 << 20):
                    fh.write(chunk)

        print("[massive] Extracting hi-IN, te-IN, en-US JSONL files...")
        with tarfile.open(tar_path, "r:gz") as tf:
            for member in tf.getmembers():
                base = Path(member.name).name
                if base in MASSIVE_LOCALES:
                    src = tf.extractfile(member)
                    if src is not None:
                        dest = massive_dir / base
                        with src, dest.open("wb") as out_fh:
                            shutil.copyfileobj(src, out_fh)
        tar_path.unlink(missing_ok=True)

    files_meta = {}
    for name in MASSIVE_LOCALES:
        p = massive_dir / name
        files_meta[name] = {
            "bytes": p.stat().st_size,
            "lines": _count_lines(p),
            "sha256": _sha256_file(p),
        }

    return {
        "name": "Amazon MASSIVE v1.1",
        "source": "https://huggingface.co/datasets/AmazonScience/massive",
        "download_url": MASSIVE_URL,
        "license": "CC-BY-4.0",
        "status": "downloaded",
        "files": files_meta,
    }


def download_indictalk(out_dir: Path) -> dict[str, Any]:
    it_dir = out_dir / "indictalk"
    it_dir.mkdir(parents=True, exist_ok=True)

    targets = {
        "hindi/hindi.jsonl": it_dir / "hindi.jsonl",
        "telugu/telugu.jsonl": it_dir / "telugu.jsonl",
    }
    files_meta = {}
    for repo_path, dest in targets.items():
        if not dest.exists() or dest.stat().st_size == 0:
            print(f"[indictalk] Downloading {repo_path} from LingoIITGN/IndicTalk...")
            cached = hf_hub_download(
                repo_id="LingoIITGN/IndicTalk",
                filename=repo_path,
                repo_type="dataset",
            )
            shutil.copyfile(cached, dest)
        else:
            print(f"[indictalk] {dest.name} already present; skipping.")
        files_meta[dest.name] = {
            "bytes": dest.stat().st_size,
            "lines": _count_lines(dest),
            "sha256": _sha256_file(dest),
        }

    return {
        "name": "LingoIITGN IndicTalk",
        "source": "https://huggingface.co/datasets/LingoIITGN/IndicTalk",
        "license": "CC-BY-4.0",
        "status": "downloaded",
        "files": files_meta,
    }


def download_dakshina_lexicons(out_dir: Path) -> dict[str, Any]:
    dak_dir = out_dir / "dakshina"
    dak_dir.mkdir(parents=True, exist_ok=True)
    needed = {Path(t).name: t for t in DAKSHINA_TARGETS}
    found: set[str] = set()

    if all((dak_dir / name).exists() and (dak_dir / name).stat().st_size > 0 for name in needed):
        print("[dakshina] Lexicons already present; skipping stream.")
    else:
        print(f"[dakshina] Streaming {DAKSHINA_URL} for hi/te transliteration lexicons...")
        with httpx.stream("GET", DAKSHINA_URL, follow_redirects=True, timeout=300.0) as resp:
            resp.raise_for_status()
            with tarfile.open(fileobj=resp.raw, mode="r|") as tf:  # type: ignore[arg-type]
                for member in tf:
                    norm_name = member.name.replace("\\", "/")
                    for fname, suffix in needed.items():
                        if norm_name.endswith(suffix) and fname not in found:
                            src = tf.extractfile(member)
                            if src is not None:
                                with src, (dak_dir / fname).open("wb") as out_fh:
                                    shutil.copyfileobj(src, out_fh)
                                found.add(fname)
                                print(f"[dakshina] Extracted {fname}")
                    if len(found) == len(needed):
                        break

    files_meta = {}
    for fname in needed:
        p = dak_dir / fname
        if p.exists():
            files_meta[fname] = {
                "bytes": p.stat().st_size,
                "lines": _count_lines(p),
                "sha256": _sha256_file(p),
            }

    return {
        "name": "Google Dakshina v1.0 (hi/te sampled translit lexicons)",
        "source": "https://github.com/google-research-datasets/dakshina",
        "download_url": DAKSHINA_URL,
        "license": "CC-BY-SA-4.0",
        "status": "downloaded" if len(files_meta) == len(needed) else "partial",
        "files": files_meta,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Download licensed external datasets for BhashaIntent.")
    parser.add_argument("--out-dir", type=Path, default=EXTERNAL_DIR)
    parser.add_argument(
        "--include-dakshina",
        action="store_true",
        help="Stream Google Dakshina v1.0 hi/te transliteration lexicons (CC-BY-SA-4.0).",
    )
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    datasets_info: list[dict[str, Any]] = []
    datasets_info.append(download_massive(args.out_dir))
    datasets_info.append(download_indictalk(args.out_dir))
    if args.include_dakshina:
        datasets_info.append(download_dakshina_lexicons(args.out_dir))

    skipped = [
        {
            "name": "AI4Bharat/indicnlp_catalog",
            "source": "https://github.com/AI4Bharat/indicnlp_catalog",
            "status": "reference_only",
            "reason": "Meta-catalog indexing third-party datasets with heterogeneous licenses; not bulk-ingested.",
        },
        {
            "name": "Telugu-English Code-Mixed Medical Task-Oriented Dialog Dataset",
            "source": "https://www.sciencedirect.com/science/article/abs/pii/S0885230822000729",
            "status": "skipped",
            "reason": "Distributed via Elsevier/academic publication without standard open redistribution license, and medical doctor-patient domain does not match public utility service intents.",
        },
    ]
    if not args.include_dakshina:
        skipped.append(
            {
                "name": "Google Dakshina v1.0 (CC-BY-SA-4.0)",
                "source": "https://github.com/google-research-datasets/dakshina",
                "status": "optional_not_downloaded",
                "reason": "Not downloaded by default due to ~1.7 GB tarball and CC-BY-SA-4.0 share-alike obligations. Run with --include-dakshina to stream hi/te transliteration lexicons.",
            }
        )

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "datasets": datasets_info,
        "skipped_or_reference": skipped,
    }
    manifest_path = args.out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote provenance manifest to {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
