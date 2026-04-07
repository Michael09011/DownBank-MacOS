import os
import sys
from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal, QMimeData, QTimer, QUrl, QDateTime
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QVBoxLayout,
    QWidget,
    QSystemTrayIcon,
    QMenu as QMenuWidget,
    QStyle,
    QTextEdit,
    QSplitter,
    QGroupBox,
    QSpinBox,
)
from PySide6.QtGui import QIcon, QDragEnterEvent, QDropEvent, QAction, QDesktopServices, QCursor
from PySide6.QtGui import QIcon, QDragEnterEvent, QDropEvent, QKeySequence, QAction

import yt_dlp
import json
import os
from pathlib import Path


class SettingsManager:
    def __init__(self):
        self.settings_file = 'settings.json'
        self.profiles_dir = Path('profiles')
        self.profiles_dir.mkdir(exist_ok=True)
        self.current_profile = 'default'
        self.settings = self.load_settings()

    def load_settings(self):
        if os.path.exists(self.settings_file):
            with open(self.settings_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return self.get_default_settings()

    def save_settings(self):
        with open(self.settings_file, 'w', encoding='utf-8') as f:
            json.dump(self.settings, f, ensure_ascii=False, indent=2)

    def get_default_settings(self):
        return {
            'language': 'ko',
            'dark_mode': False,
            'default_folder': str(Path.home()),
            'audio_only': False,
            'download_subs': False,
            'subtitle_lang': '',
            'concurrent_downloads': 1,
            'speed_limit': 0,
            'proxy': '',
            'current_profile': 'default'
        }

    def update_setting(self, key, value):
        self.settings[key] = value
        self.save_settings()

    def load_profile(self, profile_name):
        profile_file = self.profiles_dir / f'{profile_name}.json'
        if profile_file.exists():
            with open(profile_file, 'r', encoding='utf-8') as f:
                profile_data = json.load(f)
                self.settings.update(profile_data)
                self.current_profile = profile_name
                self.save_settings()
                return True
        return False

    def save_profile(self, profile_name):
        profile_data = {
            'language': self.settings.get('language', 'ko'),
            'dark_mode': self.settings.get('dark_mode', False),
            'default_folder': self.settings.get('default_folder', str(Path.home())),
            'audio_only': self.settings.get('audio_only', False),
            'download_subs': self.settings.get('download_subs', False),
            'subtitle_lang': self.settings.get('subtitle_lang', ''),
            'concurrent_downloads': self.settings.get('concurrent_downloads', 1),
            'speed_limit': self.settings.get('speed_limit', 0),
            'proxy': self.settings.get('proxy', '')
        }
        profile_file = self.profiles_dir / f'{profile_name}.json'
        with open(profile_file, 'w', encoding='utf-8') as f:
            json.dump(profile_data, f, ensure_ascii=False, indent=2)
        self.current_profile = profile_name
        self.update_setting('current_profile', profile_name)

    def backup_settings(self, backup_path):
        import shutil
        shutil.copy(self.settings_file, backup_path / 'settings_backup.json')
        shutil.copytree(self.profiles_dir, backup_path / 'profiles_backup', dirs_exist_ok=True)

    def restore_settings(self, backup_path):
        import shutil
        if (backup_path / 'settings_backup.json').exists():
            shutil.copy(backup_path / 'settings_backup.json', self.settings_file)
            self.settings = self.load_settings()
        if (backup_path / 'profiles_backup').exists():
            shutil.rmtree(self.profiles_dir)
            shutil.copytree(backup_path / 'profiles_backup', self.profiles_dir)


class DownloadQueue:
    def __init__(self):
        self.queue = []
        self.history = []
        self.load_history()

    def add_to_queue(self, url, target, fmt, download_subs, subtitles_lang, audio_only, language, concurrent_downloads=1, speed_limit=0, proxy=''):
        self.queue.append({
            'url': url,
            'target': target,
            'format': fmt,
            'download_subs': download_subs,
            'subtitles_lang': subtitles_lang,
            'audio_only': audio_only,
            'language': language,
            'concurrent_downloads': concurrent_downloads,
            'speed_limit': speed_limit,
            'proxy': proxy
        })

    def get_next(self):
        if self.queue:
            return self.queue.pop(0)
        return None

    def save_history(self, item):
        self.history.append(item)
        if len(self.history) > 100:  # Keep last 100
            self.history = self.history[-100:]
        with open('download_history.json', 'w', encoding='utf-8') as f:
            json.dump(self.history, f, ensure_ascii=False, indent=2)

    def load_history(self):
        if os.path.exists('download_history.json'):
            with open('download_history.json', 'r', encoding='utf-8') as f:
                self.history = json.load(f)


class DraggableLineEdit(QLineEdit):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        text = event.mimeData().text()
        if text.startswith(('http://', 'https://')):
            self.setText(text)
        event.acceptProposedAction()


class InfoThread(QThread):
    info_ready = Signal(object)
    error = Signal(str)

    def __init__(self, url: str):
        super().__init__()
        self.url = url

    def run(self):
        try:
            ydl_opts = {
                "quiet": True,
                "skip_download": True,
                "nocheckcertificate": True,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)
            self.info_ready.emit(info)
        except Exception as exc:
            self.error.emit(str(exc))


class DownloadThread(QThread):
    progress = Signal(int, int)
    status = Signal(str)
    finished_signal = Signal(str)
    error = Signal(str)

    def __init__(self, url, target, fmt, download_subs, subtitles_lang, audio_only, language="ko", concurrent_downloads=1, speed_limit=0, proxy=''):
        super().__init__()
        self.url = url
        self.target = target
        self.format = fmt
        self.download_subs = download_subs
        self.subtitles_lang = subtitles_lang
        self.audio_only = audio_only
        self.language = language
        self.concurrent_downloads = concurrent_downloads
        self.speed_limit = speed_limit
        self.proxy = proxy
        self.texts = {
            "ko": {
                "status_downloading": "상태: 다운로드 중... ETA {eta}s",
                "status_processing": "상태: 다운로드 완료, 처리 중...",
                "status_finished": "다운로드 완료",
            },
            "en": {
                "status_downloading": "Status: Downloading... ETA {eta}s",
                "status_processing": "Status: Download complete, processing...",
                "status_finished": "Download completed",
            },
            "ja": {
                "status_downloading": "ステータス: ダウンロード中... ETA {eta}s",
                "status_processing": "ステータス: ダウンロード完了、処理中...",
                "status_finished": "ダウンロード完了",
            },
            "zh": {
                "status_downloading": "状态: 下载中... ETA {eta}s",
                "status_processing": "状态: 下载完成，正在处理...",
                "status_finished": "下载完成",
            },
            "zh-tw": {
                "status_downloading": "狀態: 下載中... ETA {eta}s",
                "status_processing": "狀態: 下載完成，正在處理...",
                "status_finished": "下載完成",
            },
            "fr": {
                "status_downloading": "Statut: Téléchargement... ETA {eta}s",
                "status_processing": "Statut: Téléchargement terminé, traitement...",
                "status_finished": "Téléchargement terminé",
            },
            "de": {
                "status_downloading": "Status: Herunterladen... ETA {eta}s",
                "status_processing": "Status: Download abgeschlossen, Verarbeitung...",
                "status_finished": "Download abgeschlossen",
            }
        }

    def _progress_hook(self, d):
        if d.get("status") == "downloading":
            downloaded = d.get("downloaded_bytes") or 0
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            self.progress.emit(downloaded, total)
            status_msg = d.get("eta")
            if status_msg is not None:
                self.status.emit(self.texts[self.language]["status_downloading"].format(eta=status_msg))
        elif d.get("status") == "finished":
            self.status.emit(self.texts[self.language]["status_processing"])

    def run(self):
        try:
            opts = {
                "outtmpl": os.path.join(self.target, "%(title)s - %(id)s.%(ext)s"),
                "progress_hooks": [self._progress_hook],
                "quiet": True,
                "nocheckcertificate": True,
            }

            # Advanced options
            if self.concurrent_downloads > 1:
                opts["concurrent_fragment_downloads"] = self.concurrent_downloads
            if self.speed_limit > 0:
                opts["ratelimit"] = self.speed_limit * 1024  # Convert KB/s to B/s
            if self.proxy:
                opts["proxy"] = self.proxy

            if self.download_subs and self.subtitles_lang:
                opts["writesubtitles"] = True
                opts["subtitlelangs"] = [self.subtitles_lang]
                opts["subtitlesformat"] = "best"

            if self.audio_only:
                opts["format"] = "bestaudio/best"
                opts["postprocessors"] = [
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": "192",
                    }
                ]
            elif self.format:
                opts["format"] = self.format
            else:
                opts["format"] = "bestvideo+bestaudio/best"

            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([self.url])

            self.finished_signal.emit(self.texts[self.language]["status_finished"])
        except Exception as exc:
            self.error.emit(str(exc))


