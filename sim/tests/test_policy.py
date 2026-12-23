from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

SIM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIM / "tools" / "policy"))

import check_comments  # noqa: E402
import check_config  # noqa: E402


def test_cpp_allowed_forms(tmp_path: Path) -> None:
    src = tmp_path / "ok.cpp"
    src.write_text(
        "// critical: hardware register requires ordering\n"
        "const char* url = \"http://example.com // not a comment\";\n"
        "const char* raw = R\"tag(// also not a comment)tag\";\n"
        "#include <vector>\n"
        "int value = 1'000;\n"
        "char c = '\"';\n"
        "// critical: keep reason present\n",
        encoding="utf-8",
    )
    assert check_comments.scan(tmp_path) == []


def test_cpp_banned_forms(tmp_path: Path) -> None:
    src = tmp_path / "bad.cpp"
    src.write_text(
        "// ordinary comment\n"
        "int x = 1; // trailing note\n"
        "/* block note */\n"
        "int y = 2;\n"
        "// critical:\n",
        encoding="utf-8",
    )
    findings = check_comments.scan(tmp_path)
    assert len(findings) == 4
    assert "bad.cpp:1:1:" in findings[0]
    assert "bad.cpp:2:12:" in findings[1]
    assert "bad.cpp:3:1:" in findings[2]
    assert "bad.cpp:5:1:" in findings[3]


def test_python_allowed_and_banned(tmp_path: Path) -> None:
    ok = tmp_path / "ok.py"
    ok.write_text(
        "#!/usr/bin/env python3\n"
        "x = 1  # type: ignore[assignment]\n"
        "# noqa: E501\n"
        "# critical: deterministic ordering depends on this sort\n"
        "text = \"# not a comment\"\n"
        "other = '''\n# still not a comment\n'''\n",
        encoding="utf-8",
    )
    assert check_comments.scan(tmp_path) == []

    bad = tmp_path / "bad.py"
    bad.write_text("x = 1  # explain me\n# critical: missing reason marker\n# plain\n", encoding="utf-8")
    findings = check_comments.scan(tmp_path)
    assert len(findings) == 2
    assert "bad.py:1:8:" in findings[0]
    assert "bad.py:3:1:" in findings[1]


def test_powershell_allowed_and_banned(tmp_path: Path) -> None:
    ok = tmp_path / "ok.ps1"
    ok.write_text(
        "#Requires -Version 7.0\n"
        "# critical: stop on first failing native command\n"
        "$text = '# not a comment'\n"
        "$path = 'C:\\field#1'\n"
        "Write-Output done#still-token\n",
        encoding="utf-8",
    )
    assert check_comments.scan(tmp_path) == []

    bad = tmp_path / "bad.ps1"
    bad.write_text(
        "# plain comment\n"
        "<# block comment #>\n"
        "$x = 1 # trailing\n"
        "$y = @'\n# inside here string\n'@\n",
        encoding="utf-8",
    )
    findings = check_comments.scan(tmp_path)
    assert len(findings) == 3
    assert "bad.ps1:1:1:" in findings[0]
    assert "bad.ps1:2:1:" in findings[1]
    assert "bad.ps1:3:8:" in findings[2]


def test_exempt_directories_are_skipped(tmp_path: Path) -> None:
    vendor = tmp_path / "vendor" / "lib"
    vendor.mkdir(parents=True)
    (vendor / "upstream.cpp").write_text("// upstream comment\n/* license */\n", encoding="utf-8")
    cache = tmp_path / ".cache"
    cache.mkdir()
    (cache / "generated.py").write_text("# generated\n", encoding="utf-8")
    own = tmp_path / "host.py"
    own.write_text("# banned\n", encoding="utf-8")
    findings = check_comments.scan(tmp_path)
    assert len(findings) == 1
    assert findings[0].startswith("host.py:1:1:")


def test_repository_comment_policy_passes() -> None:
    assert check_comments.scan(SIM) == []


def test_main_exit_codes(tmp_path: Path) -> None:
    clean = tmp_path / "clean"
    clean.mkdir()
    (clean / "a.py").write_text("value = 1\n", encoding="utf-8")
    assert check_comments.main([str(clean)]) == 0
    (clean / "b.py").write_text("# bad\n", encoding="utf-8")
    assert check_comments.main([str(clean)]) == 1


def test_config_check_valid_and_invalid(tmp_path: Path) -> None:
    cfg = tmp_path / "config"
    cfg.mkdir()
    (cfg / "source.lock.json").write_text('{"ez_template": {"tag": "v1.2.3"}}', encoding="utf-8")
    (cfg / "robot.yaml").write_text(yaml.safe_dump({"motors": [1, 2, 3]}), encoding="utf-8")
    vendor = tmp_path / "version"
    vendor.write_text("1.2.3\n", encoding="utf-8")
    assert check_config.check_config(cfg, vendor) == []
    vendor.write_text("9.9.9\n", encoding="utf-8")
    errors = check_config.check_config(cfg, vendor)
    assert len(errors) == 1 and "source.lock.json" in errors[0]
    (cfg / "broken.yaml").write_text("a: [1, 2\n", encoding="utf-8")
    errors = check_config.check_config(cfg, vendor)
    assert len(errors) == 2


def test_repository_configs_pass() -> None:
    assert check_config.check_config(SIM / "config", SIM / "vendor" / "EZ-Template" / "version") == []
