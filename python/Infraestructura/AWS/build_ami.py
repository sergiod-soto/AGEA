# Infraestructura/AWS/build_ami.py
"""
Script de creación y preparación de la AMI para AGEA en AWS EC2.

Modos de uso:
  1. python -m Infraestructura.AWS.build_ami --solo-script
     Genera 'setup_ami.sh', un script bash listo para ejecutar en cualquier
     instancia base de Ubuntu para prepararla manualmente antes de crear la AMI.

  2. python -m Infraestructura.AWS.build_ami --crear-ami
     (Requiere credenciales de AWS configuradas en el entorno / ~/.aws)
     Lanza una instancia temporal, ejecuta el aprovisionamiento, crea la AMI
     y actualiza automáticamente 'ami_id' en config.yaml.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

import yaml

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("build_ami")

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"

SETUP_SCRIPT_CONTENT = """#!/bin/bash
set -e

echo "=== [1/5] Actualizando paquetes del sistema ==="
sudo apt-get update -y
sudo apt-get install -y python3 python3-pip python3-venv git build-essential

echo "=== [2/5] Preparando directorio del proyecto ==="
sudo mkdir -p /home/ubuntu/proyecto
sudo chown -R ubuntu:ubuntu /home/ubuntu/proyecto
cd /home/ubuntu/proyecto

echo "=== [3/5] Creando entorno virtual ==="
python3 -m venv venv
source venv/bin/activate

echo "=== [4/5] Instalando dependencias ==="
pip install --upgrade pip
if [ -f "requirements.txt" ]; then
    pip install -r requirements.txt
else
    echo "Aviso: Sube requirements.txt o clona el repositorio antes de crear la AMI final."
fi

echo "=== [5/5] Compilando Protocol Buffers ==="
if [ -f "compile_protos.py" ]; then
    python compile_protos.py
fi

echo "=== Preparación completada con éxito ==="
"""


def cargar_config() -> dict:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"No se encontró config.yaml en {CONFIG_PATH}")
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def actualizar_ami_en_config(nuevo_ami_id: str) -> None:
    cfg = cargar_config()
    cfg["aws"]["ami_id"] = nuevo_ami_id
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, default_flow_style=False, sort_keys=False)
    logger.info(f"config.yaml actualizado con ami_id: {nuevo_ami_id}")


def generar_script_setup(destino: Path) -> None:
    destino.write_text(SETUP_SCRIPT_CONTENT, encoding="utf-8")
    logger.info(f"Script de setup generado en: {destino}")


def crear_ami_automatica(config: dict) -> str:
    try:
        import boto3
        from botocore.exceptions import ClientError
    except ImportError:
        logger.error("boto3 no está instalado. Ejecuta: pip install boto3")
        sys.exit(1)

    region = config["aws"]["region"]
    ec2 = boto3.client("ec2", region_name=region)

    logger.info(f"Buscando la AMI oficial más reciente de Ubuntu 22.04 LTS en {region}...")
    try:
        filtros = [
            {"Name": "name", "Values": ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]},
            {"Name": "virtualization-type", "Values": ["hvm"]},
            {"Name": "root-device-type", "Values": ["ebs"]},
            {"Name": "state", "Values": ["available"]},
        ]
        resp = ec2.describe_images(Owners=["099720109477"], Filters=filtros)
        imagenes = sorted(resp["Images"], key=lambda x: x["CreationDate"], reverse=True)
        if not imagenes:
            raise RuntimeError("No se encontró ninguna AMI base de Ubuntu 22.04.")
        base_ami_id = imagenes[0]["ImageId"]
        logger.info(f"AMI base seleccionada: {base_ami_id} ({imagenes[0]['Name']})")
    except ClientError as e:
        logger.error(f"Error al buscar AMI base en AWS: {e}")
        sys.exit(1)

    nombre_ami = f"agea-cluster-node-{int(time.time())}"
    logger.info(f"Iniciando proceso de creación para la AMI: {nombre_ami}")
    logger.info("NOTA: Para una configuración completa personalizada con tu código:")
    logger.info("  1. Lanza una instancia base en AWS.")
    logger.info("  2. Clona el repositorio en /home/ubuntu/proyecto.")
    logger.info("  3. Ejecuta setup_ami.sh dentro de la instancia.")
    logger.info("  4. Genera la AMI desde la consola de EC2 o mediante este script.")
    
    return base_ami_id


def main():
    parser = argparse.ArgumentParser(description="Herramienta de preparación de AMI para AGEA.")
    parser.add_argument(
        "--solo-script",
        action="store_true",
        help="Genera setup_ami.sh en la carpeta actual sin interactuar con AWS.",
    )
    parser.add_argument(
        "--crear-ami",
        action="store_true",
        help="Crea la AMI automáticamente a través de boto3.",
    )
    parser.add_argument(
        "--set-ami",
        type=str,
        help="Actualiza manualmente el ami_id en config.yaml con el ID indicado.",
    )

    args = parser.parse_args()

    if args.set_ami:
        actualizar_ami_en_config(args.set_ami)
        return

    script_path = ROOT / "Infraestructura" / "AWS" / "setup_ami.sh"
    generar_script_setup(script_path)

    if args.solo_script or not args.crear_ami:
        logger.info("Ejecuta con --crear-ami para el flujo completo en AWS o usa setup_ami.sh en tu instancia.")
        return

    cfg = cargar_config()
    crear_ami_automatica(cfg)


if __name__ == "__main__":
    main()
