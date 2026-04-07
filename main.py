import os
import sys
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

    def __init__(self, url: str, target_folder: str, format_option: str, audio_only: bool, subtitles: bool):
        super().__init__()
        self.url = url
        self.target_folder = target_folder
        self.format_option = format_option
        self.audio_only = audio_only
        self.subtitles = subtitles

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
                ydl_opts['format'] = 'bestaudio/best'
                ydl_opts['postprocessors'] = [
                    {
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': 'mp3',
                        'preferredquality': '192',
                    }
                ]
            else:
                ydl_opts['format'] = self._get_format_option(self.format_option)

            if self.subtitles:
                ydl_opts['writesubtitles'] = True
                ydl_opts['writeautomaticsub'] = True
                ydl_opts['subtitleslangs'] = ['ko']
                ydl_opts['subtitlesformat'] = 'best'

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([self.url])

            self.finished.emit('다운로드가 완료되었습니다.')
        except Exception as exc:
            self.error.emit(str(exc))

    def _progress_hook(self, status):
        if status.get('status') == 'downloading':
            total_bytes = status.get('total_bytes') or status.get('total_bytes_estimate') or 0
            downloaded_bytes = status.get('downloaded_bytes') or 0
            if total_bytes > 0:
                percent = int(downloaded_bytes * 100 / total_bytes)
                self.progress.emit(percent)

    def _get_format_option(self, option: str) -> str:
        if option == '최고 화질':
            return 'bestvideo+bestaudio/best'
        if option == '1080p':
            return 'bestvideo[height<=1080]+bestaudio/best'
        if option == '720p':
            return 'bestvideo[height<=720]+bestaudio/best'
        if option == '480p':
            return 'bestvideo[height<=480]+bestaudio/best'
        if option == '360p':
            return 'bestvideo[height<=360]+bestaudio/best'
        return 'bestvideo+bestaudio/best'


class DownBankApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('DownBank')
        self.setFixedSize(520, 320)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText('다운로드할 URL을 입력하세요')

        self.folder_input = QLineEdit(str(Path.home()))
        self.folder_input.setReadOnly(True)

        self.choose_button = QPushButton('폴더 선택')
        self.choose_button.clicked.connect(self.choose_folder)

        self.quality_combo = QComboBox()
        self.quality_combo.addItems(['최고 화질', '1080p', '720p', '480p', '360p'])

        self.audio_checkbox = QCheckBox('MP3로 다운로드')
        self.audio_checkbox.toggled.connect(self.on_audio_toggled)

        self.subtitle_checkbox = QCheckBox('자막 포함')

        self.download_button = QPushButton('다운로드 시작')
        self.download_button.clicked.connect(self.start_download)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)

        url_layout = QVBoxLayout()
        url_layout.addWidget(QLabel('URL'))
        url_layout.addWidget(self.url_input)

        folder_layout = QHBoxLayout()
        folder_layout.addWidget(self.folder_input)
        folder_layout.addWidget(self.choose_button)

        options_layout = QHBoxLayout()
        options_layout.addWidget(QLabel('화질 선택:'))
        options_layout.addWidget(self.quality_combo)
        options_layout.addWidget(self.audio_checkbox)
        options_layout.addWidget(self.subtitle_checkbox)

        main_layout = QVBoxLayout(self)
        main_layout.addLayout(url_layout)
        main_layout.addWidget(QLabel('저장 위치'))
        main_layout.addLayout(folder_layout)
        main_layout.addLayout(options_layout)
        main_layout.addWidget(self.download_button)
        main_layout.addWidget(self.progress_bar)

        self.download_thread = None

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, '저장 폴더 선택', self.folder_input.text())
        if folder:
            self.folder_input.setText(folder)

    def on_audio_toggled(self, checked: bool):
        self.quality_combo.setEnabled(not checked)

    def start_download(self):
        url = self.url_input.text().strip()
        folder = self.folder_input.text().strip()
        quality = self.quality_combo.currentText()
        audio_only = self.audio_checkbox.isChecked()
        subtitles = self.subtitle_checkbox.isChecked()

        if not url:
            QMessageBox.warning(self, '오류', 'URL을 입력하세요.')
            return

        if not os.path.isdir(folder):
            QMessageBox.warning(self, '오류', '유효한 저장 폴더를 선택하세요.')
            return

        self.download_button.setEnabled(False)
        self.progress_bar.setValue(0)

        self.download_thread = DownloadThread(url, folder, quality, audio_only, subtitles)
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
