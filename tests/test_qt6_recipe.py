"""Qt 6 is built without GSSAPI, so the AppImage carries no EOL OpenSSL 1.1.1k.

`libQt6Network.so.6` only needs `libgssapi_krb5.so.2` because qtbase's Network
module is configured with the GSSAPI feature on; the AlmaLinux 8 base's krb5
libraries then NEED `libcrypto.so.1.1`, which re-introduces OpenSSL 1.1.1k next
to the pinned 3.5.9. OBS makes no SPNEGO/Negotiate request (update check,
service list, remote text are plain HTTPS), so the auth delegate is dead weight
(obs-rust/obs-studio#2815).
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RECIPE = ROOT / "recipes" / "linux" / "qt6.sh"
BUILD = ROOT / "recipes" / "linux" / "build.sh"


def cmake_flags() -> list[str]:
    return re.findall(r"-D\S+", RECIPE.read_text())


def test_qtbase_is_configured_without_gssapi() -> None:
    flags = cmake_flags()
    assert "-DFEATURE_gssapi=OFF" in flags, (
        "qtbase must not compile the GSSAPI auth delegate: it pulls the base's "
        "krb5 stack, whose libcrypto.so.1.1 is the EOL OpenSSL 1.1.1k"
    )
    assert "-DFEATURE_gssapi=ON" not in flags


def test_qt_still_keeps_the_tls_client_it_needs() -> None:
    flags = cmake_flags()
    # Dropping GSSAPI must not take the HTTPS client with it: QNetworkAccessManager
    # is what the update check, service list and remote-text sources use.
    assert "-DFEATURE_openssl=ON" in flags
    assert "-DFEATURE_openssl_linked=OFF" in flags


def test_qtbase_builds_qttest() -> None:
    flags = cmake_flags()
    # obs-studio's Qt Frontend Linux job builds its Qt-linked cmocka tests
    # against this prefix; the ones that use QTest are not built without it
    # (obs-rust/obs-studio#4837). The AppImage takes only the libraries OBS
    # links, so QtTest does not ship with it.
    assert "-DFEATURE_testlib=ON" in flags
    assert "-DFEATURE_testlib=OFF" not in flags


def test_build_sh_builds_qt6() -> None:
    match = re.search(r"^all=\((.*)\)$", BUILD.read_text(), re.M)
    assert match, "build.sh must list the default tools"
    assert "qt6" in match[1].split()


CI_BUILD = ROOT / "recipes" / "linux" / "ci-build.sh"


def run_check(webengine: str | None, *argv: str) -> subprocess.CompletedProcess[bytes]:
    # env(1) sets or unsets QT_WEBENGINE, so no test code touches a mapping.
    prefix = ["env", "-u", "QT_WEBENGINE"] if webengine is None else ["env", f"QT_WEBENGINE={webengine}"]
    return subprocess.run(
        [*prefix, "bash", str(CI_BUILD), "check", *argv],
        capture_output=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("webengine", "argv", "expected"),
    [
        (None, ("qt6", "6.11.1"), 0),
        (None, ("qt6", "6.11.1", "webengine-test"), 1),
        ("1", ("qt6", "6.11.1", "webengine-test"), 0),
        ("1", ("qt6", "6.11.1", "webengine"), 0),
        ("2", ("qt6", "6.11.1", "webengine-test"), 1),
        ("1", ("qt6", "6.11.1"), 1),
        ("1", ("qt6", "6.11.1", "testlib"), 1),
        ("1", ("qt6", "6.11.1", "webengine;rm -rf x"), 1),
        ("1", ("ffmpeg", "8.1.2", "webengine-test"), 1),
    ],
)
def test_ci_build_check_webengine_gate(webengine: str | None, argv: tuple[str, ...], expected: int) -> None:
    # check mode exits before any Docker use, so this needs no daemon.
    result = run_check(webengine, *argv)
    assert result.returncode == expected, result.stderr.decode()
