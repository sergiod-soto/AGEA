# Tests/Infraestructura/Remoto/Integracion/test_consola_loop.py
"""
Prueba iniciar() simulando stdin, sin gRPC real (comunicaciones=None
basta: ninguna de las líneas usadas aquí llega a tocarlo).
"""

import json
from unittest.mock import AsyncMock, MagicMock
import pytest

from Infraestructura.Gestores.Consola.consola import iniciar
from Infraestructura.Gestores.Consola.registry import ACCIONES, buscar_accion
from Infraestructura.Gestores.Consola.Acciones.datos import (
    _parse_tipo_dato,
    _datos_terreno,
    _datos_atmosfera,
)


def _simular_input(monkeypatch, lineas: list[str]):
    """
    Sustituye asyncio.to_thread(input, prompt) por un generador que
    devuelve las líneas dadas en orden, y EOFError si se piden más de
    las que hay -- así el bucle de consola termina solo si algo se
    queda esperando indefinidamente.
    """
    iterador = iter(lineas)

    async def _fake_to_thread(func, *args, **kwargs):
        try:
            return next(iterador)
        except StopIteration:
            raise EOFError

    monkeypatch.setattr("asyncio.to_thread", _fake_to_thread)


async def test_ayuda_piedra_luego_salir_no_revienta(monkeypatch, capsys):
    _simular_input(monkeypatch, ["ayuda piedra", "salir"])

    await iniciar(comunicaciones=None)

    salida = capsys.readouterr().out
    assert "Traceback" not in salida
    assert "Piedra" in salida
    assert "Cerrando consola" in salida


async def test_comando_desconocido_no_revienta(monkeypatch, capsys):
    _simular_input(monkeypatch, ["esto_no_existe", "salir"])

    await iniciar(comunicaciones=None)

    salida = capsys.readouterr().out
    assert "Comando desconocido" in salida


async def test_eof_termina_limpio(monkeypatch, capsys):
    _simular_input(monkeypatch, [])  # primer input() ya lanza EOFError

    await iniciar(comunicaciones=None)  # no debe colgarse ni reventar

    salida = capsys.readouterr().out
    assert "Traceback" not in salida


async def test_listado_comandos_muestra_numeros(monkeypatch, capsys):
    _simular_input(monkeypatch, ["ayuda", "salir"])

    await iniciar(comunicaciones=None)

    salida = capsys.readouterr().out
    assert "1. crear_elemento" in salida
    assert "2. datos" in salida


def test_buscar_accion_por_numero_y_nombre():
    accion_1 = buscar_accion("1")
    assert accion_1 is not None
    assert accion_1.nombre == "crear_elemento"

    accion_crear_espacio = buscar_accion("crear elemento")
    assert accion_crear_espacio is not None
    assert accion_crear_espacio.nombre == "crear_elemento"

    accion_2 = buscar_accion("2")
    assert accion_2 is not None
    assert accion_2.nombre == "datos"

    accion_datos = buscar_accion("datos")
    assert accion_datos is not None
    assert accion_datos.num == 2

    accion_3 = buscar_accion("3")
    assert accion_3 is not None
    assert accion_3.nombre == "cambiar_atmosfera"
    assert accion_3.num == 3

    assert buscar_accion("clima") == accion_3
    assert buscar_accion("modificar_atmosfera") == accion_3

    accion_4 = buscar_accion("4")
    assert accion_4 is not None
    assert accion_4.nombre == "id"
    assert accion_4.num == 4


def test_datos_parse_subcomandos_por_numero_y_texto():
    # Opción 1: Terreno
    assert _parse_tipo_dato("1") == "terreno"
    assert _parse_tipo_dato("terreno") == "terreno"
    assert _parse_tipo_dato("zona") == "terreno"

    # Opción 2: Bots
    assert _parse_tipo_dato("2") == "bots"
    assert _parse_tipo_dato("bots") == "bots"

    # Opción 3: Atmosfera
    assert _parse_tipo_dato("3") == "atmosfera"
    assert _parse_tipo_dato("atmosfera") == "atmosfera"
    assert _parse_tipo_dato("clima") == "atmosfera"

    with pytest.raises(ValueError):
        _parse_tipo_dato("4")

    with pytest.raises(ValueError):
        _parse_tipo_dato("invalido")


async def test_datos_terreno_ejecucion(monkeypatch):
    _simular_input(monkeypatch, ["0,0", "5,5", "Peso"])

    fake_resp = MagicMock()
    fake_resp.ok = True
    fake_resp.datos = b'{"suelo": []}'

    comms = MagicMock()
    comms.consultar_representar = AsyncMock(return_value=fake_resp)

    resultado = await _datos_terreno(comms)
    assert "Terreno (0, 0) - (5, 5)" in resultado
    comms.consultar_representar.assert_called_once_with(
        min_pos=(0, 0), max_pos=(5, 5), incluir=["Peso"]
    )