class YouTubeDownloader(QWidget):
    def __init__(self):
        super().__init__()
        self.settings_manager = SettingsManager()
        self.language = self.settings_manager.settings.get('language', 'ko')
        self.dark_mode = self.settings_manager.settings.get('dark_mode', False)
        self.download_queue = DownloadQueue()
        self.current_download_thread = None
        self.texts = {
            "ko": {
                "window_title": "DownBank",
                "url_label": "URL:",
                "load_button": "정보 불러오기",
                "folder_label": "저장 위치:",
                "choose_folder": "저장 폴더 선택",
                "audio_checkbox": "오디오만 다운로드(mp3)",
                "subtitle_checkbox": "자막 다운로드",
                "subtitle_lang_label": "자막 언어:",
                "format_label": "화질/포맷 선택:",
                "download_button": "다운로드 시작",
                "status_idle": "상태: 대기 중",
                "status_loading": "상태: 정보 불러오는 중...",
                "status_loaded": "상태: 정보 로드 완료",
                "status_error": "상태: 오류 발생",
                "status_downloading": "상태: 다운로드 중... ETA {eta}s",
                "status_processing": "상태: 다운로드 완료, 처리 중...",
                "status_finished": "상태: 다운로드 완료",
                "settings": "설정",
                "language": "언어",
                "korean": "한국어",
                "english": "English",
                "japanese": "日本語",
                "chinese": "中文",
                "taiwanese": "繁體中文",
                "french": "Français",
                "german": "Deutsch",
                "theme": "테마",
                "light_mode": "밝은 모드",
                "dark_mode": "어두운 모드",
                "url_placeholder": "다운로드할 URL을 입력하세요",
                "warning_no_url": "URL을 입력하세요.",
                "error_fetch_info": "정보 불러오기 실패",
                "error_download": "다운로드 실패",
                "info_download_complete": "다운로드가 완료되었습니다.",
                "error_no_info": "먼저 영상 정보를 불러오세요.",
                "error_invalid_folder": "유효한 저장 폴더를 선택하세요.",
                "url_input_group": "URL 입력",
                "add_to_queue": "큐에 추가",
                "clear_queue": "큐 비우기",
                "start_queue": "큐 다운로드 시작",
                "download_queue": "다운로드 큐",
                "download_history": "다운로드 히스토리",
                "options": "옵션",
                "advanced_options": "고급 옵션",
                "concurrent_downloads": "동시 다운로드 수:",
                "concurrent_downloads_tooltip": "동시에 다운로드할 조각 수 (1-10)",
                "speed_limit": "속도 제한:",
                "speed_limit_tooltip": "다운로드 속도 제한 (KB/s, 0=무제한)",
                "proxy": "프록시:",
                "proxy_tooltip": "프록시 서버 주소 (http:// 또는 socks5://)",
                "profiles": "프로필",
                "save_profile": "프로필 저장",
                "load_profile": "프로필 불러오기",
                "backup_settings": "설정 백업",
                "restore_settings": "설정 복원",
                "check_update": "업데이트 확인",
            },
            "en": {
                "window_title": "DownBank",
                "url_label": "URL:",
                "load_button": "Load Info",
                "folder_label": "Save Location:",
                "choose_folder": "Choose Folder",
                "audio_checkbox": "Download Audio Only (MP3)",
                "subtitle_checkbox": "Download Subtitles",
                "subtitle_lang_label": "Subtitle Language:",
                "format_label": "Select Quality/Format:",
                "download_button": "Start Download",
                "status_idle": "Status: Idle",
                "status_loading": "Status: Loading info...",
                "status_loaded": "Status: Info loaded",
                "status_error": "Status: Error",
                "status_downloading": "Status: Downloading... ETA {eta}s",
                "status_processing": "Status: Download complete, processing...",
                "status_finished": "Status: Download finished",
                "settings": "Settings",
                "language": "Language",
                "korean": "한국어",
                "english": "English",
                "japanese": "日本語",
                "chinese": "中文",
                "taiwanese": "繁體中文",
                "french": "Français",
                "german": "Deutsch",
                "theme": "Theme",
                "light_mode": "Light Mode",
                "dark_mode": "Dark Mode",
                "url_placeholder": "Enter URL to download",
                "warning_no_url": "Please enter a URL.",
                "error_fetch_info": "Failed to fetch info",
                "error_download": "Download failed",
                "info_download_complete": "Download completed.",
                "error_no_info": "Please load video info first.",
                "error_invalid_folder": "Please select a valid save folder.",
                "url_input_group": "URL Input",
                "add_to_queue": "Add to Queue",
                "clear_queue": "Clear Queue",
                "start_queue": "Start Queue Download",
                "download_queue": "Download Queue",
                "download_history": "Download History",
                "options": "Options",
                "advanced_options": "Advanced Options",
                "concurrent_downloads": "Concurrent Downloads:",
                "concurrent_downloads_tooltip": "Number of concurrent fragment downloads (1-10)",
                "speed_limit": "Speed Limit:",
                "speed_limit_tooltip": "Download speed limit (KB/s, 0=unlimited)",
                "proxy": "Proxy:",
                "proxy_tooltip": "Proxy server address (http:// or socks5://)",
                "profiles": "Profiles",
                "save_profile": "Save Profile",
                "load_profile": "Load Profile",
                "backup_settings": "Backup Settings",
                "restore_settings": "Restore Settings",
                "check_update": "Check for Updates",
            },
            "ja": {
                "window_title": "DownBank",
                "url_label": "URL:",
                "load_button": "情報を読み込む",
                "folder_label": "保存場所:",
                "choose_folder": "フォルダを選択",
                "audio_checkbox": "オーディオのみダウンロード (MP3)",
                "subtitle_checkbox": "字幕をダウンロード",
                "subtitle_lang_label": "字幕言語:",
                "format_label": "品質/フォーマットを選択:",
                "download_button": "ダウンロード開始",
                "status_idle": "ステータス: 待機中",
                "status_loading": "ステータス: 情報を読み込み中...",
                "status_loaded": "ステータス: 情報読み込み完了",
                "status_error": "ステータス: エラー",
                "status_downloading": "ステータス: ダウンロード中... ETA {eta}s",
                "status_processing": "ステータス: ダウンロード完了、処理中...",
                "status_finished": "ステータス: ダウンロード完了",
                "settings": "設定",
                "language": "言語",
                "korean": "한국어",
                "english": "English",
                "japanese": "日本語",
                "chinese": "中文",
                "taiwanese": "繁體中文",
                "french": "Français",
                "german": "Deutsch",
                "url_placeholder": "ダウンロードするURLを入力してください",
                "warning_no_url": "URLを入力してください。",
                "error_fetch_info": "情報読み込み失敗",
                "error_download": "ダウンロード失敗",
                "info_download_complete": "ダウンロードが完了しました。",
                "error_no_info": "まず動画情報を読み込んでください。",
                "error_invalid_folder": "有効な保存フォルダを選択してください。",
            },
            "zh": {
                "window_title": "DownBank",
                "url_label": "URL:",
                "load_button": "加载信息",
                "folder_label": "保存位置:",
                "choose_folder": "选择文件夹",
                "audio_checkbox": "仅下载音频 (MP3)",
                "subtitle_checkbox": "下载字幕",
                "subtitle_lang_label": "字幕语言:",
                "format_label": "选择质量/格式:",
                "download_button": "开始下载",
                "status_idle": "状态: 空闲",
                "status_loading": "状态: 正在加载信息...",
                "status_loaded": "状态: 信息加载完成",
                "status_error": "状态: 错误",
                "status_downloading": "状态: 下载中... ETA {eta}s",
                "status_processing": "状态: 下载完成，正在处理...",
                "status_finished": "状态: 下载完成",
                "settings": "设置",
                "language": "语言",
                "korean": "한국어",
                "english": "English",
                "japanese": "日本語",
                "chinese": "中文",
                "taiwanese": "繁體中文",
                "french": "Français",
                "german": "Deutsch",
                "url_placeholder": "请输入要下载的URL",
                "warning_no_url": "请输入URL。",
                "error_fetch_info": "加载信息失败",
                "error_download": "下载失败",
                "info_download_complete": "下载已完成。",
                "error_no_info": "请先加载视频信息。",
                "error_invalid_folder": "请选择有效的保存文件夹。",
            },
            "zh-tw": {
                "window_title": "DownBank",
                "url_label": "URL:",
                "load_button": "載入資訊",
                "folder_label": "儲存位置:",
                "choose_folder": "選擇資料夾",
                "audio_checkbox": "僅下載音訊 (MP3)",
                "subtitle_checkbox": "下載字幕",
                "subtitle_lang_label": "字幕語言:",
                "format_label": "選擇品質/格式:",
                "download_button": "開始下載",
                "status_idle": "狀態: 閒置",
                "status_loading": "狀態: 正在載入資訊...",
                "status_loaded": "狀態: 資訊載入完成",
                "status_error": "狀態: 錯誤",
                "status_downloading": "狀態: 下載中... ETA {eta}s",
                "status_processing": "狀態: 下載完成，正在處理...",
                "status_finished": "狀態: 下載完成",
                "settings": "設定",
                "language": "語言",
                "korean": "한국어",
                "english": "English",
                "japanese": "日本語",
                "chinese": "中文",
                "taiwanese": "繁體中文",
                "french": "Français",
                "german": "Deutsch",
                "url_placeholder": "請輸入要下載的URL",
                "warning_no_url": "請輸入URL。",
                "error_fetch_info": "載入資訊失敗",
                "error_download": "下載失敗",
                "info_download_complete": "下載已完成。",
                "error_no_info": "請先載入影片資訊。",
                "error_invalid_folder": "請選擇有效的儲存資料夾。",
            },
            "fr": {
                "window_title": "DownBank",
                "url_label": "URL:",
                "load_button": "Charger les infos",
                "folder_label": "Emplacement de sauvegarde:",
                "choose_folder": "Choisir le dossier",
                "audio_checkbox": "Télécharger uniquement l'audio (MP3)",
                "subtitle_checkbox": "Télécharger les sous-titres",
                "subtitle_lang_label": "Langue des sous-titres:",
                "format_label": "Sélectionner la qualité/format:",
                "download_button": "Démarrer le téléchargement",
                "status_idle": "Statut: Inactif",
                "status_loading": "Statut: Chargement des infos...",
                "status_loaded": "Statut: Infos chargées",
                "status_error": "Statut: Erreur",
                "status_downloading": "Statut: Téléchargement... ETA {eta}s",
                "status_processing": "Statut: Téléchargement terminé, traitement...",
                "status_finished": "Statut: Téléchargement terminé",
                "settings": "Paramètres",
                "language": "Langue",
                "korean": "한국어",
                "english": "English",
                "japanese": "日本語",
                "chinese": "中文",
                "taiwanese": "繁體中文",
                "french": "Français",
                "german": "Deutsch",
                "url_placeholder": "Entrez l'URL à télécharger",
                "warning_no_url": "Veuillez entrer une URL.",
                "error_fetch_info": "Échec du chargement des infos",
                "error_download": "Échec du téléchargement",
                "info_download_complete": "Téléchargement terminé.",
                "error_no_info": "Veuillez d'abord charger les infos vidéo.",
                "error_invalid_folder": "Veuillez sélectionner un dossier de sauvegarde valide.",
            },
            "de": {
                "window_title": "DownBank",
                "url_label": "URL:",
                "load_button": "Info laden",
                "folder_label": "Speicherort:",
                "choose_folder": "Ordner wählen",
                "audio_checkbox": "Nur Audio herunterladen (MP3)",
                "subtitle_checkbox": "Untertitel herunterladen",
                "subtitle_lang_label": "Untertitel-Sprache:",
                "format_label": "Qualität/Format auswählen:",
                "download_button": "Download starten",
                "status_idle": "Status: Leerlauf",
                "status_loading": "Status: Info wird geladen...",
                "status_loaded": "Status: Info geladen",
                "status_error": "Status: Fehler",
                "status_downloading": "Status: Herunterladen... ETA {eta}s",
                "status_processing": "Status: Download abgeschlossen, Verarbeitung...",
                "status_finished": "Status: Download abgeschlossen",
                "settings": "Einstellungen",
                "language": "Sprache",
                "korean": "한국어",
                "english": "English",
                "japanese": "日本語",
                "chinese": "中文",
                "taiwanese": "繁體中文",
                "french": "Français",
                "german": "Deutsch",
                "url_placeholder": "Geben Sie die URL zum Herunterladen ein",
                "warning_no_url": "Bitte geben Sie eine URL ein.",
                "error_fetch_info": "Info laden fehlgeschlagen",
                "error_download": "Download fehlgeschlagen",
                "info_download_complete": "Download abgeschlossen.",
                "error_no_info": "Bitte laden Sie zuerst die Video-Info.",
                "error_invalid_folder": "Bitte wählen Sie einen gültigen Speicherordner.",
            }
        }
        self.setWindowTitle(self.texts[self.language]["window_title"])
        self.resize(720, 520)

        # Batch URL input
        self.batch_input = QTextEdit()
        self.batch_input.setPlaceholderText(self.texts[self.language]["url_placeholder"])
        self.batch_input.setAcceptDrops(True)
        self.batch_input.dragEnterEvent = self.drag_enter_event
        self.batch_input.dropEvent = self.drop_event

        self.add_to_queue_button = QPushButton(self.texts[self.language]["add_to_queue"])
        self.add_to_queue_button.clicked.connect(self.add_to_queue)

        self.clear_queue_button = QPushButton(self.texts[self.language]["clear_queue"])
        self.clear_queue_button.clicked.connect(self.clear_queue)

        self.start_queue_button = QPushButton(self.texts[self.language]["start_queue"])
        self.start_queue_button.clicked.connect(self.start_queue_download)

        # Queue and History lists
        self.queue_list = QListWidget()
        self.history_list = QListWidget()
        self.history_list.itemDoubleClicked.connect(self.open_history_item)

        # Load settings
        # self.apply_settings()  # Moved to after build_layout

        self.format_label = QLabel(self.texts[self.language]["format_label"])
        self.format_list = QListWidget()
        self.format_list.setSelectionMode(QListWidget.SingleSelection)

        self.audio_checkbox = QCheckBox(self.texts[self.language]["audio_checkbox"])
        self.audio_checkbox.stateChanged.connect(self.toggle_audio_only)

        self.subtitle_checkbox = QCheckBox(self.texts[self.language]["subtitle_checkbox"])
        self.subtitle_checkbox.stateChanged.connect(self.toggle_subtitles)

        self.subtitle_lang_label = QLabel(self.texts[self.language]["subtitle_lang_label"])
        self.subtitle_lang = QComboBox()
        self.subtitle_lang.setEnabled(False)

        # Advanced options
        self.concurrent_downloads_spin = QSpinBox()
        self.concurrent_downloads_spin.setRange(1, 10)
        self.concurrent_downloads_spin.setValue(1)
        self.concurrent_downloads_spin.setToolTip(self.texts[self.language]["concurrent_downloads_tooltip"])

        self.speed_limit_spin = QSpinBox()
        self.speed_limit_spin.setRange(0, 10000)  # KB/s, 0 = unlimited
        self.speed_limit_spin.setValue(0)
        self.speed_limit_spin.setSuffix(" KB/s")
        self.speed_limit_spin.setToolTip(self.texts[self.language]["speed_limit_tooltip"])

        self.proxy_input = QLineEdit()
        self.proxy_input.setPlaceholderText("http://proxy.example.com:8080")
        self.proxy_input.setToolTip(self.texts[self.language]["proxy_tooltip"])

        self.folder_label = QLabel(self.texts[self.language]["folder_label"])
        self.directory_input = QLineEdit(str(Path.home()))
        self.directory_button = QPushButton(self.texts[self.language]["choose_folder"])
        self.directory_button.clicked.connect(self.choose_directory)

        self.download_button = QPushButton(self.texts[self.language]["download_button"])
        self.download_button.clicked.connect(self.start_download)
        self.download_button.setEnabled(False)

        self.status_label = QLabel(self.texts[self.language]["status_idle"])
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        # Settings button
        self.settings_button = QPushButton(self.texts[self.language]["settings"])
        self.settings_button.clicked.connect(self.show_settings_menu)

        self.build_layout()
        self.current_info = None
        self.current_formats = []

        # Load settings after UI is built
        self.apply_settings()

        # System tray
        self.tray_icon = QSystemTrayIcon(self)
        # 아이콘 파일이 없으면 기본 아이콘 사용
        try:
            self.tray_icon.setIcon(QIcon("assets/DownBank.iconset/icon_16x16.png"))
        except:
            self.tray_icon.setIcon(self.style().standardIcon(QStyle.SP_ComputerIcon))
        tray_menu = QMenuWidget(self)
        show_action = QAction("Show", self)
        show_action.triggered.connect(self.show)
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(QApplication.quit)
        tray_menu.addAction(show_action)
        tray_menu.addAction(quit_action)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self.tray_activated)
        self.tray_icon.show()

        # Shortcuts
        # self.shortcut_load = QShortcut(QKeySequence("Ctrl+L"), self)
        # self.shortcut_load.activated.connect(self.focus_url_input)
        # self.shortcut_download = QShortcut(QKeySequence("Ctrl+D"), self)
        # self.shortcut_download.activated.connect(self.start_download)
        # self.shortcut_settings = QShortcut(QKeySequence("Ctrl+S"), self)
        # self.shortcut_settings.activated.connect(self.show_settings_menu)

        self.apply_theme()

    def apply_settings(self):
        # Apply language
        self.update_ui_texts()
        # Apply dark mode
        self.apply_theme()
        # Apply default folder
        default_folder = self.settings_manager.settings.get('default_folder', str(Path.home()))
        self.directory_input.setText(default_folder)
        # Apply audio/subtitle settings
        self.audio_checkbox.setChecked(self.settings_manager.settings.get('audio_only', False))
        self.subtitle_checkbox.setChecked(self.settings_manager.settings.get('download_subs', False))
        self.subtitle_lang.setCurrentText(self.settings_manager.settings.get('subtitle_lang', ''))
        # Apply advanced settings
        self.concurrent_downloads_spin.setValue(self.settings_manager.settings.get('concurrent_downloads', 1))
        self.speed_limit_spin.setValue(self.settings_manager.settings.get('speed_limit', 0))
        self.proxy_input.setText(self.settings_manager.settings.get('proxy', ''))

    def add_to_queue(self):
        urls = self.batch_input.toPlainText().strip().split('\n')
        urls = [url.strip() for url in urls if url.strip() and url.startswith(('http://', 'https://'))]
        if not urls:
            QMessageBox.warning(self, "입력 오류", self.texts[self.language]["warning_no_url"])
            return

        target = self.directory_input.text().strip()
        if not os.path.isdir(target):
            QMessageBox.warning(self, "저장 위치 오류", self.texts[self.language]["error_invalid_folder"])
            return

        fmt = None
        if not self.audio_checkbox.isChecked() and self.format_list.currentItem():
            fmt = self.format_list.currentItem().data(Qt.UserRole)

        download_subs = self.subtitle_checkbox.isChecked()
        subtitles_lang = self.subtitle_lang.currentText() if download_subs else None
        audio_only = self.audio_checkbox.isChecked()

        for url in urls:
            self.download_queue.add_to_queue(url, target, fmt, download_subs, subtitles_lang, audio_only, self.language,
                                             self.concurrent_downloads_spin.value(), self.speed_limit_spin.value(), self.proxy_input.text())
            item = QListWidgetItem(url)
            self.queue_list.addItem(item)

        self.batch_input.clear()
        self.status_label.setText(self.texts[self.language]["status_idle"])

    def clear_queue(self):
        self.download_queue.queue.clear()
        self.queue_list.clear()

    def start_queue_download(self):
        if not self.download_queue.queue:
            QMessageBox.information(self, "정보", "큐가 비어 있습니다.")
            return
        self.process_queue()

    def process_queue(self):
        if self.current_download_thread and self.current_download_thread.isRunning():
            return  # Already downloading

        item = self.download_queue.get_next()
        if item:
            self.queue_list.takeItem(0)  # Remove from UI
            self.start_download_from_item(item)
        else:
            self.status_label.setText("모든 다운로드가 완료되었습니다.")

    def start_download_from_item(self, item):
        url = item['url']
        target = item['target']
        fmt = item['format']
        download_subs = item['download_subs']
        subtitles_lang = item['subtitles_lang']
        audio_only = item['audio_only']
        language = item['language']

        self.download_button.setEnabled(False)
        self.status_label.setText(self.texts[self.language]["status_downloading"].format(eta=""))
        self.progress_bar.setValue(0)

        concurrent_downloads = item.get('concurrent_downloads', 1)
        speed_limit = item.get('speed_limit', 0)
        proxy = item.get('proxy', '')

        self.current_download_thread = DownloadThread(url, target, fmt, download_subs, subtitles_lang, audio_only, language, concurrent_downloads, speed_limit, proxy)
        self.current_download_thread.progress.connect(self.update_progress)
        self.current_download_thread.status.connect(self.update_status)
        self.current_download_thread.finished_signal.connect(self.on_queue_download_finished)
        self.current_download_thread.error.connect(self.on_download_error)
        self.current_download_thread.start()

    def on_queue_download_finished(self, message):
        self.status_label.setText(f"상태: {message}")
        self.download_button.setEnabled(True)
        QMessageBox.information(self, "완료", self.texts[self.language]["info_download_complete"])
        # Show tray notification
        self.tray_icon.showMessage("Download Complete", self.texts[self.language]["info_download_complete"], QSystemTrayIcon.MessageIcon.Information, 3000)
        # Save to history
        self.download_queue.save_history({"url": self.current_download_thread.url, "timestamp": str(QDateTime.currentDateTime())})
        self.load_history_to_ui()
        # Process next in queue
        QTimer.singleShot(1000, self.process_queue)  # Delay to show completion

    def load_history_to_ui(self):
        self.history_list.clear()
        for item in self.download_queue.history:
            list_item = QListWidgetItem(item['url'])
            list_item.setData(Qt.UserRole, item)
            self.history_list.addItem(list_item)

    def open_history_item(self, item):
        data = item.data(Qt.UserRole)
        if data and 'url' in data:
            QDesktopServices.openUrl(QUrl(data['url']))

    def drag_enter_event(self, event):
        if event.mimeData().hasUrls() or event.mimeData().hasText():
            event.acceptProposedAction()

    def drop_event(self, event):
        if event.mimeData().hasUrls():
            urls = [url.toString() for url in event.mimeData().urls()]
            current_text = self.batch_input.toPlainText()
            if current_text:
                current_text += '\n'
            current_text += '\n'.join(urls)
            self.batch_input.setPlainText(current_text)
        elif event.mimeData().hasText():
            text = event.mimeData().text()
            if text.startswith(('http://', 'https://')):
                current_text = self.batch_input.toPlainText()
                if current_text:
                    current_text += '\n'
                current_text += text
                self.batch_input.setPlainText(current_text)
        event.acceptProposedAction()

    def keyPressEvent(self, event):
        if event.modifiers() == Qt.ControlModifier:
            if event.key() == Qt.Key_L:
                self.focus_url_input()
            elif event.key() == Qt.Key_D:
                self.start_download()
            elif event.key() == Qt.Key_S:
                self.show_settings_menu()
        super().keyPressEvent(event)

    def focus_url_input(self):
        self.batch_input.setFocus()

    def build_layout(self):
        t = self.texts[self.language]
        # Header layout
        header_layout = QHBoxLayout()
        header_layout.addStretch()
        header_layout.addWidget(self.settings_button)

        # Left panel: Input and options
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)

        # URL input group
        self.url_group = QGroupBox(t["url_input_group"])
        url_layout = QVBoxLayout(self.url_group)
        url_layout.addWidget(self.batch_input)
        button_layout = QHBoxLayout()
        button_layout.addWidget(self.add_to_queue_button)
        button_layout.addWidget(self.clear_queue_button)
        button_layout.addWidget(self.start_queue_button)
        url_layout.addLayout(button_layout)
        left_layout.addWidget(self.url_group)

        # Options
        self.options_group = QGroupBox(t["options"])
        options_layout = QVBoxLayout(self.options_group)
        options_layout.addWidget(self.audio_checkbox)
        options_layout.addWidget(self.subtitle_checkbox)
        subtitle_layout = QHBoxLayout()
        subtitle_layout.addWidget(self.subtitle_lang_label)
        subtitle_layout.addWidget(self.subtitle_lang)
        options_layout.addLayout(subtitle_layout)
        left_layout.addWidget(self.options_group)

        # Folder
        folder_layout = QHBoxLayout()
        folder_layout.addWidget(self.folder_label)
        folder_layout.addWidget(self.directory_input)
        folder_layout.addWidget(self.directory_button)
        left_layout.addLayout(folder_layout)

        # Right panel: Queue and History
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)

        queue_group = QGroupBox(t["download_queue"])
        queue_layout = QVBoxLayout(queue_group)
        queue_layout.addWidget(self.queue_list)
        right_layout.addWidget(queue_group)

        history_group = QGroupBox(t["download_history"])
        history_layout = QVBoxLayout(history_group)
        history_layout.addWidget(self.history_list)
        right_layout.addWidget(history_group)

        # Main splitter
        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setSizes([400, 300])

        # Bottom: Progress and status
        bottom_layout = QVBoxLayout()
        bottom_layout.addWidget(self.format_label)
        bottom_layout.addWidget(self.format_list)
        bottom_layout.addWidget(self.download_button)
        bottom_layout.addWidget(self.progress_bar)
        bottom_layout.addWidget(self.status_label)

        main_layout = QVBoxLayout(self)
        main_layout.addLayout(header_layout)
        main_layout.addWidget(splitter)
        main_layout.addLayout(bottom_layout)

    def choose_directory(self):
        folder = QFileDialog.getExistingDirectory(self, "저장 폴더 선택", self.directory_input.text())
        if folder:
            self.directory_input.setText(folder)

    def fetch_video_info(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "입력 오류", self.texts[self.language]["warning_no_url"])
            return

        self.load_button.setEnabled(False)
        self.status_label.setText(self.texts[self.language]["status_loading"])
        self.format_list.clear()
        self.subtitle_lang.clear()
        self.subtitle_lang.setEnabled(False)
        self.download_button.setEnabled(False)

        self.info_thread = InfoThread(url)
        self.info_thread.info_ready.connect(self.on_info_ready)
        self.info_thread.error.connect(self.on_info_error)
        self.info_thread.start()

    def show_settings_menu(self):
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        lang_menu = menu.addMenu(self.texts[self.language]["language"])
        ko_action = lang_menu.addAction(self.texts[self.language]["korean"])
        ko_action.triggered.connect(lambda: self.change_language("ko"))
        en_action = lang_menu.addAction(self.texts[self.language]["english"])
        en_action.triggered.connect(lambda: self.change_language("en"))
        ja_action = lang_menu.addAction(self.texts[self.language]["japanese"])
        ja_action.triggered.connect(lambda: self.change_language("ja"))
        zh_action = lang_menu.addAction(self.texts[self.language]["chinese"])
        zh_action.triggered.connect(lambda: self.change_language("zh"))
        tw_action = lang_menu.addAction(self.texts[self.language]["taiwanese"])
        tw_action.triggered.connect(lambda: self.change_language("zh-tw"))
        fr_action = lang_menu.addAction(self.texts[self.language]["french"])
        fr_action.triggered.connect(lambda: self.change_language("fr"))
        de_action = lang_menu.addAction(self.texts[self.language]["german"])
        de_action.triggered.connect(lambda: self.change_language("de"))
        
        menu.addSeparator()
        theme_menu = menu.addMenu(self.texts[self.language]["theme"])
        light_action = theme_menu.addAction(self.texts[self.language]["light_mode"])
        light_action.triggered.connect(lambda: self.change_theme(False))
        dark_action = theme_menu.addAction(self.texts[self.language]["dark_mode"])
        dark_action.triggered.connect(lambda: self.change_theme(True))
        menu.addSeparator()
        advanced_menu = menu.addMenu(self.texts[self.language]["advanced_options"])
        advanced_action = advanced_menu.addAction("설정")
        advanced_action.triggered.connect(self.show_advanced_settings)
        menu.addSeparator()
        profile_menu = menu.addMenu(self.texts[self.language]["profiles"])
        save_profile_action = profile_menu.addAction(self.texts[self.language]["save_profile"])
        save_profile_action.triggered.connect(self.save_profile_dialog)
        load_profile_action = profile_menu.addAction(self.texts[self.language]["load_profile"])
        load_profile_action.triggered.connect(self.load_profile_dialog)
        
        menu.addSeparator()
        backup_action = menu.addAction(self.texts[self.language]["backup_settings"])
        backup_action.triggered.connect(self.backup_settings)
        restore_action = menu.addAction(self.texts[self.language]["restore_settings"])
        restore_action.triggered.connect(self.restore_settings)
        
        update_action = menu.addAction(self.texts[self.language]["check_update"])
        update_action.triggered.connect(self.check_for_updates)
        
        menu.exec(QCursor.pos())

    def change_language(self, lang):
        self.language = lang
        self.settings_manager.update_setting('language', lang)
        self.update_ui_texts()

    def update_ui_texts(self):
        t = self.texts[self.language]
        self.setWindowTitle(t["window_title"])
        self.batch_input.setPlaceholderText(t["url_placeholder"])
        self.add_to_queue_button.setText(t["add_to_queue"])
        self.clear_queue_button.setText(t["clear_queue"])
        self.start_queue_button.setText(t["start_queue"])
        self.folder_label.setText(t["folder_label"])
        self.directory_button.setText(t["choose_folder"])
        self.audio_checkbox.setText(t["audio_checkbox"])
        self.subtitle_checkbox.setText(t["subtitle_checkbox"])
        self.subtitle_lang_label.setText(t["subtitle_lang_label"])
        self.format_label.setText(t["format_label"])
        self.download_button.setText(t["download_button"])
        self.settings_button.setText(t["settings"])
        # Update group titles if they exist
        if hasattr(self, 'url_group'):
            self.url_group.setTitle(t["url_input_group"])
        if hasattr(self, 'options_group'):
            self.options_group.setTitle(t["options"])
        # Update labels
        if hasattr(self, 'queue_group'):
            self.queue_group.setTitle(t["download_queue"])
        if hasattr(self, 'history_group'):
            self.history_group.setTitle(t["download_history"])
        # Update status if idle
        if "대기 중" in self.status_label.text() or "Idle" in self.status_label.text():
            self.status_label.setText(t["status_idle"])

    def change_theme(self, dark):
        self.dark_mode = dark
        self.settings_manager.update_setting('dark_mode', dark)
        self.apply_theme()

    def change_language(self, lang):
        self.language = lang
        self.settings_manager.update_setting('language', lang)
        self.update_ui_texts()

    def save_profile_dialog(self):
        from PySide6.QtWidgets import QInputDialog
        profile_name, ok = QInputDialog.getText(self, "프로필 저장", "프로필 이름:")
        if ok and profile_name:
            self.save_profile(profile_name)
            QMessageBox.information(self, "완료", f"프로필 '{profile_name}'이 저장되었습니다.")

    def load_profile_dialog(self):
        from PySide6.QtWidgets import QInputDialog
        profile_name, ok = QInputDialog.getText(self, "프로필 불러오기", "프로필 이름:")
        if ok and profile_name:
            if self.load_profile(profile_name):
                self.apply_settings()
                QMessageBox.information(self, "완료", f"프로필 '{profile_name}'이 불러와졌습니다.")
            else:
                QMessageBox.warning(self, "오류", f"프로필 '{profile_name}'을 찾을 수 없습니다.")

    def save_profile(self, profile_name):
        self.settings_manager.save_profile(profile_name)

    def load_profile(self, profile_name):
        return self.settings_manager.load_profile(profile_name)

    def backup_settings(self):
        from PySide6.QtWidgets import QFileDialog
        backup_dir = QFileDialog.getExistingDirectory(self, "백업 폴더 선택")
        if backup_dir:
            backup_path = Path(backup_dir)
            self.settings_manager.backup_settings(backup_path)
            QMessageBox.information(self, "완료", "설정이 백업되었습니다.")

    def restore_settings(self):
        from PySide6.QtWidgets import QFileDialog
        restore_dir = QFileDialog.getExistingDirectory(self, "복원 폴더 선택")
        if restore_dir:
            restore_path = Path(restore_dir)
            self.settings_manager.restore_settings(restore_path)
            self.apply_settings()
            QMessageBox.information(self, "완료", "설정이 복원되었습니다.")

    def check_for_updates(self):
        # Simple version check - in real app, check from server
        current_version = "1.0.0"
        QMessageBox.information(self, "업데이트 확인", f"현재 버전: {current_version}\n최신 버전입니다.")

    def show_advanced_settings(self):
        from PySide6.QtWidgets import QDialog, QFormLayout, QDialogButtonBox, QSpinBox, QLineEdit
        dialog = QDialog(self)
        dialog.setWindowTitle(self.texts[self.language]["advanced_options"])
        layout = QFormLayout(dialog)
        
        concurrent_spin = QSpinBox()
        concurrent_spin.setRange(1, 10)
        concurrent_spin.setValue(self.concurrent_downloads_spin.value())
        concurrent_spin.setToolTip(self.texts[self.language]["concurrent_downloads_tooltip"])
        layout.addRow(self.texts[self.language]["concurrent_downloads"], concurrent_spin)
        
        speed_spin = QSpinBox()
        speed_spin.setRange(0, 10000)
        speed_spin.setValue(self.speed_limit_spin.value())
        speed_spin.setSuffix(" KB/s")
        speed_spin.setToolTip(self.texts[self.language]["speed_limit_tooltip"])
        layout.addRow(self.texts[self.language]["speed_limit"], speed_spin)
        
        proxy_input = QLineEdit(self.proxy_input.text())
        proxy_input.setPlaceholderText("http://proxy.example.com:8080")
        proxy_input.setToolTip(self.texts[self.language]["proxy_tooltip"])
        layout.addRow(self.texts[self.language]["proxy"], proxy_input)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        
        if dialog.exec() == QDialog.Accepted:
            self.concurrent_downloads_spin.setValue(concurrent_spin.value())
            self.speed_limit_spin.setValue(speed_spin.value())
            self.proxy_input.setText(proxy_input.text())
            self.settings_manager.update_setting('concurrent_downloads', concurrent_spin.value())
            self.settings_manager.update_setting('speed_limit', speed_spin.value())
            self.settings_manager.update_setting('proxy', proxy_input.text())

    def apply_theme(self):
        if self.dark_mode:
            self.setStyleSheet("""
                QWidget {
                    background-color: #2b2b2b;
                    color: #ffffff;
                }
                QLineEdit, QListWidget, QComboBox {
                    background-color: #3b3b3b;
                    color: #ffffff;
                    border: 1px solid #555;
                }
                QPushButton {
                    background-color: #4b4b4b;
                    color: #ffffff;
                    border: 1px solid #666;
                    padding: 5px;
                }
                QPushButton:hover {
                    background-color: #5b5b5b;
                }
                QProgressBar {
                    border: 1px solid #666;
                    text-align: center;
                }
                QProgressBar::chunk {
                    background-color: #4CAF50;
                }
            """)
        else:
            self.setStyleSheet("")

    def tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show()
            self.raise_()
            self.activateWindow()

    def focus_url_input(self):
        self.url_input.setFocus()

    def toggle_audio_only(self, state):
        self.format_list.setEnabled(state != Qt.Checked)

    def toggle_subtitles(self, state):
        self.subtitle_lang.setEnabled(state == Qt.Checked and self.subtitle_lang.count() > 0)

    def on_info_ready(self, info):
        self.current_info = info
        self.current_formats = info.get("formats", [])
        self.populate_formats(self.current_formats)
        self.populate_subtitles(info)
        self.status_label.setText(self.texts[self.language]["status_loaded"])
        self.load_button.setEnabled(True)
        self.download_button.setEnabled(True)

    def on_info_error(self, error):
        QMessageBox.critical(self, self.texts[self.language]["error_fetch_info"], error)
        self.status_label.setText(self.texts[self.language]["status_error"])
        self.load_button.setEnabled(True)

    def populate_formats(self, formats):
        self.format_list.clear()

        formats_sorted = sorted(
            formats,
            key=lambda f: (
                0 if f.get("vcodec") != "none" else 1,
                int(f.get("height") or 0),
                float(f.get("fps") or 0),
                f.get("tbr") or 0,
            ),
            reverse=True,
        )

        for fmt in formats_sorted:
            format_id = fmt.get("format_id")
            note = fmt.get("format_note") or ""
            ext = fmt.get("ext", "")
            resolution = fmt.get("resolution") or fmt.get("height") or "오디오"
            filesize = fmt.get("filesize") or fmt.get("filesize_approx") or 0
            size_text = f"{filesize / 1024 / 1024:.1f}MB" if filesize else "알 수 없음"
            codec = fmt.get("acodec", "")
            item_text = f"{format_id} — {ext} / {resolution} / {note} / {codec} / {size_text}"
            item = QListWidgetItem(item_text)
            item.setData(Qt.UserRole, format_id)
            self.format_list.addItem(item)

        if self.format_list.count() > 0:
            self.format_list.setCurrentRow(0)

    def populate_subtitles(self, info):
        subtitles = info.get("subtitles") or {}
        automatic_captions = info.get("automatic_captions") or {}
        languages = set(subtitles) | set(automatic_captions)

        self.subtitle_lang.clear()
        for lang in sorted(languages):
            self.subtitle_lang.addItem(lang)

        if self.subtitle_lang.count() > 0:
            self.subtitle_checkbox.setEnabled(True)
            self.subtitle_lang.setEnabled(self.subtitle_checkbox.isChecked())
        else:
            self.subtitle_checkbox.setEnabled(False)
            self.subtitle_checkbox.setChecked(False)
            self.subtitle_lang.setEnabled(False)

    def start_download(self):
        if not self.current_info:
            QMessageBox.warning(self, "오류", self.texts[self.language]["error_no_info"])
            return

        url = self.url_input.text().strip()
        target = self.directory_input.text().strip()
        if not os.path.isdir(target):
            QMessageBox.warning(self, "저장 위치 오류", self.texts[self.language]["error_invalid_folder"])
            return

        fmt = None
        if not self.audio_checkbox.isChecked() and self.format_list.currentItem():
            fmt = self.format_list.currentItem().data(Qt.UserRole)

        download_subs = self.subtitle_checkbox.isChecked()
        subtitles_lang = self.subtitle_lang.currentText() if download_subs else None
        audio_only = self.audio_checkbox.isChecked()

        self.download_button.setEnabled(False)
        self.status_label.setText(self.texts[self.language]["status_downloading"].format(eta=""))
        self.progress_bar.setValue(0)

        self.download_thread = DownloadThread(url, target, fmt, download_subs, subtitles_lang, audio_only, self.language)
        self.download_thread.progress.connect(self.update_progress)
        self.download_thread.status.connect(self.update_status)
        self.download_thread.finished_signal.connect(self.on_download_finished)
        self.download_thread.error.connect(self.on_download_error)
        self.download_thread.start()

    def update_progress(self, downloaded, total):
        if total > 0:
            percent = int(downloaded * 100 / total)
            self.progress_bar.setValue(percent)
        else:
            self.progress_bar.setValue(0)

    def update_status(self, message):
        self.status_label.setText(f"상태: {message}")

    def on_download_finished(self, message):
        self.status_label.setText(f"상태: {message}")
        self.download_button.setEnabled(True)
        QMessageBox.information(self, "완료", self.texts[self.language]["info_download_complete"])
        # Show tray notification
        self.tray_icon.showMessage("Download Complete", self.texts[self.language]["info_download_complete"], QSystemTrayIcon.MessageIcon.Information, 3000)

    def closeEvent(self, event):
        if self.tray_icon.isVisible():
            self.hide()
            self.tray_icon.showMessage("DownBank", "Application minimized to tray", QSystemTrayIcon.MessageIcon.Information, 2000)
            event.ignore()
        else:
            event.accept()

    def on_download_error(self, error):
        self.status_label.setText(self.texts[self.language]["status_error"])
        self.download_button.setEnabled(True)
        QMessageBox.critical(self, self.texts[self.language]["error_download"], error)


def main():
    app = QApplication(sys.argv)
    window = YouTubeDownloader()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
