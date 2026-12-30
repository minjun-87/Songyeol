"""Build the Windows x64 portable application on any OS with Python >= 3.11."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
FILES = json.loads((ROOT / "windows-lock.json").read_text())
APP = ["app.py", "worker.py", "speech.py", "model_store.py", "models.json", "tokenizer.json",
       "README.md", "Start.cmd", "QUICKSTART.txt", "requirements.txt", "LICENSE-Chatterbox.txt",
       "LICENSE-Tokenizers.txt", "LICENSE-SUIT.txt", "web/index.html", "web/style.css",
       "web/app.js", "web/SUIT-Variable.woff2", *[f"web/EshySiam_0{i}.png" for i in range(1, 7)]]


def get_archive(cache, name, digest):
    path = cache / name
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        url = "https://www.python.org/ftp/python/3.13.9/python-3.13.9-embed-amd64.zip"
        if name.endswith(".whl"):
            pkg, version, _ = path.name.split("-", 2)
            with urlopen(f"https://pypi.org/pypi/{pkg}/{version}/json", timeout=45) as response:
                release = json.load(response)
            url = next(item["url"] for item in release["urls"] if item["filename"] == path.name)
        with urlopen(url, timeout=120) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError("Unexpected download hash for " + name)
        path.write_bytes(data)
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise RuntimeError("Cache hash mismatch for " + name)
    return path


def build(cache, output):
    with tempfile.TemporaryDirectory() as temp:
        runtime = Path(temp) / "runtime"
        for name, digest in FILES.items():
            with ZipFile(get_archive(cache, name, digest)) as archive:
                archive.extractall(runtime)
        (runtime / "python313._pth").write_bytes(b"python313.zip\r\n.\r\n..\r\nimport site\r\n")
        output.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=6) as out:
            for name in APP:
                out.write(ROOT / name, "Sorigyeol-1.1.0/" + name)
            for f in sorted(runtime.rglob("*")):
                if f.is_file():
                    out.write(f, "Sorigyeol-1.1.0/runtime/" + f.relative_to(runtime).as_posix())
    print(output, output.stat().st_size)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cache", type=Path, default=ROOT / "build")
    p.add_argument("--output", type=Path, default=ROOT / "dist/Sorigyeol-1.1.0-Windows-x64.zip")
    opts = p.parse_args()
    build(opts.cache, opts.output)
