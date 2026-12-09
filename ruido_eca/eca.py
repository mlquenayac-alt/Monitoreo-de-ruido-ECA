"""ECA para Ruido – D.S. N° 085-2003-PCM (valores en dB(A) para LAeqT)."""
from __future__ import annotations
from datetime import date, datetime, time

ZONAS = (
    "Zona de protección especial",
    "Zona residencial",
    "Zona comercial",
    "Zona industrial",
)

ECA_LAEQT = {
    "Zona de protección especial": {"diurno": 50, "nocturno": 40},
    "Zona residencial": {"diurno": 60, "nocturno": 50},
    "Zona comercial": {"diurno": 70, "nocturno": 60},
    "Zona industrial": {"diurno": 80, "nocturno": 70},
}

HORARIOS = {"diurno": "07:01 a 22:00 h", "nocturno": "22:01 a 07:00 h"}


def _minutos(hora) -> int:
    if isinstance(hora, (time, datetime)):
        return hora.hour * 60 + hora.minute
    h, m = str(hora).strip().split(":")[:2]
    return int(h) * 60 + int(m)


def horario_de(hora) -> str:
    """Devuelve 'diurno' (07:01–22:00) o 'nocturno' (22:01–07:00)."""
    return "diurno" if 7 * 60 + 1 <= _minutos(hora) <= 22 * 60 else "nocturno"


def limite_eca(zona: str, horario: str):
    """Límite ECA en dB(A); None si la zona/horario no existe."""
    return ECA_LAEQT.get(zona, {}).get(horario)


def certificado_vigente(vence, fecha_medicion) -> bool | None:
    """True si el certificado vence en o después de la fecha de medición. None si faltan datos."""
    try:
        v = date.fromisoformat(str(vence)[:10])
        f = date.fromisoformat(str(fecha_medicion)[:10])
    except ValueError:
        return None
    return v >= f
