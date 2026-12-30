"""Run the CPU model in a persistent process. ONNX startup can hold the Python GIL."""
import multiprocessing
import threading
import traceback

import speech


def _listen(pipe):
    def progress(percent, note):
        pipe.send(("progress", (percent, note)))

    while True:
        try:
            request = pipe.recv()
        except EOFError:
            break
        try:
            wav = speech.synthesize(*request[:4], progress, *request[4:])
            pipe.send(("audio", wav))
            del wav
        except ValueError as exc:
            pipe.send(("error", str(exc)))
        except Exception:
            traceback.print_exc()
            pipe.send(("error", "음성 합성에 실패했어요. 메모리와 모델 상태를 확인해 주세요."))


class Synthesizer:
    """The Job object serializes calls. Reuse loaded models for subsequent requests."""
    def __init__(self):
        self.process = None
        self.pipe = None
        self.lock = threading.Lock()

    def close(self):
        with self.lock:
            if self.process:
                self.pipe.close()
                if self.process.is_alive():
                    self.process.terminate()
                self.process.join(timeout=3)
                self.process = self.pipe = None

    def _connect(self):
        with self.lock:
            if self.process is None:
                ctx = multiprocessing.get_context("spawn")
                parent, child = ctx.Pipe()
                process = ctx.Process(target=_listen, args=(child,), daemon=True)
                process.start()
                child.close()
                self.process, self.pipe = process, parent
            return self.pipe

    def run(self, request, update, stop):
        try:
            pipe = self._connect()
            pipe.send(request)
            while not stop.is_set():
                if not pipe.poll(0.15):
                    continue
                kind, payload = pipe.recv()
                if kind == "progress":
                    update(*payload)
                elif kind == "audio":
                    return payload
                else:
                    raise ValueError(payload)
            raise InterruptedError()
        except InterruptedError:
            self.close()
            raise
        except (OSError, EOFError) as exc:
            self.close()
            raise ValueError("합성 엔진이 종료됐어요. 메모리를 확보한 후 다시 시도해 주세요.") from exc
