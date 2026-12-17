import copy
import json
from pathlib import Path

import pytest

from src.sync_tokens import (
    DEFAULT_INPUT_PATH,
    generate_css,
    sync_design_tokens,
    validate_tokens,
)


def test_real_design_tokens_valid_and_in_sync():
    tokens = json.loads(DEFAULT_INPUT_PATH.read_text(encoding="utf-8"))
    assert validate_tokens(tokens) == []
    res = sync_design_tokens(check_only=True)
    assert res["status"] == "ok"
    assert res["in_sync"] is True


def test_invalid_hex_rejected():
    tokens = json.loads(DEFAULT_INPUT_PATH.read_text(encoding="utf-8"))
    broken = copy.deepcopy(tokens)
    broken["colors"]["primary"] = "not-a-hex"
    broken["kpi_semaforos"]["ROJO"]["color"] = "#12"
    errors = validate_tokens(broken)
    assert len(errors) >= 2
    assert any("colors.primary" in err for err in errors)
    assert any("kpi_semaforos.ROJO.color" in err for err in errors)


def test_sync_design_tokens_generates_css_and_detects_drift(tmp_path: Path):
    tokens = json.loads(DEFAULT_INPUT_PATH.read_text(encoding="utf-8"))
    tokens_file = tmp_path / "design_tokens.json"
    css_file = tmp_path / "tokens.css"
    json_mirror = tmp_path / "tokens_mirror.json"
    tokens_file.write_text(json.dumps(tokens, indent=2), encoding="utf-8")

    result = sync_design_tokens(
        input_path=tokens_file,
        output_css_path=css_file,
        mirror_json_path=json_mirror,
        check_only=False,
    )
    assert result["status"] == "ok"
    css_content = css_file.read_text(encoding="utf-8")
    assert "--eos-color-primary: #0F4C5C;" in css_content
    assert "--kpi-verde-color: #059669;" in css_content
    assert "--kpi-ambar-color: #D97706;" in css_content
    assert "--kpi-rojo-color: #DC2626;" in css_content

    # Check passes when synced
    check_ok = sync_design_tokens(
        input_path=tokens_file,
        output_css_path=css_file,
        mirror_json_path=json_mirror,
        check_only=True,
    )
    assert check_ok["in_sync"] is True

    # Modify CSS manually -> check must fail
    css_file.write_text(css_content + "\n/* drift */\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Desincronización"):
        sync_design_tokens(
            input_path=tokens_file,
            output_css_path=css_file,
            mirror_json_path=json_mirror,
            check_only=True,
        )


def test_generate_css_deterministic():
    tokens = json.loads(DEFAULT_INPUT_PATH.read_text(encoding="utf-8"))
    assert generate_css(tokens) == generate_css(tokens)
