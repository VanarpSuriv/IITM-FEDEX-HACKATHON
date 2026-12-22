"""Package the checked-in fixtures without copying any user's incident data."""

from pathlib import Path
import zipfile

root = Path(__file__).resolve().parents[1]
folder = root / "artifacts" / "bundles"
folder.mkdir(parents=True, exist_ok=True)
for sample in sorted((root / "data" / "demo-incidents").iterdir()):
    with zipfile.ZipFile(
        folder / (sample.name + ".zip"), "w", zipfile.ZIP_DEFLATED
    ) as archive:
        for source in sorted(sample.rglob("*")):
            if source.is_file() and not source.is_symlink():
                archive.write(source, source.relative_to(sample))
