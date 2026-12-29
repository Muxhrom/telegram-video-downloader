#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$root"
python="$(printenv TVD_PYTHON || true)"
if [[ -z "$python" ]]; then python="$root/.venv/bin/python"; fi
[[ -x "$python" ]] || { echo 'Use CPython 3.11–3.13 in an isolated virtualenv; set TVD_PYTHON.' >&2; exit 2; }
"$python" -c 'import sys; assert (3, 11) <= sys.version_info[:2] <= (3, 13), sys.version'
[[ "$(uname -m)" = x86_64 ]] || { echo 'This distribution build targets x86_64 Linux.' >&2; exit 2; }
output="$(printenv TVD_BUILD_DIR || true)"
if [[ -z "$output" ]]; then output="$root/work/linux-build"; fi
mkdir -p "$output"
output="$(realpath "$output")"
version="$("$python" -c 'from telegram_video_downloader import __version__; print(__version__)')"
export QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1
"$python" -m pytest --basetemp "$output/pytest" -p no:cacheprovider
"$python" -m PyInstaller --onedir --noconfirm --clean \
    --name telegram-video-downloader \
    --collect-all qtawesome --collect-submodules python_socks \
    --copy-metadata keyring --hidden-import keyring.backends.SecretService \
    --hidden-import keyring.backends.kwallet \
    --collect-submodules secretstorage --collect-submodules jeepney \
    --add-data "$root/assets/app-icon.png:assets" \
    --distpath "$output/dist" --workpath "$output/work" --specpath "$output/spec" \
    "$root/run.py"
package="$output/dist/telegram-video-downloader"
cp "$root/docs/LINUX.md" "$package/README-Linux.md"
cp "$root/THIRD_PARTY_NOTICES.md" "$package/THIRD_PARTY_NOTICES.md"
cp "$root/assets/app-icon.png" "$package/telegram-video-downloader.png"
"$package/telegram-video-downloader" --version
"$package/telegram-video-downloader" --self-test
archive="$output/telegram-video-downloader-$version-linux-x86_64.tar.gz"
tar --sort=name --owner=0 --group=0 --numeric-owner -czf "$archive" -C "$output/dist" telegram-video-downloader
(cd "$output" && sha256sum "$(basename "$archive")" > "$(basename "$archive").sha256")
echo "$archive"
