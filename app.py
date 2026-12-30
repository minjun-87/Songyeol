"""Loopback-only desktop server for Sorigyeol."""
import argparse
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
import threading
import traceback
import webbrowser

from model_store import ROOT, DATA, ready, install
import speech
from worker import Synthesizer

KEY = secrets.token_urlsafe(32)
WEB = ROOT / "web"
ASSETS = {"/": ("index.html", "text/html; charset=utf-8"),
          "/style.css": ("style.css", "text/css"),
          "/SUIT-Variable.woff2": ("SUIT-Variable.woff2", "font/woff2"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          **{f"/EshySiam_0{i}.png": (f"EshySiam_0{i}.png", "image/png") for i in range(1, 7)}}


class Job:
    def __init__(self):
        self.lock = threading.RLock()
        self.status = {"state": "idle"}
        self.stop = threading.Event()
        self.audio = None
        self.engine = Synthesizer()

    def update(self, percent, note):
        if self.stop.is_set():
            raise InterruptedError()
        with self.lock:
            self.status.update(percent=round(percent, 1), message=note)

    def start(self, data):
        with self.lock:
            if self.status["state"] == "running":
                raise ValueError("이미 진행 중인 작업이 있어요.")
            action = data.get("action")
            if action not in ("install", "register", "speak", "delete"):
                raise ValueError("알 수 없는 작업입니다.")
            uid = secrets.token_hex(16)
            self.stop.clear()
            self.status = dict(id=uid, action=action, state="running", percent=0, message="준비 중")
            threading.Thread(target=self.run, args=(action, data), daemon=True).start()
            return {"id": uid}

    def run(self, action, data):
        try:
            detail = {}
            if action == "install":
                install(self.update)
            elif action == "delete":
                speech.voice_path(data["voice"]).unlink(missing_ok=True)
            elif not ready():
                raise ValueError("먼저 한국어 음성 모델을 설치해 주세요.")
            elif action == "register":
                if data.get("consent") is not True:
                    raise ValueError("음성 합성에 대한 사용 권한을 확인해 주세요.")
                clips = data.get('clips', [data.get('pcm')])
                if (not isinstance(clips, list) or not 1 <= len(clips) <= speech.MAX_BATCH or
                        any(not isinstance(x, str) or len(x) > 640000 for x in clips)):
                    raise ValueError('각각 3~10초인 녹음을 최대 12개까지 선택하세요.')
                raw = [base64.b64decode(x, validate=True) for x in clips]
                detail = speech.register(raw, data.get("name"), self.update, data.get("target"))
            elif action == "speak":
                request = (data["voice"], data["text"], float(data["express"]), float(data["gap"]), data.get("example"))
                self.audio = self.engine.run(request, self.update, self.stop)
            with self.lock:
                self.status.update(state="done", percent=100, message="완료", **detail)
        except InterruptedError:
            with self.lock:
                self.status.update(state="cancelled", message="작업을 취소했어요.")
        except Exception as exc:
            if not isinstance(exc, ValueError):
                traceback.print_exc()
            if isinstance(exc, ValueError):
                message = str(exc)
            elif isinstance(exc, (OSError, MemoryError)):
                message = "저장 공간과 사용 가능한 메모리를 확인해 주세요."
            else:
                message = "처리하지 못했어요. 파일과 모델 상태를 확인해 주세요. 자세한 오류는 실행 창에 표시됩니다."
            with self.lock:
                self.status.update(state="error", message=message)


job = Job()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, obj, code=200, mime="application/json; charset=utf-8"):
        if not isinstance(obj, bytes):
            obj = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(obj)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "media-src 'self' blob:; frame-ancestors 'none'; form-action 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(obj)

    def allowed(self):
        host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != host or self.headers.get("Origin", "http://" + host) != "http://" + host:
            return False
        return self.path in ASSETS or secrets.compare_digest(self.headers.get("X-Local-Key", ""), KEY)

    def do_GET(self):
        if not self.allowed():
            return self.reply({}, 403)
        if self.path in ASSETS:
            file, mime = ASSETS[self.path]
            body = (WEB / file).read_bytes()
            if self.path == "/":
                body = body.replace(b"__SESSION__", KEY.encode())
            return self.reply(body, mime=mime)
        if self.path == "/api/state":
            with job.lock:
                status = job.status.copy()
            return self.reply(dict(ready=ready(), voices=speech.profiles(), job=status))
        if self.path == "/api/status":
            with job.lock:
                status = job.status.copy()
            return self.reply(status)
        if self.path == "/api/audio":
            with job.lock:
                if job.status["state"] == "done" and job.status["action"] == "speak":
                    return self.reply(job.audio, mime="audio/wav")
        return self.reply({}, 404)

    def do_POST(self):
        if not self.allowed():
            return self.reply({}, 403)
        if self.path == "/api/cancel":
            job.stop.set()
            return self.reply({})
        if self.path == "/api/quit":
            job.stop.set()
            self.reply({})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if self.path != "/api/run":
            return self.reply({}, 404)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length < 7800000:
                raise ValueError("입력 크기를 확인해 주세요.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("요청 형식을 확인해 주세요.")
            self.reply(job.start(data))
        except ValueError as exc:
            self.reply(dict(error=str(exc)), 400)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", default=0, type=int)
    args = parser.parse_args()
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"소리결이 실행 중입니다. 브라우저에서 {url} 을 열어 주세요.", flush=True)
        print("종료하려면 화면의 종료 버튼을 누르거나 이 창을 닫으세요.", flush=True)
        if not args.no_browser:
            threading.Timer(0.3, webbrowser.open, args=(url,)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            job.stop.set()
            job.engine.close()


if __name__ == "__main__":
    main()
