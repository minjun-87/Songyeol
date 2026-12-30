"""Download pinned ONNX files. No voice data or user-provided URLs leave this PC."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("SORIGYEOL_HOME") or
            Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share") / "Sorigyeol")
MODELS = DATA / "models"
VOICES = DATA / "voices"
MANIFEST = json.loads((ROOT / "models.json").read_text(encoding="utf-8"))
FILES = MANIFEST["files"]
TOTAL = sum(size for size, _ in FILES.values())
BASE = "https://huggingface.co/onnx-community/chatterbox-multilingual-ONNX/resolve/"
URL = BASE + MANIFEST["revision"] + "/onnx/"


def ready():
    return all((MODELS / k).is_file() and (MODELS / k).stat().st_size == size
               for k, (size, _) in FILES.items())


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def transfer(name, part, size, update):
    offset = part.stat().st_size if part.is_file() else 0
    if offset == size:
        return
    headers = {"Accept-Encoding": "identity", "User-Agent": "Sorigyeol/1.1.0"}
    if 0 < offset < size:
        headers["Range"] = f"bytes={offset}-"
    req = urllib.request.Request(URL + name, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        if r.status == 200:
            offset = 0
        elif r.status != 206 or not r.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
            raise OSError("다운로드를 이어 받을 수 없습니다.")
        with part.open("ab" if offset else "wb") as f:
            while block := r.read(256 * 1024):
                if offset + len(block) > size:
                    raise OSError("파일 크기가 일치하지 않습니다.")
                f.write(block)
                offset += len(block)
                update(offset)
    if offset != size:
        raise OSError("다운로드가 중간에 끊겼습니다.")


def install(progress):
    MODELS.mkdir(exist_ok=True, parents=True)
    pending = sum(size for name, (size, _) in FILES.items() if not (MODELS / name).is_file())
    if shutil.disk_usage(MODELS).free < pending + 100_000_000:
        raise ValueError("모델을 설치할 드라이브에 여유 공간을 2GB 이상 확보해 주세요.")
    done = 0

    def report(n):
        pct = (done + n) * 100 / TOTAL
        progress(pct, f"모델 다운로드 중  ·  {(done + n) / 1e6:,.0f} / {TOTAL / 1e6:,.0f} MB")

    for name, (size, checksum) in FILES.items():
        path = MODELS / name
        if path.is_file() and path.stat().st_size == size and digest(path) == checksum:
            done += size
            report(0)
            continue
        if path.is_file():
            path.unlink()
        part = MODELS / (name + ".part")
        for retry in range(3):
            try:
                transfer(name, part, size, report)
                progress((done + size) * 100 / TOTAL, "내려받은 모델 확인 중")
                if digest(part) != checksum:
                    part.unlink()
                    raise OSError("손상된 파일입니다.")
                os.replace(part, path)
                break
            except InterruptedError:
                raise
            except (OSError, http.client.HTTPException) as e:
                if retry == 2:
                    raise ValueError("모델 다운로드 실패. 인터넷 연결 및 디스크 공간을 확인한 뒤 다시 시도하세요. "
                                     "이전에 받은 정상 파일은 재사용합니다.") from e
                progress(100 * done / TOTAL, "다운로드를 다시 시도하는 중")
                time.sleep(retry + 1)
        done += size
