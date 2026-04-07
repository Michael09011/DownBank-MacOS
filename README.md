# DownBank GUI 앱

macOS에서 실행할 수 있는 DownBank GUI 앱입니다. 영상 다운로드, 오디오(mp3) 다운로드, 화질 선택, 자막 다운로드, 진행 표시줄을 지원합니다.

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

## 기능

- 유튜브 및 다양한 플랫폼 지원 (Vimeo, TikTok, Instagram 등 yt-dlp 지원 플랫폼)
- 배치 다운로드: 여러 URL을 동시에 큐에 추가
- 다운로드 큐: 순차적 다운로드 처리
- 다운로드 히스토리: 이전 다운로드 기록 저장 및 재접근
- 고급 다운로드 옵션: 동시 다운로드 수 조절, 속도 제한, 프록시 지원
- 설정 저장: 언어, 테마, 기본 폴더 등 설정 자동 저장
- 사용자 프로필: 여러 사용자 설정 저장 및 전환
- 설정 백업/복원: 설정과 프로필 백업 및 복원
- 업데이트 확인: 앱 버전 확인 기능
- 드래그 앤 드롭 URL 입력 (텍스트 에디터 지원)
- 영상 포맷/화질 선택
- 오디오만 다운로드(mp3 변환)
- 자막 다운로드 및 언어 선택
- 다운로드 진행률 표시
- 시스템 트레이 지원 (백그라운드 실행)
- 다크 모드 테마
- 키보드 단축키 (Ctrl+L: URL 포커스, Ctrl+D: 다운로드, Ctrl+S: 설정)
- 다운로드 완료 알림
- 다국어 지원 (한국어, 영어, 일본어, 중국어, 대만어, 프랑스어, 독일어)
- macOS 앱 번들(예: PyInstaller)로 패키징 가능

## macOS 앱 번들 만들기

PyInstaller spec 파일을 사용하여 `.app` 형태로 빌드할 수 있습니다. 앱은 커스텀 아이콘을 포함합니다.

1. 아이콘 생성:
```bash
python3 generate_icon.py
```

2. 앱 번들 빌드:
```bash
chmod +x build_app.sh
./build_app.sh
```

빌드된 앱은 `dist/DownBank.app`에 생성됩니다. 더블클릭하여 실행할 수 있습니다.

또는 수동으로 빌드하려면:
```bash
python3 -m PyInstaller --noconfirm --clean DownBank.spec
```

```bash
pip install pyinstaller
python3 -m PyInstaller --noconfirm --clean DownBank.spec
```

생성된 앱은 `dist/DownBank.app` 경로에 생성됩니다.

## 주의

- mp3 변환 기능을 사용하려면 `ffmpeg`가 설치되어 있어야 합니다.
- 일부 유튜브 영상은 다운로드가 제한될 수 있습니다.
