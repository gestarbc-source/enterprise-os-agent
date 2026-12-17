#!/usr/bin/env python3
"""Motor transaccional de cambios (skill_gestor_cambios) para Enterprise-OS Agent.

Implementa:
- Generación correlativa de tickets CHG-YYYYMMDD-NNN.
- Matriz Human-in-the-Loop (Bajo = automático; Alto = bloqueo en 'En Revisión').
- Respaldo previo obligatorio con sufijo _v[N]_[YYYY-MM-DD].[ext] y verificación SHA-256.
- Propagación automática de config/design_tokens.json -> web/css/tokens.css.
- Etiqueta Promover_a_Plantilla (Sí/No/Pendiente) con sanitización estricta de datos reales.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import shutil
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.sync_tokens import (  # noqa: E402
    DEFAULT_INPUT_PATH as DEFAULT_TOKENS_PATH,
    DEFAULT_MIRROR_JSON_PATH,
    DEFAULT_OUTPUT_CSS_PATH,
    sync_design_tokens,
    validate_tokens,
)

DEFAULT_REGISTRY_PATH = ROOT_DIR / "data" / "runtime" / "chg_registry.json"
DEFAULT_BACKUPS_DIR = ROOT_DIR / "backups"

VALID_TIPOS_CAMBIO = (
    "Regla",
    "Estilo/Marca",
    "Web",
    "Redes",
    "Proyecto",
    "Cliente",
    "Accesos/Usuarios",
)
VALID_ESTADOS = ("Abierto", "En Revisión", "Ejecutado", "Archivado", "Revertido")
VALID_PROMOCION = ("Sí", "No", "Pendiente")

HIGH_IMPACT_TIPOS = {"Regla", "Estilo/Marca", "Accesos/Usuarios"}
HIGH_IMPACT_KEYWORDS = (
    "business_rules.yaml",
    "design_tokens.json",
    "00_contexto_corporativo",
    "main",
    "hostinger",
    "cloudflare",
    "produccion",
    "producción",
    "precio",
    "contrato",
    "permiso",
    "credencial",
)

SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
    re.compile(r"(?i)(api_key|secret_key|password|token)\s*[:=]\s*['\"][^'\"]{8,}['\"]"),
)

SHEETS_HEADERS_HISTORIAL = [
    "CHG_ID",
    "Fecha_Hora",
    "Tipo_Cambio",
    "Solicitante",
    "Nivel_Impacto",
    "Descripcion_Antes",
    "Descripcion_Despues",
    "Archivos_y_Sistemas_Impactados",
    "Ruta_Respaldo_Historial",
    "Aprobado_Por",
    "Estado",
    "Promover_a_Plantilla",
]


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8192), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _deep_merge(base: Dict[str, Any], patch: Dict[str, Any]) -> Dict[str, Any]:
    merged = copy.deepcopy(base)
    for key, val in patch.items():
        if isinstance(val, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], val)
        else:
            merged[key] = copy.deepcopy(val)
    return merged


@dataclass
class ChangeTicket:
    chg_id: str
    fecha_hora: str
    tipo_cambio: str
    solicitante: str
    nivel_impacto: str
    descripcion_antes: str
    descripcion_despues: str
    archivos_impactados: List[str] = field(default_factory=list)
    ruta_respaldo_historial: str = "Pendiente de respaldo"
    aprobado_por: str = "Pendiente"
    estado: str = "Abierto"
    promover_a_plantilla: str = "Pendiente"
    respaldo_verificado_sha256: Dict[str, str] = field(default_factory=dict)
    respaldo_origen_mapa: Dict[str, str] = field(default_factory=dict)
    notas_ejecucion: str = ""

    def to_sheets_row(self) -> List[str]:
        """Devuelve la fila exacta de 12 columnas para Historial_Cambios_y_Versiones."""
        return [
            self.chg_id,
            self.fecha_hora,
            self.tipo_cambio,
            self.solicitante,
            self.nivel_impacto,
            self.descripcion_antes,
            self.descripcion_despues,
            "; ".join(self.archivos_impactados),
            self.ruta_respaldo_historial,
            self.aprobado_por,
            self.estado,
            self.promover_a_plantilla,
        ]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_domain_model(self) -> Any:
        from src.models.governance import TicketCambio

        return TicketCambio(
            chg_id=self.chg_id,
            tipo_cambio=self.tipo_cambio,
            nivel_impacto=self.nivel_impacto,
            promover_a_plantilla=self.promover_a_plantilla,
            ruta_respaldo=self.ruta_respaldo_historial,
            estado=self.estado,
        )

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ChangeTicket":
        return cls(**data)


class ChangeManager:
    """Gestor de Cambios con matriz HITL, respaldos _v[N], propagación CSS y promoción."""

    def __init__(
        self,
        root_dir: Path = ROOT_DIR,
        registry_path: Optional[Path] = None,
        backups_dir: Optional[Path] = None,
        tokens_path: Optional[Path] = None,
        css_output_path: Optional[Path] = None,
        mirror_json_path: Optional[Path] = None,
    ) -> None:
        self.root_dir = Path(root_dir)
        self.registry_path = Path(registry_path) if registry_path else self.root_dir / "data" / "runtime" / "chg_registry.json"
        self.backups_dir = Path(backups_dir) if backups_dir else self.root_dir / "backups"
        self.tokens_path = Path(tokens_path) if tokens_path else self.root_dir / "config" / "design_tokens.json"
        self.css_output_path = Path(css_output_path) if css_output_path else self.root_dir / "web" / "css" / "tokens.css"
        self.mirror_json_path = Path(mirror_json_path) if mirror_json_path else self.root_dir / "web" / "data" / "tokens.json"
        self.tickets: Dict[str, ChangeTicket] = {}
        self._load_registry()

    def _load_registry(self) -> None:
        if self.registry_path.exists():
            raw = json.loads(self.registry_path.read_text(encoding="utf-8"))
            self.tickets = {
                t["chg_id"]: ChangeTicket.from_dict(t)
                for t in raw.get("tickets", [])
            }

    def _save_registry(self) -> None:
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": "1.0.0",
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "tickets": [t.to_dict() for t in self.tickets.values()],
        }
        self.registry_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def generate_chg_id(self, now: Optional[datetime] = None) -> str:
        """Genera un identificador correlativo diario CHG-YYYYMMDD-NNN."""
        now = now or datetime.now(timezone.utc)
        prefix = f"CHG-{now.strftime('%Y%m%d')}-"
        existing_nums = [
            int(tid.split("-")[-1])
            for tid in self.tickets
            if tid.startswith(prefix) and tid.split("-")[-1].isdigit()
        ]
        next_num = (max(existing_nums) + 1) if existing_nums else 1
        return f"{prefix}{next_num:03d}"

    @staticmethod
    def classify_impact(
        tipo_cambio: str,
        archivos_impactados: List[str],
        descripcion_despues: str = "",
        forced_impact: Optional[str] = None,
    ) -> str:
        """Aplica la matriz Human-in-the-Loop para clasificar en Bajo o Alto impacto."""
        if forced_impact in ("Bajo", "Alto"):
            # Nunca degradar a Bajo si toca reglas, marca o accesos críticos
            if forced_impact == "Bajo" and tipo_cambio in HIGH_IMPACT_TIPOS:
                return "Alto"
            return forced_impact

        if tipo_cambio in HIGH_IMPACT_TIPOS:
            return "Alto"

        combined = " ".join(archivos_impactados + [descripcion_despues]).lower()
        if any(kw in combined for kw in HIGH_IMPACT_KEYWORDS):
            return "Alto"

        if tipo_cambio == "Cliente" and any(w in combined for w in ("alcance", "precio", "tarifa", "contrato")):
            return "Alto"

        return "Bajo"

    def _backup_subdir_for(self, tipo_cambio: str, source_path: Path) -> Path:
        norm = str(source_path).lower()
        if tipo_cambio == "Regla" or "business_rules" in norm or "99_historial_reglas" in norm:
            return self.backups_dir / "99_Historial_Reglas"
        if tipo_cambio == "Estilo/Marca" or "design_tokens" in norm or "marca" in norm:
            return self.backups_dir / "99_Historial_Marca"
        return self.backups_dir / "99_Historial_Versiones"

    def create_backup(
        self,
        target_file: str | Path,
        tipo_cambio: str = "Web",
        now: Optional[datetime] = None,
    ) -> Optional[Dict[str, str]]:
        """Crea respaldo obligatorio [Nombre]_v[N]_[YYYY-MM-DD].[ext] y verifica SHA-256."""
        now = now or datetime.now(timezone.utc)
        src = Path(target_file)
        if not src.is_absolute():
            src = self.root_dir / src

        if not src.exists() or not src.is_file():
            return None

        dest_dir = self._backup_subdir_for(tipo_cambio, src)
        dest_dir.mkdir(parents=True, exist_ok=True)

        stem = src.stem
        ext = src.suffix
        date_str = now.strftime("%Y-%m-%d")
        version_re = re.compile(rf"^{re.escape(stem)}_v(\d+)_\d{{4}}-\d{{2}}-\d{{2}}{re.escape(ext)}$")
        existing_versions = []
        for item in dest_dir.iterdir():
            m = version_re.match(item.name)
            if m:
                existing_versions.append(int(m.group(1)))
        next_version = (max(existing_versions) + 1) if existing_versions else 1

        backup_name = f"{stem}_v{next_version}_{date_str}{ext}"
        backup_path = dest_dir / backup_name

        original_hash = _sha256_file(src)
        shutil.copy2(src, backup_path)
        copied_hash = _sha256_file(backup_path)
        if original_hash != copied_hash:
            raise RuntimeError(f"Error de integridad SHA-256 al respaldar {src} en {backup_path}")

        try:
            rel_backup = str(backup_path.relative_to(self.root_dir))
        except ValueError:
            rel_backup = str(backup_path)

        try:
            rel_orig = str(src.relative_to(self.root_dir))
        except ValueError:
            rel_orig = str(src)

        return {
            "original": rel_orig,
            "backup": rel_backup,
            "version": f"v{next_version}",
            "sha256": copied_hash,
        }

    def _backup_impacted_files(self, ticket: ChangeTicket, now: Optional[datetime] = None) -> None:
        backup_paths: List[str] = []
        for rel_or_abs in ticket.archivos_impactados:
            info = self.create_backup(rel_or_abs, tipo_cambio=ticket.tipo_cambio, now=now)
            if info:
                backup_paths.append(info["backup"])
                ticket.respaldo_verificado_sha256[info["backup"]] = info["sha256"]
                ticket.respaldo_origen_mapa[info["backup"]] = info["original"]

        if backup_paths:
            ticket.ruta_respaldo_historial = "; ".join(backup_paths)
        else:
            ticket.ruta_respaldo_historial = "N/A (archivo nuevo o recurso externo sin archivo local previo)"

    def _apply_file_and_token_changes(
        self,
        ticket: ChangeTicket,
        token_updates: Optional[Dict[str, Any]] = None,
        content_updates: Optional[Dict[str, str]] = None,
    ) -> None:
        touches_tokens = any("design_tokens.json" in p.replace("\\", "/") for p in ticket.archivos_impactados)

        if token_updates is not None:
            current_tokens = json.loads(self.tokens_path.read_text(encoding="utf-8"))
            updated_tokens = _deep_merge(current_tokens, token_updates)
            errors = validate_tokens(updated_tokens)
            if errors:
                raise ValueError("Tokens resultantes inválidos: " + "; ".join(errors))
            self.tokens_path.write_text(
                json.dumps(updated_tokens, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            touches_tokens = True

        if content_updates:
            for rel_path, new_content in content_updates.items():
                dest = Path(rel_path)
                if not dest.is_absolute():
                    dest = self.root_dir / dest
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(new_content, encoding="utf-8")

        if touches_tokens and self.tokens_path.exists():
            sync_info = sync_design_tokens(
                input_path=self.tokens_path,
                output_css_path=self.css_output_path,
                mirror_json_path=self.mirror_json_path,
                check_only=False,
            )
            ticket.notas_ejecucion = (
                f"Propagación CSS automática completada ({sync_info['variables_count']} variables)."
            )

    def create_ticket(
        self,
        tipo_cambio: str,
        solicitante: str,
        descripcion_antes: str,
        descripcion_despues: str,
        archivos_impactados: Optional[List[str]] = None,
        nivel_impacto: Optional[str] = None,
        promover_a_plantilla: str = "Pendiente",
        content_updates: Optional[Dict[str, str]] = None,
        now: Optional[datetime] = None,
    ) -> ChangeTicket:
        """Crea un ticket CHG. Si es Bajo Impacto lo respalda y ejecuta; si es Alto, queda En Revisión."""
        if tipo_cambio not in VALID_TIPOS_CAMBIO:
            raise ValueError(f"Tipo_Cambio inválido '{tipo_cambio}'. Válidos: {VALID_TIPOS_CAMBIO}")
        if promover_a_plantilla not in VALID_PROMOCION:
            raise ValueError(f"Promover_a_Plantilla inválido '{promover_a_plantilla}'. Válidos: {VALID_PROMOCION}")

        now = now or datetime.now(timezone.utc)
        archivos = list(archivos_impactados or [])
        impacto = self.classify_impact(
            tipo_cambio=tipo_cambio,
            archivos_impactados=archivos,
            descripcion_despues=descripcion_despues,
            forced_impact=nivel_impacto,
        )

        chg_id = self.generate_chg_id(now=now)
        ticket = ChangeTicket(
            chg_id=chg_id,
            fecha_hora=now.isoformat(),
            tipo_cambio=tipo_cambio,
            solicitante=solicitante.strip() or "Usuario Directivo",
            nivel_impacto=impacto,
            descripcion_antes=descripcion_antes.strip(),
            descripcion_despues=descripcion_despues.strip(),
            archivos_impactados=archivos,
            promover_a_plantilla=promover_a_plantilla,
        )

        if impacto == "Bajo":
            self._backup_impacted_files(ticket, now=now)
            self._apply_file_and_token_changes(ticket, content_updates=content_updates)
            ticket.aprobado_por = "Automático (Política Bajo Impacto)"
            ticket.estado = "Ejecutado"
            if not ticket.notas_ejecucion:
                ticket.notas_ejecucion = "Ejecutado automáticamente tras validación sintáctica y respaldo."
        else:
            ticket.aprobado_por = "Pendiente de Aprobación Humana"
            ticket.estado = "En Revisión"
            ticket.ruta_respaldo_historial = "Pendiente de ejecución (bloqueado por HITL)"
            ticket.notas_ejecucion = (
                "Requiere aprobación humana explícita antes de respaldar y modificar archivos."
            )

        self.tickets[chg_id] = ticket
        self._save_registry()
        return ticket

    def approve_ticket(
        self,
        chg_id: str,
        aprobado_por: str,
        token_updates: Optional[Dict[str, Any]] = None,
        content_updates: Optional[Dict[str, str]] = None,
        now: Optional[datetime] = None,
    ) -> ChangeTicket:
        """Aprueba y ejecuta un ticket de Alto Impacto realizando respaldo previo _v[N] y propagación."""
        if chg_id not in self.tickets:
            raise KeyError(f"Ticket no encontrado: {chg_id}")
        if not aprobado_por or not aprobado_por.strip():
            raise ValueError("Debe especificar el aprobador humano explícito.")

        ticket = self.tickets[chg_id]
        if ticket.estado == "Ejecutado":
            return ticket
        if ticket.estado not in ("En Revisión", "Abierto"):
            raise RuntimeError(f"El ticket {chg_id} está en estado '{ticket.estado}' y no puede aprobarse.")

        now = now or datetime.now(timezone.utc)
        self._backup_impacted_files(ticket, now=now)
        self._apply_file_and_token_changes(
            ticket,
            token_updates=token_updates,
            content_updates=content_updates,
        )
        ticket.aprobado_por = aprobado_por.strip()
        ticket.estado = "Ejecutado"
        if not ticket.notas_ejecucion:
            ticket.notas_ejecucion = f"Aprobado por {ticket.aprobado_por} y ejecutado con respaldo previo."

        self._save_registry()
        return ticket

    def rollback_ticket(self, chg_id: str, responsable: str = "Dirección General") -> ChangeTicket:
        """Revierte un ticket ejecutado restaurando sus respaldos _v[N] verificados."""
        if chg_id not in self.tickets:
            raise KeyError(f"Ticket no encontrado: {chg_id}")
        ticket = self.tickets[chg_id]
        if not ticket.respaldo_origen_mapa:
            raise RuntimeError(f"El ticket {chg_id} no tiene archivos respaldados para revertir.")

        restored_tokens = False
        for backup_rel, orig_rel in ticket.respaldo_origen_mapa.items():
            backup_abs = Path(backup_rel) if Path(backup_rel).is_absolute() else self.root_dir / backup_rel
            orig_abs = Path(orig_rel) if Path(orig_rel).is_absolute() else self.root_dir / orig_rel
            if not backup_abs.exists():
                raise FileNotFoundError(f"Falta archivo de respaldo para rollback: {backup_abs}")
            expected_hash = ticket.respaldo_verificado_sha256.get(backup_rel)
            if expected_hash and _sha256_file(backup_abs) != expected_hash:
                raise RuntimeError(f"Integridad SHA-256 comprometida en respaldo: {backup_abs}")
            orig_abs.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(backup_abs, orig_abs)
            if orig_abs.name == "design_tokens.json":
                restored_tokens = True

        if restored_tokens and self.tokens_path.exists():
            sync_design_tokens(
                input_path=self.tokens_path,
                output_css_path=self.css_output_path,
                mirror_json_path=self.mirror_json_path,
                check_only=False,
            )

        ticket.estado = "Revertido"
        ticket.notas_ejecucion = f"Revertido por {responsable} desde {ticket.ruta_respaldo_historial}."
        self._save_registry()
        return ticket

    @staticmethod
    def _sanitize_text(text: str, company_tokens: Optional[Dict[str, str]] = None) -> str:
        sanitized = text
        for pattern in SECRET_PATTERNS:
            if pattern.search(sanitized):
                raise ValueError("Promoción bloqueada: se detectaron posibles secretos o credenciales en el cambio.")

        if company_tokens:
            replacements = [
                (company_tokens.get("empresa"), "[Nombre_Empresa]"),
                (company_tokens.get("correo"), "[Correo_Principal]"),
                (company_tokens.get("dominio"), "[Dominio]"),
                (company_tokens.get("nit"), "[NIT]"),
                (company_tokens.get("jurisdiccion"), "[Jurisdiccion]"),
                (company_tokens.get("entidad_bancaria"), "[Entidad_Bancaria]"),
            ]
            for raw_val, placeholder in replacements:
                if raw_val and raw_val.strip() and raw_val.strip() != placeholder:
                    sanitized = re.sub(re.escape(raw_val.strip()), placeholder, sanitized, flags=re.IGNORECASE)
        return sanitized

    def prepare_template_promotion(
        self,
        chg_id: str,
        promover: str,
        company_tokens: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Marca Promover_a_Plantilla (Sí/No/Pendiente) y genera paquete anonimizado si es 'Sí'."""
        if chg_id not in self.tickets:
            raise KeyError(f"Ticket no encontrado: {chg_id}")
        if promover not in VALID_PROMOCION:
            raise ValueError(f"Valor inválido para Promover_a_Plantilla: '{promover}'. Válidos: {VALID_PROMOCION}")

        ticket = self.tickets[chg_id]
        ticket.promover_a_plantilla = promover

        result: Dict[str, Any] = {
            "chg_id": chg_id,
            "promover_a_plantilla": promover,
            "package_path": None,
        }

        if promover == "Sí":
            if ticket.estado != "Ejecutado":
                raise RuntimeError(f"Solo tickets en estado 'Ejecutado' pueden promoverse (actual: {ticket.estado}).")

            promo_dir = self.backups_dir / "promotions"
            promo_dir.mkdir(parents=True, exist_ok=True)
            promo_path = promo_dir / f"PROMO_{chg_id}.json"

            anonymized_payload = {
                "origen_chg_id": ticket.chg_id,
                "fecha_promocion": datetime.now(timezone.utc).isoformat(),
                "tipo_cambio": ticket.tipo_cambio,
                "descripcion_antes": self._sanitize_text(ticket.descripcion_antes, company_tokens),
                "descripcion_despues": self._sanitize_text(ticket.descripcion_despues, company_tokens),
                "archivos_plantilla": [
                    self._sanitize_text(p, company_tokens) for p in ticket.archivos_impactados
                ],
                "regla_aislamiento": "Anonimizado para sincronización upstream hacia 00_PLANTILLA_BASE_Enterprise_OS.",
            }
            promo_path.write_text(
                json.dumps(anonymized_payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            result["package_path"] = str(promo_path)
            result["payload"] = anonymized_payload

        self._save_registry()
        return result

    def list_tickets(self) -> List[ChangeTicket]:
        return list(self.tickets.values())

    def export_sheets_table(self) -> Dict[str, Any]:
        return {
            "sheet": "Historial_Cambios_y_Versiones",
            "headers": SHEETS_HEADERS_HISTORIAL,
            "rows": [t.to_sheets_row() for t in self.tickets.values()],
        }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Gestor de Cambios CHG-YYYYMMDD-NNN (skill_gestor_cambios) para Enterprise-OS."
    )
    parser.add_argument("--registry", type=Path, default=None, help="Ruta opcional al archivo JSON de tickets.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_create = subparsers.add_parser("create", help="Crear un nuevo ticket CHG")
    p_create.add_argument("--tipo", required=True, choices=VALID_TIPOS_CAMBIO)
    p_create.add_argument("--solicitante", required=True)
    p_create.add_argument("--antes", required=True)
    p_create.add_argument("--despues", required=True)
    p_create.add_argument("--archivos", default="", help="Rutas separadas por coma")
    p_create.add_argument("--impacto", choices=("Bajo", "Alto"), default=None)
    p_create.add_argument("--promover", choices=VALID_PROMOCION, default="Pendiente")

    p_approve = subparsers.add_parser("approve", help="Aprobar y ejecutar un ticket Alto Impacto")
    p_approve.add_argument("chg_id")
    p_approve.add_argument("--aprobado-por", required=True)
    p_approve.add_argument("--token-updates", default=None, help="JSON parcial para actualizar design_tokens.json")

    p_promote = subparsers.add_parser("promote", help="Definir Promover_a_Plantilla (Sí/No/Pendiente)")
    p_promote.add_argument("chg_id")
    p_promote.add_argument("--estado", required=True, choices=VALID_PROMOCION)
    p_promote.add_argument("--empresa", default=None, help="Nombre real de empresa a anonimizar")
    p_promote.add_argument("--dominio", default=None, help="Dominio real a anonimizar")

    p_rollback = subparsers.add_parser("rollback", help="Revertir un ticket usando respaldo _v[N]")
    p_rollback.add_argument("chg_id")
    p_rollback.add_argument("--responsable", default="Dirección General")

    subparsers.add_parser("list", help="Listar todos los tickets CHG registrados")

    args = parser.parse_args(argv)
    manager = ChangeManager(registry_path=args.registry)

    try:
        if args.command == "create":
            archivos = [a.strip() for a in args.archivos.split(",") if a.strip()]
            ticket = manager.create_ticket(
                tipo_cambio=args.tipo,
                solicitante=args.solicitante,
                descripcion_antes=args.antes,
                descripcion_despues=args.despues,
                archivos_impactados=archivos,
                nivel_impacto=args.impacto,
                promover_a_plantilla=args.promover,
            )
            print(json.dumps(ticket.to_dict(), ensure_ascii=False, indent=2))
            return 0

        if args.command == "approve":
            updates = json.loads(args.token_updates) if args.token_updates else None
            ticket = manager.approve_ticket(
                chg_id=args.chg_id,
                aprobado_por=args.aprobado_por,
                token_updates=updates,
            )
            print(json.dumps(ticket.to_dict(), ensure_ascii=False, indent=2))
            return 0

        if args.command == "promote":
            tokens = {}
            if args.empresa:
                tokens["empresa"] = args.empresa
            if args.dominio:
                tokens["dominio"] = args.dominio
            res = manager.prepare_template_promotion(
                chg_id=args.chg_id,
                promover=args.estado,
                company_tokens=tokens or None,
            )
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0

        if args.command == "rollback":
            ticket = manager.rollback_ticket(chg_id=args.chg_id, responsable=args.responsable)
            print(json.dumps(ticket.to_dict(), ensure_ascii=False, indent=2))
            return 0

        if args.command == "list":
            print(
                json.dumps(
                    [t.to_dict() for t in manager.list_tickets()],
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
