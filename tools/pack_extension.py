"""Rebuild the self-contained extension with the same UI and engine as the web app."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "dist"
EXT = ROOT / "extension"
ARCHIVE = WEB / "promptshield-extension.zip"

def pack():
    files = [WEB / x for x in ("index.html", "styles.css", "app.js", "engine.js", "workbench.js", "icons.js", "policy.js")]
    files += list((WEB / "assets").glob("*"))
    entries = {p.relative_to(WEB).as_posix(): p for p in files}
    entries.update({p.name:p for p in EXT.iterdir() if p.suffix in {".json",".js",".png"}})
    with ZipFile(ARCHIVE, "w", compression=ZIP_DEFLATED) as out:
        for name, path in sorted(entries.items()):
            info = ZipInfo(name)
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            out.writestr(info, path.read_bytes())
    with ZipFile(ARCHIVE) as z:
        assert not z.testzip() and "manifest.json" in z.namelist()
    print(f"Built {ARCHIVE.name} with {len(entries)} files")

if __name__ == "__main__":
    pack()
