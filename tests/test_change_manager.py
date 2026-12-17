import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pytest

from skills.change_manager import ChangeManager
from src.sync_tokens import DEFAULT_INPUT_PATH


def _setup_isolated_workspace(tmp_path: Path) -> tuple[ChangeManager, Path, Path]:
    config_dir = tmp_path / "config"
    web_css = tmp_path / "web" / "css" / "tokens.css"
    web_json = tmp_path / "web" / "data" / "tokens.json"
    config_dir.mkdir(parents=True, exist_ok=True)
    tokens_path = config_dir / "design_tokens.json"
    shutil.copy2(DEFAULT_INPUT_PATH, tokens_path)

    cm = ChangeManager(
        root_dir=tmp_path,
        registry_path=tmp_path / "data" / "chg_registry.json",
        backups_dir=tmp_path / "backups",
        tokens_path=tokens_path,
        css_output_path=web_css,
        mirror_json_path=web_json,
    )
    return cm, tokens_path, web_css


def test_low_impact_auto_executes_and_creates_backup(tmp_path: Path):
    cm, _, _ = _setup_isolated_workspace(tmp_path)
    note_file = tmp_path / "05_Activos_Digitales_y_Marca" / "post.md"
    note_file.parent.mkdir(parents=True, exist_ok=True)
    note_file.write_text("Borrador v0\n", encoding="utf-8")

    fixed_now = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
    ticket = cm.create_ticket(
        tipo_cambio="Redes",
        solicitante="Asistente IA",
        descripcion_antes="Borrador inicial",
        descripcion_despues="Borrador actualizado para revisión",
        archivos_impactados=["05_Activos_Digitales_y_Marca/post.md"],
        content_updates={"05_Activos_Digitales_y_Marca/post.md": "Borrador v1 actualizado\n"},
        now=fixed_now,
    )

    assert ticket.chg_id == "CHG-20261217-001"
    assert ticket.nivel_impacto == "Bajo"
    assert ticket.estado == "Ejecutado"
    assert "Automático" in ticket.aprobado_por
    assert "_v1_2026-12-17.md" in ticket.ruta_respaldo_historial
    backup_rel = list(ticket.respaldo_verificado_sha256.keys())[0]
    assert (tmp_path / backup_rel).read_text(encoding="utf-8") == "Borrador v0\n"
    assert note_file.read_text(encoding="utf-8") == "Borrador v1 actualizado\n"


def test_high_impact_blocks_hitl_then_propagates_tokens_and_supports_rollback(tmp_path: Path):
    cm, tokens_path, web_css = _setup_isolated_workspace(tmp_path)

    ticket = cm.create_ticket(
        tipo_cambio="Estilo/Marca",
        solicitante="Líder de Marca",
        descripcion_antes="Primary #0F4C5C",
        descripcion_despues="Cambiar primary a #14532D y propagar a CSS",
        archivos_impactados=["config/design_tokens.json"],
    )

    assert ticket.nivel_impacto == "Alto"
    assert ticket.estado == "En Revisión"
    assert json.loads(tokens_path.read_text(encoding="utf-8"))["colors"]["primary"] == "#0F4C5C"
    assert not web_css.exists()

    # Aprobar HITL con parche de tokens
    approved = cm.approve_ticket(
        chg_id=ticket.chg_id,
        aprobado_por="Dirección General",
        token_updates={"colors": {"primary": "#14532D"}},
    )
    assert approved.estado == "Ejecutado"
    assert approved.aprobado_por == "Dirección General"
    assert "_v1_" in approved.ruta_respaldo_historial
    assert json.loads(tokens_path.read_text(encoding="utf-8"))["colors"]["primary"] == "#14532D"
    assert "--eos-color-primary: #14532D;" in web_css.read_text(encoding="utf-8")

    # Rollback debe restaurar #0F4C5C en JSON y CSS
    reverted = cm.rollback_ticket(ticket.chg_id, responsable="Dirección General")
    assert reverted.estado == "Revertido"
    assert json.loads(tokens_path.read_text(encoding="utf-8"))["colors"]["primary"] == "#0F4C5C"
    assert "--eos-color-primary: #0F4C5C;" in web_css.read_text(encoding="utf-8")


def test_promote_to_template_anonymizes_and_blocks_secrets(tmp_path: Path):
    cm, _, _ = _setup_isolated_workspace(tmp_path)

    t1 = cm.create_ticket(
        tipo_cambio="Proyecto",
        solicitante="Piloto",
        descripcion_antes="Empresa Piloto Alfa sin indicador ESG",
        descripcion_despues="Agregar indicador ESG en portal de pilotoalfa.co",
        archivos_impactados=["src/enterprise_agent.py"],
        nivel_impacto="Bajo",
    )

    promo = cm.prepare_template_promotion(
        t1.chg_id,
        promover="Sí",
        company_tokens={"empresa": "Piloto Alfa", "dominio": "pilotoalfa.co"},
    )
    assert promo["promover_a_plantilla"] == "Sí"
    payload = promo["payload"]
    assert "Piloto Alfa" not in payload["descripcion_antes"]
    assert "[Nombre_Empresa]" in payload["descripcion_antes"]
    assert "pilotoalfa.co" not in payload["descripcion_despues"]
    assert "[Dominio]" in payload["descripcion_despues"]

    # Bloqueo si el texto contiene un posible token secreto
    t2 = cm.create_ticket(
        tipo_cambio="Proyecto",
        solicitante="Operador",
        descripcion_antes="Configuración previa",
        descripcion_despues="Se incluyó ghp_1234567890abcdefghij123456 accidentalmente",
        archivos_impactados=["README.md"],
        nivel_impacto="Bajo",
    )
    with pytest.raises(ValueError, match="Promoción bloqueada"):
        cm.prepare_template_promotion(t2.chg_id, promover="Sí")
