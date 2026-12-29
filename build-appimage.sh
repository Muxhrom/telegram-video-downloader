#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$root"
[[ "$(uname -m)" == x86_64 && "$(uname -s)" == Linux ]] || { echo 'Linux x86_64 required.' >&2; exit 2; }
output="$(printenv TVD_BUILD_DIR || true)"
if [[ -z "$output" ]]; then output="$root/work/linux-build"; fi
mkdir -p "$output"
output="$(realpath "$output")"
payload="$output/dist/telegram-video-downloader"
[[ -x "$payload/telegram-video-downloader" ]] || { echo 'Build the Linux onedir distribution with build-linux.sh first.' >&2; exit 2; }
payload="$(realpath "$payload")"
version="$("$payload/telegram-video-downloader" --version)"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+([A-Za-z0-9.-]+)?$ ]] || { echo 'Invalid distribution version.' >&2; exit 2; }
tool="$(printenv TVD_APPIMAGETOOL || true)"
if [[ -z "$tool" ]]; then tool="$output/appimagetool-1.9.1-x86_64.AppImage"; fi
# GitHub's official expanded assets lists this SHA-256 for appimagetool 1.9.1.
tool_sha=ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0
if [[ ! -f "$tool" ]]; then
    curl --fail --location --proto '=https' --proto-redir '=https' --retry 3 -o "$tool.part" https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage
    printf '%s  %s\n' "$tool_sha" "$tool.part" | sha256sum -c -
    mv -- "$tool.part" "$tool"
fi
printf '%s  %s\n' "$tool_sha" "$tool" | sha256sum -c -
chmod u+x "$tool"
stage="$(mktemp -d "$output/appimage.XXXXXXXX")"
trap 'rm -rf -- "$stage"' EXIT
runtime="$stage/runtime"
# Use the exact embedded runtime from the verified official tool; this avoids
# an unpinned network download at build time. Verify type, offset, squashfs,
# runtime SHA-256 and that no update/signing metadata can be inherited.
python3 - "$tool" "$runtime" <<'PY'
import hashlib
import pathlib
import subprocess
import sys
tool, runtime = map(pathlib.Path, sys.argv[1:])
offset = int(subprocess.check_output([str(tool), "--appimage-offset"]))
assert offset == 944632
with tool.open("rb") as f:
    blob = f.read(offset)
    assert blob[:4] == b"\x7fELF" and blob[8:11] == b"AI\x02"
    assert f.read(4) == b"hsqs"
assert hashlib.sha256(blob).hexdigest() == "d30a3ba1388ef57be73faabf606e0d326682f48c87f666106a3c8d6b35b58b4f"
for start, length in [(0xe3910, 0x400), (0xe3d10, 0x400), (0xe4110, 0x2000)]:
    assert not any(blob[start:start + length])
runtime.write_bytes(blob)
runtime.chmod(0o700)
PY
appdir="$stage/TelegramVideoDownloader.AppDir"
mkdir -p "$appdir/usr/lib" "$appdir/usr/bin"
cp -a --reflink=auto "$payload" "$appdir/usr/lib/telegram-video-downloader"
# Let the distro font stack stay ABI-consistent with its own /etc/fonts.
# Do not remove other bundled libraries; leave the original onedir intact.
for lib in libfontconfig.so.1 libfreetype.so.6 libexpat.so.1 libharfbuzz.so.0; do
    rm -f -- "$appdir/usr/lib/telegram-video-downloader/_internal/$lib"
done
[[ -d "$appdir/usr/lib/telegram-video-downloader/_internal" && ! -L "$appdir/usr/lib/telegram-video-downloader" ]] || { echo "AppDir payload must be self-contained." >&2; exit 2; }
ln -s ../lib/telegram-video-downloader/telegram-video-downloader "$appdir/usr/bin/telegram-video-downloader"
cp "$root/assets/app-icon.png" "$appdir/telegram-video-downloader.png"
ln -s telegram-video-downloader.png "$appdir/.DirIcon"
cat >"$appdir/telegram-video-downloader.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Telegram 视频下载器
Name[en]=Telegram Video Downloader
Comment=Download and manage Telegram videos
Exec=telegram-video-downloader
Icon=telegram-video-downloader
Categories=Network;FileTransfer;
Terminal=false
DESKTOP
cat >"$appdir/AppRun" <<'RUN'
#!/bin/sh
set -eu
appdir="$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)"
exec "$appdir/usr/lib/telegram-video-downloader/telegram-video-downloader" "$@"
RUN
chmod 755 "$appdir/AppRun"
destination="$output/TelegramVideoDownloader-$version-x86_64.AppImage"
[[ ! -e "$destination" ]] || { echo 'Existing AppImage preserved; choose a separate build directory.' >&2; exit 2; }
ARCH=x86_64 VERSION="$version" APPIMAGE_EXTRACT_AND_RUN=1 "$tool" --runtime-file "$runtime" --comp zstd "$appdir" "$stage/application.AppImage"
python3 - "$stage/application.AppImage" <<'PY'
import pathlib
import subprocess
import sys
p = pathlib.Path(sys.argv[1])
offset = int(subprocess.check_output([str(p), "--appimage-offset"]))
with p.open("rb") as f:
    assert f.read(11)[8:11] == b"AI\x02"
    f.seek(offset)
    assert f.read(4) == b"hsqs"
assert not subprocess.check_output([str(p), "--appimage-updateinformation"]).strip()
PY
QT_QPA_PLATFORM=offscreen APPIMAGE_EXTRACT_AND_RUN=1 "$stage/application.AppImage" --self-test
mv -- "$stage/application.AppImage" "$destination"
(cd "$output" && sha256sum "$(basename "$destination")" > "$(basename "$destination").sha256")
echo "$destination"
