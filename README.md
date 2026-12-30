# 소리결 · 에쉬샴의 목소리 작업실

3~10초 녹음으로 나만의 목소리 프로필을 만들고, 입력한 한국어 문장을 WAV 파일로 저장하세요. 소리결은 Windows 10과 11의 64비트 PC에서 실행됩니다. 처음에 모델을 설치하면 인터넷 없이도 사용할 수 있습니다.

**[Windows x64용 ZIP 다운로드](https://github.com/minjun-87/Songyeol/raw/refs/heads/windows-builds/v1.0.0/Sorigyeol-Windows-x64.zip)** · [파일 보기](https://github.com/minjun-87/Songyeol/blob/windows-builds/v1.0.0/Sorigyeol-Windows-x64.zip) · [SHA-256 확인](https://github.com/minjun-87/Songyeol/blob/windows-builds/v1.0.0/SHA256SUMS.txt)

**v1.0.0** · 46.2 MiB · Python 포함 · [릴리스 안내](https://github.com/minjun-87/Songyeol/releases/tag/v1.0.0)

![소리결의 목소리 선택, 문장 입력, 감정 강도와 쉼 조절 화면](docs/sorigyeol-windows.png)

## 주요 기능

- **목소리 보관함** — 녹음 파형을 보면서 원하는 구간을 골라 듣고 목소리별로 이름을 붙여 저장합니다.
- **한국어 낭독** — 감정 강도와 문장 사이의 쉼을 조절하고 합성 결과를 듣고 저장합니다.
- **내 PC에서 처리** — 기본 브라우저에서 조작하고 CPU로 합성합니다. 녹음과 입력한 문장을 외부 서버로 전송하지 않습니다.
- **에쉬샴 표정 선택** — 화면 위의 에쉬샴을 누르면 헤드폰, 윙크, 웃는 얼굴 등 6가지 표정을 고를 수 있습니다.

## 실행하기

1. 배포본 `Sorigyeol-Windows-x64.zip` 전체를 압축 해제하세요. 폴더 안의 `Start.cmd`를 실행하세요. Python이 포함되어 있습니다.
2. 첫 실행에서 **한국어 모델 설치**를 누르세요. Hugging Face에서 모델 약 1.56 GB를 한 번 내려받습니다. 전체 여유 공간 3 GB 이상과 메모리 8 GB 이상을 권장합니다.
3. **새로 만들기**에서 배경음이 적은 한 사람의 녹음을 고르세요. 파일은 최대 60 MB이며 WAV와 MP3를 권장합니다. 다른 형식은 브라우저 코덱 지원에 따라 달라집니다.
4. 말소리가 또렷한 3~10초 구간을 선택하고 들어 보세요. 이름을 정하고 음성 합성에 대한 권한을 확인한 후 **목소리 저장**을 누르세요.
5. **보관함**에서 목소리를 고르고 한국어 문장을 입력하세요. 한 번에 최대 240자이며 긴 문장은 46자 안팎으로 나눠 최대 12개 구간까지 처리합니다. 숫자와 약어는 발음대로 한글로 적으면 더 정확할 수 있습니다.
6. 감정 강도와 문장 사이의 쉼을 조절하고 **음성 만들기**를 누르세요. 첫 합성은 모델 준비에 몇 분이 걸릴 수 있습니다. 다음 합성부터는 실행 중인 모델을 재사용합니다.
7. 결과를 확인하고 **WAV 저장**을 누르세요. 한 채널 24 kHz 16비트 PCM 파일로 저장합니다. 앱을 종료하려면 상단 **종료**를 누르세요. 브라우저 탭만 닫으면 프로그램은 계속 실행됩니다.

## 작동 방식과 한계

Chatterbox Multilingual의 사전 학습된 모델에 녹음에서 추출한 음색과 발화 특징을 전달하는 제로샷 방식입니다. 개별 녹음으로 모델 가중치를 추가 학습하지 않습니다. 음색 유사도, 발음, 억양에는 차이가 생길 수 있습니다. 배경음이 섞이거나 말소리가 약하면 다른 구간을 선택하세요. 한글 자모를 구분해 토큰화하고, 합성 결과는 구간을 이어 붙인 뒤 전체 음량을 맞춥니다. 녹음 분석 단계에서는 입력 음량을 정규화합니다.

이 프로그램은 독립적인 문장 낭독용입니다. 노래 합성, 갤럭시 빅스비 음성 등록 및 변경 기능은 없습니다. 합성 결과가 빅스비의 사용자 음성 등록 절차에서 인식될지는 보장할 수 없습니다.

## 개인정보와 권리

- 본인 목소리나 AI 음성 합성에 대해 명확히 허락받은 녹음만 사용하세요. 배우·가수·스트리머의 공개 영상도 사용 허락이 필요할 수 있습니다. 합성 결과를 공유할 때는 AI 음성임을 밝혀 주세요.
- 설치 후 네트워크가 없어도 사용할 수 있습니다. 앱의 서버는 127.0.0.1에서만 열립니다. 앱은 입력 파일과 문장을 외부 서비스에 보내지 않습니다.
- 원본 녹음은 별도로 복사하지 않습니다. 재사용할 수 있는 목소리 특징은 암호화하지 않은 `%LOCALAPPDATA%\Sorigyeol\voices`에 저장합니다. 개인 정보처럼 관리하고 불필요한 프로필은 보관함에서 삭제하세요. 원본 파일이나 사용자가 저장한 WAV는 따로 관리하세요.
- 모델은 `%LOCALAPPDATA%\Sorigyeol\models`에 남습니다. 프로그램을 완전히 지우려면 종료 후 앱 폴더와 위 데이터 폴더를 확인하고 삭제하세요. 프로필도 함께 삭제됩니다.
- 에쉬샴 이미지 6종은 사용자의 Canva 폴더 ‘01 배너와 에쉬샴 캐릭터’에서 가져온 EshySiam_01~06의 200×200 PNG입니다. 캐릭터 사용 및 재배포 권리는 별도로 확인하세요.

## 문제 해결

- DLL 오류가 뜨면 [Microsoft Visual C++ 재배포 가능 패키지 x64](https://aka.ms/vs/17/release/vc_redist.x64.exe)를 설치해 주세요.
- 브라우저가 열리지 않으면 실행 창의 주소를 복사해 Edge 또는 Chrome에서 여세요. 실행할 때마다 주소의 포트 번호가 달라집니다.
- 모델 받기가 끊기면 다시 설치를 누르세요. 완료된 파일은 검사 후 재사용하며 서버가 지원하면 중단 지점에서 이어받습니다. 손상이 의심되면 앱을 종료하고 models 폴더를 다른 곳으로 옮긴 뒤 다시 설치하세요.
- PC에 여유 메모리가 부족하면 다른 앱을 닫고 문장을 줄여 보세요. 화면에 오류가 나오면 실행 창에서도 원인을 확인할 수 있습니다.

## 개발 및 검증

소스에서 실행하려면 Python 3.13 x64와 Python Launcher를 설치한 후 `Start.cmd`를 실행합니다. 첫 실행에서 가상 환경을 만들고 패키지를 설치합니다. 명령행에서도 실행할 수 있습니다.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
.venv\Scripts\python.exe -m unittest discover -s test
.venv\Scripts\python.exe build_windows.py
```

빌드 스크립트는 Python 3.13.9 내장용 배포판과 추론용 Windows 패키지 해시를 확인하고 `dist/Sorigyeol-Windows-x64.zip`을 만듭니다. 모델, 녹음, 프로필은 포함하지 않습니다. `SORIGYEOL_HOME` 환경 변수로 데이터 디렉터리를 바꿀 수 있습니다.

화면 통합 테스트는 Node.js 22 이상과 Playwright를 사용합니다. 프로필이 없는 별도 테스트 디렉터리에 모델을 준비합니다. `python app.py --no-browser --port 8788`로 실행하고 `SORIGYEOL_URL`에 `http://127.0.0.1:8788/`, `SORIGYEOL_TEST_SAMPLE`에 권한이 있는 테스트 녹음 경로를 넣어 `node --test test/ui.cjs`로 검증합니다. 테스트는 생성한 QA 프로필만 삭제합니다.

## 사용 구성 요소

- [Resemble AI Chatterbox](https://github.com/resemble-ai/chatterbox)와 [ONNX 변환 모델](https://huggingface.co/onnx-community/chatterbox-multilingual-ONNX)의 토크나이저 및 추론 모델을 사용합니다. 리비전과 SHA-256 값은 models.json에 있습니다. MIT 고지는 LICENSE-Chatterbox.txt에 있습니다.
- [SUIT](https://github.com/sunn-us/SUIT) 글꼴은 SIL OFL 1.1을 따릅니다. LICENSE-SUIT.txt를 참고하세요.
- Tokenizers는 Apache 2.0입니다. LICENSE-Tokenizers.txt를 참고하세요. Python, ONNX Runtime, NumPy 등 배포본에 포함된 패키지의 고지와 라이선스는 runtime 폴더에 있습니다.
