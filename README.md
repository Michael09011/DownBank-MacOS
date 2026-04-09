# DownBank GUI 앱

macOS에서 실행할 수 있는 DownBank GUI 앱입니다. 사용자가 입력한 URL에서 영상 또는 오디오를 다운로드하고, 화질 선택과 자막 저장을 지원합니다.

## 설치

1. Python 3.11 이상을 사용하세요.
2. 가상환경을 만든 뒤 패키지를 설치합니다:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 실행

```bash
python main.py
```

## 주요 기능

- `URL` 입력 후 다운로드
- `포맷 가져오기`로 비디오 포맷 선택
- `다운로드 경로` 선택 및 설정 저장
- `MP3로 다운로드` 선택 시 오디오만 MP3로 변환
- `자막 포함` 선택 시 선택 언어 자막 다운로드
- 다운로드 진행률 표시

## 설정 저장

앱은 선택한 다운로드 폴더를 `~/.downbank_config.json`에 저장합니다. 앱을 다시 실행하면 마지막 선택한 저장 폴더가 자동 복원됩니다.

## macOS 앱 번들 만들기

PyInstaller spec 파일을 사용하여 `.app` 형태로 빌드할 수 있습니다.

1. 아이콘 생성:
```bash
python3 generate_icon.py
```

2. 앱 번들 빌드:
```bash
chmod +x build_app.sh
./build_app.sh
```

빌드된 앱은 `dist/DownBank.app`과 `dist/DownBank-Installer.dmg`에 생성됩니다.

## 빌드 주의사항

- `build_app.sh`는 `zsh`에서 실행되며, `dist/DownBank-Installer.dmg`를 생성합니다.
- `ffmpeg`가 필요합니다. MP3 변환 기능을 사용하려면 Homebrew 등으로 `ffmpeg`를 설치하세요.

## 주의

- 일부 플랫폼의 영상은 다운로드가 제한될 수 있습니다.
- `yt-dlp`가 지원하는 플랫폼에서만 작동합니다.
