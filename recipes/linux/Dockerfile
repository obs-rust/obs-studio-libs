# Build environment for every Linux tool on os=linux,arch=x86_64,libc=glibc,os_version=2.28.
# manylinux_2_28 (AlmaLinux 8, glibc 2.28, gcc-toolset-14). OBS's dependencies
# float at glibc 2.28, a documented exception to zackees/forge's 2.17 rule
# (Qt 6 and current PipeWire/GLib do not support older; obs-rust/obs-studio#926).
# Only the toolchain lives in the image. The tools are built by
# `bosn run --task linux` into /opt/obs-deps/<tool>, which bosn.toml mounts from
# the host's out/ directory, so the results land on the host directly.
FROM quay.io/pypa/manylinux_2_28_x86_64@sha256:4131ddd7acb9c6c966af02fe7e71edc51e078c2d41f475966697676430bfa2ae AS linux-base

RUN dnf install -y --setopt=install_weak_deps=False \
        nasm which file perl-IPC-Cmd perl-Time-Piece \
        libX11-devel libXext-devel libXfixes-devel libXrender-devel libXi-devel libxshmfence-devel \
        libxcb-devel xcb-util-devel xcb-util-wm-devel xcb-util-image-devel xcb-util-keysyms-devel \
        xcb-util-renderutil-devel xcb-util-cursor-devel libxkbcommon-devel libxkbcommon-x11-devel \
        wayland-devel wayland-protocols-devel mesa-libEGL-devel mesa-libgbm-devel libglvnd-devel libdrm-devel \
        libva-devel vulkan-headers vulkan-loader-devel \
        fontconfig-devel freetype-devel glib2-devel dbus-devel openssl-devel zlib-devel \
        pcre2-devel libffi-devel libmount-devel \
 && dnf clean all
# AlmaLinux 8's ninja 1.8 cannot build Qt 6.11 (multiple-output rules need >= 1.10),
# and its meson 0.58 is older than PipeWire 1.2 needs (>= 0.61).
RUN /opt/python/cp312-cp312/bin/pip install --no-cache-dir ninja==1.11.1.4 meson==1.5.2 \
 && ln -sf /opt/python/cp312-cp312/bin/ninja /usr/local/bin/ninja \
 && ln -sf /opt/python/cp312-cp312/bin/meson /usr/local/bin/meson

# Opt-in variant for QT_WEBENGINE=1 (obs-rust/obs-studio-libs#33): only the extra
# development dependencies qtwebengine needs. Node is build-only (gn/ninja host
# tooling and Chromium's build scripts); html5lib is required by Chromium's build.
FROM linux-base AS qt-webengine

RUN dnf install -y --setopt=install_weak_deps=False \
        gperf bison flex nss-devel libzstd-devel alsa-lib-devel \
        libXcomposite-devel libXcursor-devel libXdamage-devel libXrandr-devel \
        libXtst-devel libxkbfile-devel \
 && dnf clean all

RUN curl -fsSLo /tmp/node.tar.xz https://nodejs.org/dist/v22.24.0/node-v22.24.0-linux-x64.tar.xz \
 && echo "d97f6cf3dcda8aac8401ffc168b0e6b6debb387a10816752e40e4bc88de33fa2  /tmp/node.tar.xz" | sha256sum -c - \
 && mkdir -p /opt/webengine-node \
 && tar -xJf /tmp/node.tar.xz -C /opt/webengine-node --strip-components=1 \
 && rm /tmp/node.tar.xz \
 && /opt/python/cp312-cp312/bin/pip install --no-cache-dir html5lib==1.1 \
 && /opt/webengine-node/bin/node --version

ENV PATH="/opt/webengine-node/bin:${PATH}"

# Unqualified builds keep producing exactly the image they always did.
FROM linux-base AS default