async def test_datos_atmosfera_ejecucion(monkeypatch):
    _simular_input(monkeypatch, ["2,3", ""])  # Coordenada 2,3 y enter para región opcional

    payload = {
        "atmosfera": {
            "radiacion": 850.0,
            "porcentaje_sol": 85.0,
            "porcentaje_lluvia": 0.0,
            "temperatura_aire": 295.15,
            "temperatura_suelo": 297.15,
            "presion": 101325.0,
            "viento": {"intensidad": 3.5, "direccion": {"x": 1.0, "y": 0.0}},
            "humedad_absoluta": 0.008,
            "humedad_relativa": 55.0,
            "nube": 0.0,
            "lluvia": 0.0,
        },
        "tiempo": {"dia": 2, "hora": 14, "minuto": 30, "segundo": 0},
    }

    fake_resp = MagicMock()
    fake_resp.ok = True
    fake_resp.datos = json.dumps(payload).encode("utf-8")

    comms = MagicMock()
    comms.consultar_representar = AsyncMock(return_value=fake_resp)

    resultado = await _datos_atmosfera(comms)
    assert "Atmósfera (2, 3)" in resultado
    assert "Sol / Radiación: 85.0%" in resultado
    assert "22.0°C" in resultado  # 295.15 - 273.15 = 22.0 °C
    assert "3.50 m/s" in resultado
    comms.consultar_representar.assert_called_once_with(
        min_pos=(2, 3), max_pos=(3, 4), incluir=[]
    )


async def test_loop_seleccionar_por_numero(monkeypatch, capsys):
    fake_resp = MagicMock()
    fake_resp.ok = True
    fake_resp.datos = b'{"suelo": []}'

    comms = MagicMock()
    comms.consultar_representar = AsyncMock(return_value=fake_resp)

    # 1. Escribir "2" para entrar a 'datos'
    # 2. Escribir "1" para elegir 'terreno'
    # 3. 0,0 min_pos
    # 4. 2,2 max_pos
    # 5. Enter (sin comportamientos)
    # 6. salir
    _simular_input(monkeypatch, ["2", "1", "0,0", "2,2", "", "salir"])

    await iniciar(comunicaciones=comms)

    salida = capsys.readouterr().out
    assert "Terreno (0, 0) - (2, 2)" in salida
    assert "Cerrando consola" in salida



async def test_cambiar_atmosfera_preajuste_interactivo(monkeypatch):
    from Infraestructura.Gestores.Consola.Acciones.cambiar_atmosfera import _handler

    # 1. Pos inicial: 0,0
    # 2. Pos final: Enter (None)
    # 3. Opción: 1 (Preajuste)
    # 4. Preajuste: 3 (Lluvia)
    _simular_input(monkeypatch, ["0,0", "", "1", "3"])

    comms = MagicMock()
    comms.cambiar_atmosfera = AsyncMock(return_value=(True, "", 1))

    res = await _handler(comms)
    assert "Atmósfera actualizada con éxito" in res
    assert "1 celda(s)" in res
    comms.cambiar_atmosfera.assert_called_once()
    call_args = comms.cambiar_atmosfera.call_args[1]
    assert call_args["pos"] == (0, 0)
    assert call_args["max_pos"] is None
    assert call_args["patch"]["lluvia"] > 0
    assert call_args["patch"]["nube"] > 0


async def test_cambiar_atmosfera_temperatura_region(monkeypatch):
    from Infraestructura.Gestores.Consola.Acciones.cambiar_atmosfera import _handler

    # 1. Pos inicial: 0,0
    # 2. Pos final: 10,10
    # 3. Opción: 2 (Temperatura)
    # 4. Valor: 25.0 °C
    _simular_input(monkeypatch, ["0,0", "10,10", "2", "25.0"])

    comms = MagicMock()
    comms.cambiar_atmosfera = AsyncMock(return_value=(True, "", 4))

    res = await _handler(comms)
    assert "4 celda(s)" in res
    comms.cambiar_atmosfera.assert_called_once_with(
        pos=(0, 0),
        patch={"temperatura": 298.15, "temperatura_suelo": 298.15},
        max_pos=(10, 10),
        todo_el_mapa=False,
    )


async def test_comando_consola_logica_cambiar_atmosfera():
    from Infraestructura.Gestores.Mundo.LogicaMundo.ComandosConsola.cambiar_atmosfera import (
        handle,
    )
    import json

    mock_logica = MagicMock()
    mock_logica.actualizar_atmosfera = AsyncMock(return_value=(True, ""))

    payload = json.dumps({
        "pos": [1, 2],
        "patch": {"temperatura": 300.0, "nube": 0.05},
    }).encode("utf-8")

    resp_raw = await handle(mock_logica, payload)
    resp = json.loads(resp_raw.decode("utf-8"))
    assert resp["ok"] is True
    assert resp["celdas_actualizadas"] == 1
    mock_logica.actualizar_atmosfera.assert_called_once_with(
        (1, 2), {"temperatura": 300.0, "nube": 0.05}
    )


