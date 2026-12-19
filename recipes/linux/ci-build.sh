#!/usr/bin/env bash
# Dispatch counterpart of bosn.toml's linux stack, for FFmpeg (linux.yml) and
# Qt 6 (qt6.yml, obs-rust/obs-studio#4837).
set -euo pipefail
mode="${1:?check or build}"
tool="${2:?tool}"
version="${3:?version}"
label="${4-}"
source_dir="$(realpath "${5:-.}")"
webengine="${QT_WEBENGINE:-0}"
[[ "$webengine" == 0 || "$webengine" == 1 ]] || { echo 'QT_WEBENGINE must be 0 or 1' >&2; exit 1; }
[[ "$mode" = check || "$mode" = build ]] || exit 1
[[ "$tool" = ffmpeg || "$tool" = qt6 ]] || { echo 'Only ffmpeg and qt6 are supported' >&2; exit 1; }
if [[ "$webengine" == 1 ]]; then
    [[ "$tool" == qt6 && "$label" =~ ^webengine(-[a-zA-Z0-9][a-zA-Z0-9._-]*)?$ ]] ||
        { echo 'QT_WEBENGINE=1 needs tool qt6 and a label webengine or webengine-<suffix>' >&2; exit 1; }
elif [[ "$tool" == qt6 && ( "$label" == webengine || "$label" == webengine-* ) ]]; then
    echo 'Labels webengine and webengine-<suffix> require QT_WEBENGINE=1' >&2
    exit 1
fi
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 1
[[ -z "$label" || "$label" =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ ]] || exit 1
recipe="$source_dir/recipes/linux/$tool.sh"
# qt6.sh sets QT_VERSION (and VERSION=$QT_VERSION), as pack.sh reads it.
actual="$(sed -n 's/^VERSION=\([0-9][0-9.]*\)$/\1/p' "$recipe")"
[[ -n "$actual" ]] || actual="$(sed -n 's/^QT_VERSION=//p' "$recipe")"
[[ "$actual" = "$version" ]] || { echo "Recipe builds $actual, requested $version" >&2; exit 1; }
[[ "$mode" = build ]] || exit 0
output_root="$source_dir/out"
image=obs-libs-linux
build_args=()
mkdir -p "$output_root"
if [[ "$webengine" == 1 ]]; then
    output_root="$(mktemp -d "$output_root/qt6-webengine.XXXXXX")"
    image=obs-libs-linux-qt-webengine
    build_args=(--target qt-webengine)
fi
docker build "${build_args[@]}" --tag "$image" --file "$source_dir/recipes/linux/Dockerfile" "$source_dir"
# These are the linux stack's exact mount destinations and working directory.
# Fresh hosted runner: no producer cache or other tools' prefixes are reused.
docker run --rm --workdir /src \
    --mount "type=bind,source=$source_dir,destination=/src" \
    --mount "type=bind,source=$output_root,destination=/opt/obs-deps" \
    --env UV_CACHE_DIR=/tmp/uv-cache --env UV_PROJECT_ENVIRONMENT=/tmp/uv-venv \
    --env QT_WEBENGINE="$webengine" \
    --env TOOL="$tool" \
    "$image" bash -euo pipefail -c '
        "recipes/linux/$TOOL.sh"
        cat "recipes/linux/$TOOL.sh" recipes/linux/common.sh | sha256sum | cut -d" " -f1 > "/opt/obs-deps/$TOOL/.recipe-sha256"
    '
uv run obs-studio-libs pack "$output_root/$tool" --tool "$tool" --version "$version" \
    --platform os=linux,arch=x86_64,libc=glibc,os_version=2.28 \
    --variant optimization=release --label "$label" --out dist
