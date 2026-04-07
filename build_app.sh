#!/bin/zsh
set -e
python3 -m pip install -r requirements.txt
python3 -m pip install pyinstaller
python3 -m PyInstaller --noconfirm --clean DownBank.spec