async def test_comando_consola_logica_cambiar_atmosfera_region():
    from Infraestructura.Gestores.Mundo.LogicaMundo.ComandosConsola.cambiar_atmosfera import (
        handle,
    )
    import json

    mock_logica = MagicMock()
    mock_logica._pos_atmosfera.side_effect = lambda pos: (pos[0] // 5, pos[1] // 5)
    mock_logica._lock = MagicMock()
    mock_logica._lock.__aenter__ = AsyncMock()
    mock_logica._lock.__aexit__ = AsyncMock()
    mock_logica.mundo.obtener_atmosfera.return_value = MagicMock()
    mock_logica.mundo.actualizar_atmosfera = MagicMock()

    payload = json.dumps({
        "pos": [0, 0],
        "max_pos": [5, 5],
        "patch": {"radiacion": 500.0},
    }).encode("utf-8")

    resp_raw = await handle(mock_logica, payload)
    resp = json.loads(resp_raw.decode("utf-8"))
    assert resp["ok"] is True
    # (0,0) -> (0,0) and (5,5) -> (1,1): 2x2 = 4 celdas de atmósfera
    assert resp["celdas_actualizadas"] == 4
    assert mock_logica.mundo.actualizar_atmosfera.call_count == 4


def test_preset_lluvia_no_se_evapora_en_simulacion():
    from vectors import Vector2
    from Core.Entities.Mundo.Atmosfera.celda_atmosfera import Celda_Atmosfera
    from Infraestructura.Gestores.Transporte import celda_atmosfera_proto
    from Infraestructura.Gestores.Mundo.Sector.sector import Sector, SectorMode
    from Infraestructura.Gestores.Consola.Acciones.cambiar_atmosfera import PREAJUSTES

    s = Sector()
    s.set_mode(SectorMode.ACTIVO)
    c00 = Celda_Atmosfera((0, 0), Vector2(0, 0))
    c00.registrar_suelo((0, 0), tasa_conversion=50.0, inercia=100000.0)
    s._atmosfera.set(0, 0, c00)

    patch_lluvia = PREAJUSTES["3"]["patch"]
    c00.aplicar_patch(patch_lluvia)
    proto = celda_atmosfera_proto.a_proto(c00)
    s.aplicar_parches_atmosfera(1, [proto])

    # Simular 10 ticks consecutivos: nube y lluvia deben persistir
    for tick in range(1, 11):
        s._avanzar_atmosfera(tick)
        celda = s._atmosfera.get(0, 0)
        assert celda.nube.valor > 0.0, f"Nube se evaporó en tick {tick}"
        assert celda.lluvia.valor > 0.0, f"Lluvia se detuvo en tick {tick}"
        assert celda.humedad_relativa.valor >= 95.0, f"Humedad relativa cayó en tick {tick}"
        rep = celda.representar()
        assert rep["porcentaje_lluvia"] >= 50.0, f"Porcentaje de lluvia cayó en tick {tick}"


async def test_cambiar_atmosfera_todo_el_mapa_interactivo(monkeypatch):
    from Infraestructura.Gestores.Consola.Acciones.cambiar_atmosfera import _handler
    from unittest.mock import AsyncMock, MagicMock

    # 1. Ámbito: "1" (Todo el mapa)
    # 2. Qué modificar: "1" (Preajuste)
    # 3. Preajuste: "4" (Tormenta)
    _simular_input(monkeypatch, ["1", "1", "4"])

    comms = MagicMock()
    comms.cambiar_atmosfera = AsyncMock(return_value=(True, "", 81))

    res = await _handler(comms)
    assert "81 celda(s) (todo el mapa)" in res
    comms.cambiar_atmosfera.assert_called_once()
    call_args = comms.cambiar_atmosfera.call_args[1]
    assert call_args["todo_el_mapa"] is True
    assert call_args["pos"] is None
    assert call_args["max_pos"] is None
    assert call_args["patch"]["nube"] >= 0.001


async def test_comando_consola_logica_cambiar_atmosfera_todo_el_mapa():
    from Infraestructura.Gestores.Mundo.LogicaMundo.ComandosConsola.cambiar_atmosfera import handle
    import json
    from unittest.mock import AsyncMock, MagicMock

    mock_logica = MagicMock()
    mock_logica._lock = MagicMock()
    mock_logica._lock.__aenter__ = AsyncMock()
    mock_logica._lock.__aexit__ = AsyncMock()
    # Simular 9 celdas en malla_atmosfera
    mock_logica.mundo.malla_atmosfera = {
        (x, y): MagicMock() for x in range(3) for y in range(3)
    }
    mock_logica.mundo.actualizar_atmosfera = MagicMock()

    payload = json.dumps({
        "todo_el_mapa": True,
        "patch": {"radiacion": 850.0},
    }).encode("utf-8")

    resp_raw = await handle(mock_logica, payload)
    resp = json.loads(resp_raw.decode("utf-8"))
    assert resp["ok"] is True
    assert resp["celdas_actualizadas"] == 9
    assert mock_logica.mundo.actualizar_atmosfera.call_count == 9
