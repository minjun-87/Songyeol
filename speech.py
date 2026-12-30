"""Korean reference-based TTS with Chatterbox Multilingual ONNX (CPU)."""
from functools import lru_cache
import hashlib
import io
import os
import re
import secrets
import unicodedata
import wave

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from model_store import ROOT, MODELS, VOICES

RATE = 24000
START, STOP = 6561, 6562
MAX_CHARS = 240
TOKENIZER = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
KEYS = [f"past_key_values.{n}.{kind}" for n in range(30) for kind in ("key", "value")]


@lru_cache(maxsize=4)
def session(name):
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = min(6, max(1, (os.cpu_count() or 4) // 2))
    opts.inter_op_num_threads = 1
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    opts.log_severity_level = 3
    return ort.InferenceSession(str(MODELS / (name + ".onnx")), opts, providers=["CPUExecutionProvider"])


def voice_path(uid):
    if not isinstance(uid, str) or not re.fullmatch("[0-9a-f]{32}", uid):
        raise ValueError("목소리를 선택해 주세요.")
    return VOICES / (uid + ".npz")


MAX_BATCH = 12
MAX_SAMPLES = 32
FIELDS = ('cond', 'prompt', 'speaker', 'features')


def _durations(data):
    if 'durations' in data:
        return data['durations'].tolist()
    return [float(data['seconds'])]


def profiles():
    result = []
    for f in VOICES.glob("*.npz"):
        try:
            if f != voice_path(f.stem):
                continue
            with np.load(f, allow_pickle=False) as data:
                durations = _durations(data)
                result.append(dict(id=f.stem, name=str(data["name"]), seconds=sum(durations),
                                   durations=durations, anchor=int(data.get('anchor', 0)),
                                   modified=f.stat().st_mtime))
        except (ValueError, KeyError, OSError):
            continue
    return sorted(result, key=lambda v: -v["modified"])


def extract(raw):
    if not 3 * RATE * 2 <= len(raw) <= 10 * RATE * 2 or len(raw) % 2:
        raise ValueError("3~10초 길이의 녹음을 선택해 주세요.")
    x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    x -= x.mean()
    peak = np.max(np.abs(x))
    if peak < 0.005:
        raise ValueError("소리가 너무 작아요. 목소리가 뚜렷한 구간을 선택해 주세요.")
    x *= 0.9 / peak
    frames = x[:len(x) // 480 * 480].reshape(-1, 480)
    active = np.flatnonzero(np.mean(frames ** 2, axis=1) > 0.0002)
    if len(active) < 55:
        raise ValueError("말소리가 너무 짧아요. 침묵이 적은 다른 구간을 선택해 주세요.")
    values = session("speech_encoder").run(None, {"audio_values": x[None, :]})
    if not all(np.isfinite(t).all() for t in values):
        raise ValueError("특징을 추출할 수 없어요. 다른 녹음을 사용해 주세요.")
    return dict(zip(FIELDS, values, strict=True))


def fit_speaker(records):
    """Learn one robust prototype; never average time-aligned/acoustic prompt arrays."""
    vectors = [r["speaker"] for r in records]
    if len(vectors) == 1:
        return vectors[0], 0
    x = np.stack(vectors).reshape(len(records), -1).astype(np.float64)
    norms = np.linalg.norm(x, axis=1)
    if not np.all(np.isfinite(norms)) or np.min(norms) < 1e-8:
        raise ValueError('음색 특징이 불완전합니다. 다른 녹음을 골라 주세요.')
    unit = x / norms[:, None]
    # Iteratively reweighted least squares minimizes sum sqrt(||u_i - p||² + 0.1²).
    p = unit.mean(axis=0)
    for _ in range(40):
        weights = 1 / np.sqrt(((unit - p) ** 2).sum(axis=1) + 0.01)
        new = np.average(unit, axis=0, weights=weights)
        if np.linalg.norm(new - p) < 1e-7:
            p = new
            break
        p = new
    if np.linalg.norm(p) < 1e-6:
        raise ValueError('목소리 특징이 너무 달라요. 같은 사람의 녹음을 선택하세요.')
    p /= np.linalg.norm(p)
    score = unit @ p
    anchor = int(np.flatnonzero(score >= score.max() - 1e-7)[0])
    fitted = p * np.median(norms)
    return fitted.reshape(vectors[0].shape).astype(vectors[0].dtype), anchor


def _record(data, i):
    prefix = f'r{i}_' if 'durations' in data else ''
    return {key: data[prefix + key] for key in FIELDS}


def register(clips, name, progress, target=None):
    if not isinstance(clips, list) or not 1 <= len(clips) <= MAX_BATCH:
        raise ValueError('한 번에 녹음 1~12개를 선택해 주세요.')
    durations, records, hashes = [], [], []
    uid = secrets.token_hex(16) if target is None else target
    path = voice_path(uid)
    if target is not None:
        if not path.is_file():
            raise ValueError('추가할 목소리를 찾을 수 없어요. 새로 고쳐 주세요.')
        with np.load(path, allow_pickle=False) as data:
            name = str(data['name'])
            durations = _durations(data)
            records = [_record(data, i) for i in range(len(durations))]
            hashes = data['hashes'].tolist() if 'hashes' in data else ['']
    else:
        name = name.strip() if isinstance(name, str) else ''
        if not 1 <= len(name) <= 32 or not name.isprintable():
            raise ValueError("목소리 이름을 1~32자로 입력해 주세요.")
        if any(p["name"] == name for p in profiles()):
            raise ValueError("이미 있는 이름이에요. ‘기존 목소리에 추가’를 선택하세요.")
    before = len(records)
    for i, raw in enumerate(clips, 1):
        progress(2 + 90 * (i - 1) / len(clips), f'녹음 {i} / {len(clips)} · 음색과 발화 특징 추출 중')
        digest = hashlib.sha256(raw).hexdigest()
        if digest in hashes:
            continue
        try:
            item = extract(raw)
        except ValueError as exc:
            raise ValueError(f'{i}번 녹음 · {exc}') from exc
        # v1.0 has no source hashes. Compare encoded features for legacy copies.
        if any(not hashes[j] and all(np.array_equal(item[k], old[k]) for k in FIELDS)
               for j, old in enumerate(records)):
            continue
        if len(records) >= MAX_SAMPLES:
            raise ValueError('목소리당 최대 32개입니다. 녹음 수를 줄이거나 새 목소리로 저장하세요.')
        records.append(item)
        durations.append(len(raw) / RATE / 2)
        hashes.append(digest)
    added = len(records) - before
    if not added:
        raise ValueError('모두 등록된 구간이에요. 다른 파일이나 구간을 선택해 주세요.')
    progress(93, '녹음별 음색을 비교하고 공통 특징을 계산하는 중')
    speaker, anchor = fit_speaker(records)
    # Base keys remain readable by 1.0. Keep all reference tensors for lossless re-fitting.
    payload = dict(records[anchor], speaker=speaker, name=name, seconds=sum(durations),
                   durations=durations, hashes=hashes, anchor=anchor, version=2)
    for i, r in enumerate(records):
        payload.update({f'r{i}_{k}': v for k, v in r.items()})
    VOICES.mkdir(mode=0o700, exist_ok=True, parents=True)
    temp = path.with_suffix('.' + secrets.token_hex(8) + '.part')
    try:
        with temp.open('xb') as f:
            np.savez(f, **payload)
            f.flush()
            os.fsync(f.fileno())
        progress(99, '목소리 저장 중')
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return dict(voice=uid, added=added, skipped=len(clips)-added, count=len(records))


def analyze(raw, name, progress):
    return register([raw], name, progress)['voice']


def reference(path, example):
    with np.load(path, allow_pickle=False) as data:
        if example is None:
            return tuple(data[k] for k in FIELDS)
        if type(example) is not int or not 0 <= example < len(_durations(data)):
            raise ValueError('녹음 번호를 다시 선택하세요.')
        return tuple(_record(data, example).values())


def split_text(text):
    if not text.strip() or len(text) > MAX_CHARS:
        raise ValueError(f"읽을 문장을 1~{MAX_CHARS}자로 입력해 주세요.")
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r'[“”‘’"…·—–~]', " ", text).replace("[", "").replace("]", "")
    parts = []
    for line in re.split(r"(?<=[.!?])\s+|[\r\n]+", text):
        line = " ".join(line.split())
        while line:
            cut = len(line)
            if cut > 46:
                cut = max(line.rfind(c, 17, 46) for c in " ,.!?")
                cut = 46 if cut == -1 else cut + 1
            part, line = line[:cut].strip(), line[cut:].strip()
            if re.search("[가-힣a-z0-9]", part):
                parts.append(part if part[-1] in ".!?," else part + ".")
    if not parts:
        raise ValueError("한글이 포함된 문장을 입력해 주세요.")
    if len(parts) > 12:
        raise ValueError("문장 수가 너무 많아요. 12개 이내로 나누어 합성해 주세요.")
    return parts


def tokens(text):
    # Chatterbox represents Hangul syllables with their initial, medial and final jamo.
    ids = TOKENIZER.encode("[ko]" + unicodedata.normalize("NFD", text)).ids
    return np.array([ids], dtype=np.int64)


def predict(embed, model, cond, part, express, progress):
    ids = tokens(part)
    pos = np.where(ids >= START, 0, np.arange(ids.size, dtype=np.int64)[None, :] - 1)
    exaggeration = np.array([express], np.float32)
    empty = np.empty((1, 16, 0, 64), np.float32)
    state = dict.fromkeys(KEYS, empty)
    output, seen = [], {START}
    total = 0
    limit = min(440, 72 + 11 * len(part))
    for i in range(limit):
        if i % 3 == 0:
            progress(min(0.94, i / max(32, len(part) * 5.6)))
        emb = embed.run(None, {"input_ids": ids, "position_ids": pos, "exaggeration": exaggeration})[0]
        if i == 0:
            emb = np.concatenate((cond, emb), axis=1)
        total += emb.shape[1]
        logits, *cache = model.run(None, dict(state, inputs_embeds=emb,
                                  attention_mask=np.ones((1, total), np.int64)))
        scores = logits[0, -1, :STOP + 1]
        idx = list(seen)
        scores[idx] = np.where(scores[idx] < 0, scores[idx] * 1.2, scores[idx] / 1.2)
        scores[START] = -np.inf
        nxt = int(scores.argmax())
        if nxt == STOP:
            if len(output) < 4:
                raise ValueError("합성된 음성이 너무 짧아요. 문장을 조금 더 길게 써 주세요.")
            return np.array([output], dtype=np.int64)
        output.append(nxt)
        seen.add(nxt)
        state = dict(zip(KEYS, cache, strict=True))
        ids = np.array([[nxt]], np.int64)
        pos = np.array([[i + 1]], np.int64)
    raise ValueError("문장이 끝나지 않아 중단했어요. 문장을 짧게 나누거나 다른 녹음을 사용해 주세요.")


def wav_bytes(samples):
    peak = float(np.max(np.abs(samples)))
    if not np.isfinite(peak) or peak < 1e-5:
        raise ValueError("음성을 만들 수 없어요. 다른 목소리 구간으로 시도해 주세요.")
    pcm = (samples * (0.94 * 32767 / peak)).astype("<i2")
    output = io.BytesIO()
    with wave.open(output, "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        f.writeframes(pcm.tobytes())
    return output.getvalue()


def synthesize(uid, text, express, gap, progress, example=None):
    if not 0.25 <= express <= 0.85 or not 0 <= gap <= 1:
        raise ValueError("설정 범위를 확인해 주세요.")
    parts = split_text(text)
    path = voice_path(uid)
    if not path.exists():
        raise ValueError("저장한 목소리를 찾을 수 없어요.")
    cond, prompt, speaker, features = reference(path, example)
    progress(2, "한국어 모델 준비 중")
    embed = session("embed_tokens")
    model = session("language_model_q4")
    seqs = []
    for n, part in enumerate(parts):
        def update(ratio):
            progress(6 + 66 * (n + ratio) / len(parts), f"문장 읽는 중  ·  {n+1} / {len(parts)}")
        seqs.append(predict(embed, model, cond, part, express, update))
    progress(72, "오디오 변환 준비 중  ·  첫 실행은 몇 분 걸릴 수 있어요")
    decoder = session("conditional_decoder")
    clips = []
    for n, seq in enumerate(seqs):
        progress(75 + 24 * n / len(parts), f"소리 만드는 중  ·  {n+1} / {len(parts)}")
        wav = decoder.run(None, {"speech_tokens": np.concatenate([prompt, seq], axis=1),
                          "speaker_embeddings": speaker, "speaker_features": features})[0].ravel()
        if n:
            clips.append(np.zeros(round(gap * RATE), dtype=np.float32))
        clips.append(wav)
    progress(99, "WAV 파일 정리 중")
    return wav_bytes(np.concatenate(clips))
