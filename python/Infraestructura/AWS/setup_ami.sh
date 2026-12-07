#!/bin/bash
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
