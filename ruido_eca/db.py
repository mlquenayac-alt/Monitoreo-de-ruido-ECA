"""Persistencia en SQLite (un archivo local, sin servidor)."""
from __future__ import annotations
import sqlite3
from contextlib import contextmanager
import pandas as pd

DB_PATH = "ruido.db"

CAMPOS_CAMPANA = [
    "nombre", "encargado", "institucion", "marco_legal", "observaciones",
    "sono_marca", "sono_modelo", "sono_serie", "sono_clase",
    "sono_cert_n", "sono_cert_emision", "sono_cert_vence",
    "cal_marca", "cal_modelo", "cal_serie", "cal_nivel_db",
    "cal_cert_n", "cal_cert_emision", "cal_cert_vence",
    "cal_antes_db", "cal_despues_db",
]
CAMPOS_MEDICION = [
    "estacion_codigo", "fecha", "hora_inicio", "duracion_min",
    "laeqt", "lmax", "lmin", "l10", "l50", "l90", "ruido_fondo",
    "temperatura", "humedad", "viento_ms", "viento_dir", "precipitacion", "observaciones",
]

MARCO_LEGAL_DEFECTO = (
    "Ley N° 28611, Ley General del Ambiente (art. 115, ruidos y vibraciones).\n"
    "D.S. N° 085-2003-PCM, Reglamento de Estándares Nacionales de Calidad Ambiental para Ruido.\n"
    "R.M. N° 227-2013-MINAM, Protocolo Nacional de Monitoreo de Ruido Ambiental.\n"
    "NTP-ISO 1996-1 y NTP-ISO 1996-2, Acústica: descripción, medición y evaluación del ruido ambiental."
)

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS campanas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    {', '.join(c + ' TEXT' for c in CAMPOS_CAMPANA)}
);
CREATE TABLE IF NOT EXISTS estaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campana_id INTEGER NOT NULL REFERENCES campanas(id) ON DELETE CASCADE,
    codigo TEXT NOT NULL, descripcion TEXT, zonificacion TEXT NOT NULL,
    utm_este REAL, utm_norte REAL, utm_zona TEXT DEFAULT '19S',
    UNIQUE (campana_id, codigo)
);
CREATE TABLE IF NOT EXISTS mediciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campana_id INTEGER NOT NULL REFERENCES campanas(id) ON DELETE CASCADE,
    estacion_codigo TEXT NOT NULL, fecha TEXT NOT NULL, hora_inicio TEXT NOT NULL,
    duracion_min REAL, laeqt REAL, lmax REAL, lmin REAL, l10 REAL, l50 REAL, l90 REAL,
    ruido_fondo REAL, temperatura REAL, humedad REAL, viento_ms REAL,
    viento_dir TEXT, precipitacion TEXT, observaciones TEXT
);
"""


@contextmanager
def _conn():
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db(ruta: str | None = None) -> None:
    global DB_PATH
    if ruta:
        DB_PATH = ruta
    with _conn() as c:
        c.executescript(_SCHEMA)


def crear_campana(nombre: str, **campos) -> int:
    campos = {k: v for k, v in campos.items() if k in CAMPOS_CAMPANA and k != "nombre"}
    campos.setdefault("marco_legal", MARCO_LEGAL_DEFECTO)
    cols = ["nombre"] + list(campos)
    with _conn() as c:
        cur = c.execute(
            f"INSERT INTO campanas ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
            [nombre] + list(campos.values()),
        )
        return cur.lastrowid


def listar_campanas() -> pd.DataFrame:
    with _conn() as c:
        return pd.read_sql_query("SELECT id, nombre, encargado FROM campanas ORDER BY id DESC", c)


def obtener_campana(campana_id: int) -> dict:
    with _conn() as c:
        c.row_factory = sqlite3.Row
        fila = c.execute("SELECT * FROM campanas WHERE id=?", (campana_id,)).fetchone()
        return dict(fila) if fila else {}


def actualizar_campana(campana_id: int, **campos) -> None:
    campos = {k: v for k, v in campos.items() if k in CAMPOS_CAMPANA}
    if not campos:
        return
    with _conn() as c:
        c.execute(
            f"UPDATE campanas SET {', '.join(k + '=?' for k in campos)} WHERE id=?",
            list(campos.values()) + [campana_id],
        )


def eliminar_campana(campana_id: int) -> None:
    with _conn() as c:
        c.execute("DELETE FROM campanas WHERE id=?", (campana_id,))


def guardar_estacion(campana_id, codigo, zonificacion, descripcion="", utm_este=None, utm_norte=None, utm_zona="19S"):
    with _conn() as c:
        c.execute(
            """INSERT INTO estaciones (campana_id,codigo,descripcion,zonificacion,utm_este,utm_norte,utm_zona)
               VALUES (?,?,?,?,?,?,?)
               ON CONFLICT(campana_id,codigo) DO UPDATE SET descripcion=excluded.descripcion,
               zonificacion=excluded.zonificacion, utm_este=excluded.utm_este,
               utm_norte=excluded.utm_norte, utm_zona=excluded.utm_zona""",
            (campana_id, codigo.strip(), descripcion, zonificacion, utm_este, utm_norte, utm_zona),
        )


def estaciones_df(campana_id: int) -> pd.DataFrame:
    with _conn() as c:
        return pd.read_sql_query(
            "SELECT codigo, descripcion, zonificacion, utm_este, utm_norte, utm_zona "
            "FROM estaciones WHERE campana_id=? ORDER BY codigo", c, params=(campana_id,))


def eliminar_estacion(campana_id: int, codigo: str) -> None:
    with _conn() as c:
        c.execute("DELETE FROM estaciones WHERE campana_id=? AND codigo=?", (campana_id, codigo))


def insertar_medicion(campana_id: int, **datos) -> None:
    datos = {k: v for k, v in datos.items() if k in CAMPOS_MEDICION}
    cols = ["campana_id"] + list(datos)
    with _conn() as c:
        c.execute(
            f"INSERT INTO mediciones ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
            [campana_id] + list(datos.values()),
        )


def importar_csv(campana_id: int, df: pd.DataFrame) -> int:
    faltan = {"estacion_codigo", "fecha", "hora_inicio", "laeqt"} - set(df.columns)
    if faltan:
        raise ValueError(f"Faltan columnas obligatorias: {', '.join(sorted(faltan))}")
    n = 0
    for fila in df.to_dict("records"):
        limpio = {k: (None if pd.isna(v) else v) for k, v in fila.items()}
        limpio["fecha"] = str(limpio["fecha"])[:10]
        limpio["hora_inicio"] = str(limpio["hora_inicio"])[:5]
        insertar_medicion(campana_id, **limpio)
        n += 1
    return n


def mediciones_df(campana_id: int) -> pd.DataFrame:
    with _conn() as c:
        return pd.read_sql_query(
            "SELECT id, " + ", ".join(CAMPOS_MEDICION) + " FROM mediciones WHERE campana_id=? "
            "ORDER BY fecha, hora_inicio, estacion_codigo", c, params=(campana_id,))


def eliminar_medicion(medicion_id: int) -> None:
    with _conn() as c:
        c.execute("DELETE FROM mediciones WHERE id=?", (medicion_id,))
