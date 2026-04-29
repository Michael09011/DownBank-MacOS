import os
import sys
import json
import shutil
from pathlib import Path

import yt_dlp
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)


class DownloadThread(QThread):
    progress = Signal(int)
    finished = Signal(str)
    error = Signal(str)
    formats_fetched = Signal(list)  # Signal to emit available formats

    def __init__(self, url: str, target_folder: str, format_id: str, audio_only: bool, subtitles: bool, subtitle_lang: str):
        super().__init__()
        self.url = url
        self.target_folder = target_folder
        self.format_id = format_id
        self.audio_only = audio_only
        self.subtitles = subtitles
        self.subtitle_lang = subtitle_lang

    def _progress_hook(self, d):
        if d.get('status') == 'downloading':
            total_bytes = d.get('total_bytes') or d.get('total_bytes_estimate')
            downloaded_bytes = d.get('downloaded_bytes', 0)
            if total_bytes and downloaded_bytes is not None:
                try:
                    progress = int(downloaded_bytes / total_bytes * 100)
                except ZeroDivisionError:
                    progress = 0
                self.progress.emit(min(max(progress, 0), 100))

    def _find_ffmpeg_directory(self):
        ffmpeg = shutil.which('ffmpeg')
        ffprobe = shutil.which('ffprobe')
        if ffmpeg and ffprobe:
            return os.path.dirname(ffmpeg)

        common_dirs = [
            '/opt/homebrew/bin',
            '/usr/local/bin',
            '/usr/bin',
            '/usr/local/opt/ffmpeg/bin',
        ]
        for base in common_dirs:
            ffmpeg_path = os.path.join(base, 'ffmpeg')
            ffprobe_path = os.path.join(base, 'ffprobe')
            if os.path.isfile(ffmpeg_path) and os.access(ffmpeg_path, os.X_OK) and os.path.isfile(ffprobe_path) and os.access(ffprobe_path, os.X_OK):
                return base
        return None

    def fetch_formats(self):
        try:
            with yt_dlp.YoutubeDL({'quiet': True}) as ydl:
                info = ydl.extract_info(self.url, download=False)
                formats = []
                seen_formats = set()
                seen_descriptions = set()
                for f in info.get('formats', []):
                    # mp4 포맷만 허용
                    if f.get('format_note') and f.get('ext') == 'mp4':
                        format_id = str(f.get('format_id'))
                        desc = f"{f.get('format_note', '').strip()} - {f.get('ext', '').strip()} - {f.get('resolution', '').strip()}"
                        if format_id in seen_formats or desc in seen_descriptions:
                            continue
                        seen_formats.add(format_id)
                        seen_descriptions.add(desc)
                        formats.append({
                            'id': format_id,
                            'desc': desc
                        })
                self.formats_fetched.emit(formats)
        except Exception as exc:
            self.error.emit(f"포맷 가져오기 실패: {str(exc)}")

    def run(self):
        try:
            if not os.path.isdir(self.target_folder):
                raise FileNotFoundError('저장 폴더를 선택해주세요.')

            ydl_opts = {
                'outtmpl': os.path.join(self.target_folder, '%(title)s.%(ext)s'),
                'progress_hooks': [self._progress_hook],
                'quiet': True,
            }

            if self.audio_only:
                ffmpeg_dir = self._find_ffmpeg_directory()
                if not ffmpeg_dir:
                    raise EnvironmentError(
                        'ffprobe와 ffmpeg를 찾을 수 없습니다. Homebrew로 설치하거나 ffmpeg/ffprobe가 포함된 디렉터리를 PATH에 추가하세요.'
                    )
                ydl_opts['ffmpeg_location'] = ffmpeg_dir
                ydl_opts['format'] = 'bestaudio/best'
                ydl_opts['postprocessors'] = [
                    {
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': 'mp3',
                        'preferredquality': '192',
                    }
                ]
            else:
                # 선택한 비디오 포맷과 최고 품질 오디오를 결합
                # mp4로만 출력되도록 설정
                ffmpeg_dir = self._find_ffmpeg_directory()
                if ffmpeg_dir:
                    ydl_opts['ffmpeg_location'] = ffmpeg_dir
                ydl_opts['merge_output_format'] = 'mp4'
                if self.format_id:
                    ydl_opts['format'] = f"{self.format_id}+bestaudio/best"
                else:
                    ydl_opts['format'] = 'bestvideo[ext=mp4]+bestaudio/best[ext=m4a]/best[ext=mp4]'

            if self.subtitles:
                ydl_opts['writesubtitles'] = True
                ydl_opts['writeautomaticsub'] = True
                ydl_opts['subtitleslangs'] = [self.subtitle_lang]
                ydl_opts['subtitlesformat'] = 'best'

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([self.url])

            self.finished.emit('다운로드가 완료되었습니다.')
        except Exception as exc:
            self.error.emit(str(exc))


