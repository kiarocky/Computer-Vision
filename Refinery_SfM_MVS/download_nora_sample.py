"""Download a small set of NORA source panoramas directly from its Zenodo ZIP."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import requests
from remotezip import RemoteZip


RECORD_URL = "https://zenodo.org/api/records/15269127"
SELECTED = [295, 296, 297, 298, 299, 300]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    root = Path(__file__).resolve().parent
    output = root / "source_panoramas"
    output.mkdir(exist_ok=True)
    record = requests.get(RECORD_URL, timeout=60)
    record.raise_for_status()
    meta = record.json()
    matches = [f for f in meta["files"] if f["key"] == "panoramic_images.zip"]
    if not matches:
        raise RuntimeError("The Zenodo record no longer lists panoramic_images.zip.")
    zip_url = matches[0]["links"]["self"]
    rows = []
    with RemoteZip(zip_url) as archive:
        for scan in SELECTED:
            name = f"FARO_Scan_{scan}.png"
            member = f"panoramic_images/{name}"
            dest = output / name
            if not dest.exists():
                with archive.open(member) as src, dest.open("wb") as dst:
                    total = 0
                    for chunk in iter(lambda: src.read(4 * 1024 * 1024), b""):
                        dst.write(chunk)
                        total += len(chunk)
                        if total % (32 * 1024 * 1024) < len(chunk):
                            print(f"Downloading {name}: {total / 1e6:.0f} MB", flush=True)
            rows.append({"file": name, "source_archive_member": member,
                         "bytes": dest.stat().st_size, "sha256": sha256(dest)})
            print(f"Ready: {name} ({dest.stat().st_size / 1e6:.1f} MB)", flush=True)
    manifest = {"dataset": "NORA", "doi": "10.5281/zenodo.15269127",
                "license": "CC BY 4.0", "record_url": "https://zenodo.org/records/15269127",
                "archive": "panoramic_images.zip", "selected_scans": rows}
    (root / "source_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote {root / 'source_manifest.json'}")


if __name__ == "__main__":
    main()
