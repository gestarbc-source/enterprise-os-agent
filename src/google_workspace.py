#!/usr/bin/env python3
"""Conector modular v2.1 para Google Drive API y Google Sheets API.

Soporta dos modos de ejecución controlados por variables de entorno:
- `google_api`: conecta con Google Drive v3 y Google Sheets v4 usando Service Account.
- `local`: simula y persiste exactamente las mismas tablas (`Registro_Proyectos_y_Tareas`,
  `Registro_Contable_Ingresos_Salidas` e `Historial_Cambios_y_Versiones`) y manifiestos
  de Drive en archivos JSON locales.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

try:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
except ImportError:  # pragma: no cover
    service_account = None
    build = None
    MediaFileUpload = None

ROOT_DIR = Path(__file__).resolve().parent.parent

PROJECTS_HEADERS = [
    "ID_Item",
    "Tipo_Nivel",
    "Nombre_Iniciativa",
    "Dominio_Principal",
    "Ruta_Destino_Drive",
    "Archivos_a_Modificar",
    "Tipo_Ejecucion",
    "Stakeholder_ID",
    "Responsable",
    "Ejecutor_ID",
    "Revisor_QA_ID",
    "Entregar_A_ID",
    "Accion_IA_Post_Entrega",
    "Fecha_Inicio",
    "Fecha_Vencimiento",
    "Avance_%",
    "Estado",
    "Notas_y_Dependencias",
]

ACCOUNTING_HEADERS = [
    "ID_Movimiento",
    "Fecha",
    "Tipo",
    "Categoria",
    "Monto",
    "Tercero",
    "Proyecto_ID",
    "Documento_Soporte_ID",
    "Estado_Conciliacion",
    "Notas",
]

CHANGES_HEADERS = [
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

GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/spreadsheets",
]


class GoogleWorkspaceConnector:
    """Cliente unificado v2.1 de Google Drive y Google Sheets con respaldo local determinista."""

    def __init__(
        self,
        sync_mode: Optional[str] = None,
        credentials_path: Optional[str] = None,
        drive_root_folder_id: Optional[str] = None,
        template_folder_id: Optional[str] = None,
        sheets_id: Optional[str] = None,
        projects_tab: Optional[str] = None,
        accounting_tab: Optional[str] = None,
        changes_tab: Optional[str] = None,
        local_store_dir: Optional[Path] = None,
    ) -> None:
        if load_dotenv is not None:
            env_file = ROOT_DIR / ".env"
            if env_file.exists():
                load_dotenv(env_file)

        self.sync_mode = (
            sync_mode or os.getenv("ENTERPRISE_OS_SYNC_MODE", "local")
        ).strip().lower()
        self.credentials_path = credentials_path or os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
        self.drive_root_folder_id = drive_root_folder_id or os.getenv("ENTERPRISE_OS_DRIVE_ROOT_FOLDER_ID", "")
        self.template_folder_id = template_folder_id or os.getenv("ENTERPRISE_OS_TEMPLATE_FOLDER_ID", "")
        self.sheets_id = sheets_id or os.getenv("ENTERPRISE_OS_SHEETS_ID", "")
        self.projects_tab = projects_tab or os.getenv(
            "ENTERPRISE_OS_SHEET_PROJECTS_TAB", "Registro_Proyectos_y_Tareas"
        )
        self.accounting_tab = accounting_tab or os.getenv(
            "ENTERPRISE_OS_SHEET_ACCOUNTING_TAB", "Registro_Contable_Ingresos_Salidas"
        )
        self.changes_tab = changes_tab or os.getenv(
            "ENTERPRISE_OS_SHEET_CHANGES_TAB", "Historial_Cambios_y_Versiones"
        )
        self.local_store_dir = Path(local_store_dir) if local_store_dir else ROOT_DIR / "data" / "runtime"
        self._drive_service = None
        self._sheets_service = None

    def is_google_api_ready(self) -> bool:
        """Indica si el entorno tiene credenciales reales y librerías listas para APIs de Google."""
        if self.sync_mode != "google_api":
            return False
        if service_account is None or build is None:
            return False
        if not self.credentials_path or not Path(self.credentials_path).exists():
            return False
        if not self.sheets_id or self.sheets_id.startswith("YOUR_"):
            return False
        return True

    def _get_services(self) -> tuple[Any, Any]:
        if not self.is_google_api_ready():
            raise RuntimeError(
                "Google API no está lista: verifique ENTERPRISE_OS_SYNC_MODE=google_api, "
                "GOOGLE_APPLICATION_CREDENTIALS y ENTERPRISE_OS_SHEETS_ID."
            )
        if self._drive_service is None or self._sheets_service is None:
            creds = service_account.Credentials.from_service_account_file(
                self.credentials_path, scopes=GOOGLE_SCOPES
            )
            self._drive_service = build("drive", "v3", credentials=creds, cache_discovery=False)
            self._sheets_service = build("sheets", "v4", credentials=creds, cache_discovery=False)
        return self._drive_service, self._sheets_service

    def _default_headers_for_tab(self, tab_name: str) -> List[str]:
        if tab_name == self.projects_tab:
            return PROJECTS_HEADERS
        if tab_name == self.accounting_tab:
            return ACCOUNTING_HEADERS
        return CHANGES_HEADERS

    def _local_table_path(self, tab_name: str) -> Path:
        return self.local_store_dir / f"{tab_name}.json"

    def _read_local_table(self, tab_name: str) -> Dict[str, Any]:
        path = self._local_table_path(tab_name)
        if not path.exists():
            return {"tab": tab_name, "headers": self._default_headers_for_tab(tab_name), "rows": []}
        return json.loads(path.read_text(encoding="utf-8"))

    def _write_local_table(self, tab_name: str, headers: List[str], rows: List[List[Any]]) -> Path:
        self.local_store_dir.mkdir(parents=True, exist_ok=True)
        path = self._local_table_path(tab_name)
        payload = {
            "tab": tab_name,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "headers": headers,
            "rows": rows,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return path

    def create_drive_folder(self, name: str, parent_id: Optional[str] = None) -> Dict[str, Any]:
        """Crea una carpeta en Google Drive (o registra en manifiesto local si está en modo local)."""
        target_parent = parent_id or self.drive_root_folder_id or "LOCAL_ROOT"
        if self.is_google_api_ready():
            drive, _ = self._get_services()
            metadata: Dict[str, Any] = {
                "name": name,
                "mimeType": "application/vnd.google-apps.folder",
            }
            if target_parent and not target_parent.startswith("YOUR_"):
                metadata["parents"] = [target_parent]
            created = drive.files().create(body=metadata, fields="id, name, webViewLink").execute()
            return {"mode": "google_api", **created}

        self.local_store_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = self.local_store_dir / "drive_manifest.json"
        manifest = (
            json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest_path.exists()
            else {"folders": [], "files": []}
        )
        folder_entry = {
            "id": f"local-folder-{len(manifest['folders']) + 1:04d}",
            "name": name,
            "parent_id": target_parent,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        manifest["folders"].append(folder_entry)
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return {"mode": "local", **folder_entry}

    def upload_or_update_file(
        self,
        local_path: Path,
        parent_id: Optional[str] = None,
        drive_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Sube un archivo a Google Drive (o lo indexa en el manifiesto local)."""
        local_path = Path(local_path)
        if not local_path.exists():
            raise FileNotFoundError(f"Archivo no encontrado para subir a Drive: {local_path}")

        target_name = drive_name or local_path.name
        target_parent = parent_id or self.drive_root_folder_id or "LOCAL_ROOT"

        if self.is_google_api_ready() and MediaFileUpload is not None:
            drive, _ = self._get_services()
            metadata: Dict[str, Any] = {"name": target_name}
            if target_parent and not target_parent.startswith("YOUR_"):
                metadata["parents"] = [target_parent]
            media = MediaFileUpload(str(local_path), resumable=True)
            uploaded = (
                drive.files()
                .create(body=metadata, media_body=media, fields="id, name, webViewLink")
                .execute()
            )
            return {"mode": "google_api", **uploaded}

        self.local_store_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = self.local_store_dir / "drive_manifest.json"
        manifest = (
            json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest_path.exists()
            else {"folders": [], "files": []}
        )
        file_entry = {
            "id": f"local-file-{len(manifest['files']) + 1:04d}",
            "name": target_name,
            "local_path": str(local_path),
            "parent_id": target_parent,
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
        }
        manifest["files"].append(file_entry)
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return {"mode": "local", **file_entry}

    def upload_template_promotion(
        self,
        promo_file_path: Path,
        template_folder_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Sincroniza una mejora anonimizada hacia la carpeta 00_PLANTILLA_BASE_Enterprise_OS."""
        target_folder = template_folder_id or self.template_folder_id or "00_PLANTILLA_BASE_Enterprise_OS"
        return self.upload_or_update_file(
            local_path=promo_file_path,
            parent_id=target_folder,
            drive_name=promo_file_path.name,
        )

    def read_sheet_records(self, tab_name: str) -> List[Dict[str, Any]]:
        """Lee filas de una pestaña de Google Sheets (o almacén local) como lista de diccionarios."""
        if self.is_google_api_ready():
            _, sheets = self._get_services()
            resp = (
                sheets.spreadsheets()
                .values()
                .get(spreadsheetId=self.sheets_id, range=f"{tab_name}!A1:Z1000")
                .execute()
            )
            values = resp.get("values", [])
            if not values:
                return []
            headers = values[0]
            records: List[Dict[str, Any]] = []
            for row in values[1:]:
                if not any(str(cell).strip() for cell in row):
                    continue
                padded = row + [""] * max(0, len(headers) - len(row))
                records.append(dict(zip(headers, padded)))
            return records

        table = self._read_local_table(tab_name)
        headers = table.get("headers", [])
        records = []
        for row in table.get("rows", []):
            padded = list(row) + [""] * max(0, len(headers) - len(row))
            records.append(dict(zip(headers, padded)))
        return records

    def upsert_sheet_records(
        self,
        tab_name: str,
        headers: List[str],
        rows: List[List[Any]],
        key_column: int = 0,
    ) -> Dict[str, Any]:
        """Inserta o actualiza registros por columna clave en Google Sheets o almacenamiento local."""
        existing = self.read_sheet_records(tab_name)
        key_name = headers[key_column]
        merged_by_key: Dict[str, List[Any]] = {}

        for rec in existing:
            key_val = str(rec.get(key_name, "")).strip()
            if key_val:
                merged_by_key[key_val] = [rec.get(h, "") for h in headers]

        for row in rows:
            padded = list(row) + [""] * max(0, len(headers) - len(row))
            key_val = str(padded[key_column]).strip()
            if key_val:
                merged_by_key[key_val] = padded

        final_rows = list(merged_by_key.values())

        if self.is_google_api_ready():
            _, sheets = self._get_services()
            values = [headers] + final_rows
            sheets.spreadsheets().values().update(
                spreadsheetId=self.sheets_id,
                range=f"{tab_name}!A1",
                valueInputOption="USER_ENTERED",
                body={"values": values},
            ).execute()
            return {
                "mode": "google_api",
                "spreadsheet_id": self.sheets_id,
                "tab": tab_name,
                "rows_count": len(final_rows),
            }

        saved_path = self._write_local_table(tab_name, headers, final_rows)
        return {
            "mode": "local",
            "tab": tab_name,
            "local_path": str(saved_path),
            "rows_count": len(final_rows),
        }

    def read_proyectos_y_tareas(self) -> List[Dict[str, Any]]:
        """Lee registros de la hoja Registro_Proyectos_y_Tareas."""
        return self.read_sheet_records(self.projects_tab)

    def sync_proyectos_y_tareas(self, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Sincroniza filas hacia la hoja Registro_Proyectos_y_Tareas."""
        rows = [[rec.get(col, "") for col in PROJECTS_HEADERS] for rec in records]
        return self.upsert_sheet_records(self.projects_tab, PROJECTS_HEADERS, rows, key_column=0)

    def read_registro_contable(self) -> List[Dict[str, Any]]:
        """Lee registros de la hoja Registro_Contable_Ingresos_Salidas."""
        return self.read_sheet_records(self.accounting_tab)

    def sync_registro_contable(self, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Sincroniza filas hacia la hoja Registro_Contable_Ingresos_Salidas."""
        rows = [[rec.get(col, "") for col in ACCOUNTING_HEADERS] for rec in records]
        return self.upsert_sheet_records(self.accounting_tab, ACCOUNTING_HEADERS, rows, key_column=0)

    def read_historial_cambios(self) -> List[Dict[str, Any]]:
        """Lee registros de la hoja Historial_Cambios_y_Versiones."""
        return self.read_sheet_records(self.changes_tab)

    def sync_historial_cambios(self, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Sincroniza filas hacia la hoja Historial_Cambios_y_Versiones."""
        rows = [[rec.get(col, "") for col in CHANGES_HEADERS] for rec in records]
        return self.upsert_sheet_records(self.changes_tab, CHANGES_HEADERS, rows, key_column=0)