class DownBankApp(QWidget):
    CONFIG_PATH = Path.home() / '.downbank_config.json'

    def __init__(self):
        super().__init__()
        self.setWindowTitle('DownBank')
        self.setFixedSize(600, 380)  # Increased size for new elements

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText('다운로드할 URL을 입력하세요')

        self.fetch_formats_button = QPushButton('포맷 가져오기')
        self.fetch_formats_button.clicked.connect(self.fetch_formats)

        self.folder_input = QLineEdit(str(Path.home()))
        self.folder_input.setReadOnly(True)

        self.choose_button = QPushButton('폴더 선택')
        self.choose_button.clicked.connect(self.choose_folder)

        self.format_combo = QComboBox()
        self.format_combo.setEnabled(False)  # Enable after fetching formats

        self.audio_checkbox = QCheckBox('MP3로 다운로드')
        self.audio_checkbox.toggled.connect(self.on_audio_toggled)

        self.subtitle_checkbox = QCheckBox('자막 포함')
        self.subtitle_checkbox.toggled.connect(self.on_subtitle_toggled)

        self.subtitle_lang_combo = QComboBox()
        self.subtitle_lang_combo.addItems(['ko', 'en', 'ja', 'zh', 'es', 'fr', 'de', 'it', 'pt', 'ru'])
        self.subtitle_lang_combo.setEnabled(False)  # Enable when subtitles checked

        self.download_button = QPushButton('다운로드 시작')
        self.download_button.clicked.connect(self.start_download)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)

        self.load_settings()

        url_layout = QHBoxLayout()
        url_layout.addWidget(QLabel('URL'))
        url_layout.addWidget(self.url_input)
        url_layout.addWidget(self.fetch_formats_button)

        folder_layout = QHBoxLayout()
        folder_layout.addWidget(self.folder_input)
        folder_layout.addWidget(self.choose_button)

        format_layout = QHBoxLayout()
        format_layout.addWidget(QLabel('화질 선택:'))
        format_layout.addWidget(self.format_combo)

        options_layout = QHBoxLayout()
        options_layout.addWidget(self.audio_checkbox)
        options_layout.addWidget(self.subtitle_checkbox)
        options_layout.addWidget(QLabel('자막 언어:'))
        options_layout.addWidget(self.subtitle_lang_combo)

        main_layout = QVBoxLayout(self)
        main_layout.addLayout(url_layout)
        main_layout.addWidget(QLabel('저장 위치'))
        main_layout.addLayout(folder_layout)
        main_layout.addLayout(format_layout)
        main_layout.addLayout(options_layout)
        main_layout.addWidget(self.download_button)
        main_layout.addWidget(self.progress_bar)

        self.download_thread = None

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, '저장 폴더 선택', self.folder_input.text())
        if folder:
            self.folder_input.setText(folder)
            self.save_settings()

    def load_settings(self):
        try:
            if self.CONFIG_PATH.exists():
                with open(self.CONFIG_PATH, 'r', encoding='utf-8') as config_file:
                    data = json.load(config_file)
                folder = data.get('download_folder', str(Path.home()))
                if os.path.isdir(folder):
                    self.folder_input.setText(folder)
        except Exception:
            pass

    def save_settings(self):
        try:
            data = {
                'download_folder': self.folder_input.text().strip() or str(Path.home())
            }
            with open(self.CONFIG_PATH, 'w', encoding='utf-8') as config_file:
                json.dump(data, config_file, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def on_audio_toggled(self, checked: bool):
        self.format_combo.setEnabled(not checked)

    def on_subtitle_toggled(self, checked: bool):
        self.subtitle_lang_combo.setEnabled(checked)

    def fetch_formats(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, '오류', 'URL을 입력하세요.')
            return

        self.fetch_formats_button.setEnabled(False)
        self.download_thread = DownloadThread(url, '', '', False, False, '')
        self.download_thread.formats_fetched.connect(self.on_formats_fetched)
        self.download_thread.error.connect(self.on_fetch_error)
        self.download_thread.fetch_formats()

    def on_formats_fetched(self, formats):
        self.format_combo.clear()
        for fmt in formats:
            self.format_combo.addItem(fmt['desc'], fmt['id'])
        self.format_combo.setEnabled(True)
        self.fetch_formats_button.setEnabled(True)

    def on_fetch_error(self, message: str):
        self.fetch_formats_button.setEnabled(True)
        QMessageBox.critical(self, '오류', message)

    def start_download(self):
        url = self.url_input.text().strip()
        folder = self.folder_input.text().strip()
        format_id = self.format_combo.currentData()
        audio_only = self.audio_checkbox.isChecked()
        subtitles = self.subtitle_checkbox.isChecked()
        subtitle_lang = self.subtitle_lang_combo.currentText() if subtitles else ''

        if not url:
            QMessageBox.warning(self, '오류', 'URL을 입력하세요.')
            return

        if not os.path.isdir(folder):
            QMessageBox.warning(self, '오류', '유효한 저장 폴더를 선택하세요.')
            return

        if not audio_only and not format_id:
            QMessageBox.warning(self, '오류', '화질을 선택하세요.')
            return

        self.download_button.setEnabled(False)
        self.progress_bar.setValue(0)

        self.download_thread = DownloadThread(url, folder, format_id, audio_only, subtitles, subtitle_lang)
        self.download_thread.progress.connect(self.progress_bar.setValue)
        self.download_thread.finished.connect(self.on_finished)
        self.download_thread.error.connect(self.on_error)
        self.download_thread.start()

    def on_finished(self, message: str):
        self.download_button.setEnabled(True)
        QMessageBox.information(self, '완료', message)

    def on_error(self, message: str):
        self.download_button.setEnabled(True)
        QMessageBox.critical(self, '오류', message)


def main():
    app = QApplication(sys.argv)
    window = DownBankApp()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
