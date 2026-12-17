#!/usr/bin/env python3
"""Sincronizador de design_tokens.json -> web/css/tokens.css (y espejo web/data/tokens.json).

Valida la estructura de tokens y los códigos HEX de marca y semáforos KPI,
generando variables CSS deterministas consumidas por el tablero directivo.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_INPUT_PATH = ROOT_DIR / "config" / "design_tokens.json"
DEFAULT_OUTPUT_CSS_PATH = ROOT_DIR / "web" / "css" / "tokens.css"
DEFAULT_MIRROR_JSON_PATH = ROOT_DIR / "web" / "data" / "tokens.json"

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
REQUIRED_TOP_SECTIONS = ("meta", "colors", "kpi_semaforos", "typography", "layout")
REQUIRED_SEMAFOROS = ("VERDE", "AMBAR", "ROJO")
REQUIRED_SEMAFORO_FIELDS = ("color", "bg", "text", "border")


def validate_tokens(tokens: Dict[str, Any]) -> List[str]:
    """Valida esquema y códigos HEX en design_tokens.json. Retorna lista de errores."""
    errors: List[str] = []

    if not isinstance(tokens, dict):
        return ["El archivo de tokens debe ser un objeto JSON válido."]

    for section in REQUIRED_TOP_SECTIONS:
        if section not in tokens or not isinstance(tokens[section], dict):
            errors.append(f"Falta la sección obligatoria '{section}' o no es un objeto.")

    colors = tokens.get("colors")
    if isinstance(colors, dict):
        if not colors:
            errors.append("La sección 'colors' no puede estar vacía.")
        for key, value in colors.items():
            if not isinstance(value, str) or not HEX_COLOR_RE.match(value):
                errors.append(f"Color inválido en colors.{key}: '{value}' (esperado #RRGGBB).")

    semaforos = tokens.get("kpi_semaforos")
    if isinstance(semaforos, dict):
        for estado in REQUIRED_SEMAFOROS:
            if estado not in semaforos or not isinstance(semaforos[estado], dict):
                errors.append(f"Falta el semáforo obligatorio kpi_semaforos.{estado}.")
                continue
            for field in REQUIRED_SEMAFORO_FIELDS:
                val = semaforos[estado].get(field)
                if not isinstance(val, str) or not HEX_COLOR_RE.match(val):
                    errors.append(
                        f"Color inválido en kpi_semaforos.{estado}.{field}: '{val}' (esperado #RRGGBB)."
                    )

    typography = tokens.get("typography")
    if isinstance(typography, dict):
        for font_key in ("font_sans", "font_mono"):
            if not typography.get(font_key):
                errors.append(f"Falta typography.{font_key}.")

    return errors


def _kebab(name: str) -> str:
    return name.strip().lower().replace("_", "-")


def generate_css(tokens: Dict[str, Any]) -> str:
    """Genera el contenido determinista de web/css/tokens.css a partir de design_tokens.json."""
    meta = tokens.get("meta", {})
    colors = tokens.get("colors", {})
    semaforos = tokens.get("kpi_semaforos", {})
    typography = tokens.get("typography", {})
    layout = tokens.get("layout", {})

    lines: List[str] = [
        "/* =============================================================================",
        f" * {meta.get('name', 'Enterprise-OS Design System')} v{meta.get('version', '1.0.0')}",
        " * ARCHIVO GENERADO AUTOMATICAMENTE DESDE config/design_tokens.json",
        " * NO EDITAR MANUALMENTE — Ejecute: python src/sync_tokens.py",
        " * ============================================================================= */",
        "",
        ":root {",
        "  /* Colores de Marca, Superficies y Tipografía */",
    ]

    for key, value in colors.items():
        lines.append(f"  --eos-color-{_kebab(key)}: {value};")

    lines.append("")
    lines.append("  /* Semáforos KPI (Verde / Ámbar / Rojo) */")
    for estado in REQUIRED_SEMAFOROS:
        style = semaforos.get(estado, {})
        estado_slug = estado.lower()
        for prop in REQUIRED_SEMAFORO_FIELDS:
            if prop in style:
                lines.append(f"  --kpi-{estado_slug}-{_kebab(prop)}: {style[prop]};")

    lines.append("")
    lines.append("  /* Tipografía */")
    if "font_sans" in typography:
        lines.append(f"  --eos-font-sans: {typography['font_sans']};")
    if "font_mono" in typography:
        lines.append(f"  --eos-font-mono: {typography['font_mono']};")
    for key, val in typography.get("scale", {}).items():
        lines.append(f"  --eos-text-{_kebab(key)}: {val};")
    for key, val in typography.get("weights", {}).items():
        lines.append(f"  --eos-weight-{_kebab(key)}: {val};")
    for key, val in typography.get("line_heights", {}).items():
        lines.append(f"  --eos-leading-{_kebab(key)}: {val};")

    lines.append("")
    lines.append("  /* Layout, Espaciado y Elevación */")
    for key, val in layout.items():
        lines.append(f"  --eos-{_kebab(key)}: {val};")

    lines.extend(
        [
            "}",
            "",
            "/* Clases utilitarias de Semáforos KPI */",
            ".semaforo-verde {",
            "  color: var(--kpi-verde-text);",
            "  background-color: var(--kpi-verde-bg);",
            "  border-color: var(--kpi-verde-border);",
            "}",
            ".semaforo-ambar {",
            "  color: var(--kpi-ambar-text);",
            "  background-color: var(--kpi-ambar-bg);",
            "  border-color: var(--kpi-ambar-border);",
            "}",
            ".semaforo-rojo {",
            "  color: var(--kpi-rojo-text);",
            "  background-color: var(--kpi-rojo-bg);",
            "  border-color: var(--kpi-rojo-border);",
            "}",
            "",
        ]
    )
    return "\n".join(lines)


def sync_design_tokens(
    input_path: Path = DEFAULT_INPUT_PATH,
    output_css_path: Path = DEFAULT_OUTPUT_CSS_PATH,
    mirror_json_path: Optional[Path] = DEFAULT_MIRROR_JSON_PATH,
    check_only: bool = False,
) -> Dict[str, Any]:
    """Valida tokens y genera o verifica web/css/tokens.css y el espejo JSON web."""
    input_path = Path(input_path)
    output_css_path = Path(output_css_path)
    mirror_json_path = Path(mirror_json_path) if mirror_json_path else None

    if not input_path.exists():
        raise FileNotFoundError(f"No se encontró el archivo de tokens: {input_path}")

    with input_path.open("r", encoding="utf-8") as fh:
        tokens = json.load(fh)

    errors = validate_tokens(tokens)
    if errors:
        raise ValueError("Errores de validación en design_tokens.json:\n- " + "\n- ".join(errors))

    expected_css = generate_css(tokens)
    expected_json = json.dumps(tokens, ensure_ascii=False, indent=2) + "\n"

    if check_only:
        css_in_sync = (
            output_css_path.exists()
            and output_css_path.read_text(encoding="utf-8") == expected_css
        )
        json_in_sync = True
        if mirror_json_path is not None:
            json_in_sync = (
                mirror_json_path.exists()
                and mirror_json_path.read_text(encoding="utf-8") == expected_json
            )
        if not css_in_sync or not json_in_sync:
            raise RuntimeError(
                "Desincronización detectada: ejecute `python src/sync_tokens.py` para regenerar web/css/tokens.css."
            )
        return {
            "status": "ok",
            "mode": "check",
            "input": str(input_path),
            "css_output": str(output_css_path),
            "in_sync": True,
        }

    output_css_path.parent.mkdir(parents=True, exist_ok=True)
    output_css_path.write_text(expected_css, encoding="utf-8")

    if mirror_json_path is not None:
        mirror_json_path.parent.mkdir(parents=True, exist_ok=True)
        mirror_json_path.write_text(expected_json, encoding="utf-8")

    return {
        "status": "ok",
        "mode": "sync",
        "input": str(input_path),
        "css_output": str(output_css_path),
        "mirror_json": str(mirror_json_path) if mirror_json_path else None,
        "variables_count": expected_css.count("--"),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Valida config/design_tokens.json y genera web/css/tokens.css."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_PATH, help="Ruta a design_tokens.json")
    parser.add_argument("--output-css", type=Path, default=DEFAULT_OUTPUT_CSS_PATH, help="Ruta destino CSS")
    parser.add_argument(
        "--mirror-json",
        type=Path,
        default=DEFAULT_MIRROR_JSON_PATH,
        help="Ruta espejo JSON para el dashboard web",
    )
    parser.add_argument(
        "--no-mirror-json",
        action="store_true",
        help="Omite la escritura de web/data/tokens.json",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verifica validez y sincronización sin modificar archivos (ideal para CI/CD)",
    )
    args = parser.parse_args(argv)

    mirror = None if args.no_mirror_json else args.mirror_json
    try:
        result = sync_design_tokens(
            input_path=args.input,
            output_css_path=args.output_css,
            mirror_json_path=mirror,
            check_only=args.check,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
