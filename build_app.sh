#!/bin/zsh
set -e
setopt nonomatch
python3 -m pip install -r requirements.txt
python3 -m pip install pyinstaller
python3 -m PyInstaller --noconfirm --clean DownBank.spec

# Create DMG installer
if [ -d "dist/DownBank.app" ]; then
    rm -f dist/DownBank-Installer.dmg dist/rw.*.DownBank-Installer.dmg
    create-dmg \
        --volname "DownBank Installer" \
        --volicon "assets/DownBank.icns" \
        --window-pos 200 120 \
        --window-size 800 400 \
        --icon-size 100 \
        --icon "DownBank.app" 200 190 \
        --hide-extension "DownBank.app" \
        --app-drop-link 600 185 \
        "dist/DownBank-Installer.dmg" \
        "dist/DownBank.app"
fi
