"""Datos ficticios de demostración (no son mediciones reales)."""
from __future__ import annotations
import numpy as np
from . import db


def cargar_ejemplo() -> int:
    rng = np.random.default_rng(42)
    cid = db.crear_campana(
        "Campaña de ejemplo – Tacna",
        encargado="Ing. Nombre Apellido (CIP 00000)", institucion="Institución de ejemplo",
        sono_marca="Marca", sono_modelo="Modelo-X", sono_serie="SN-0001", sono_clase="Clase 1",
        sono_cert_n="CERT-S-2026-001", sono_cert_emision="2026-03-10", sono_cert_vence="2027-03-10",
        cal_marca="Marca", cal_modelo="CAL-94", cal_serie="SN-C-0001", cal_nivel_db="94.0",
        cal_cert_n="CERT-C-2026-001", cal_cert_emision="2026-03-10", cal_cert_vence="2027-03-10",
        cal_antes_db="94.0", cal_despues_db="94.1",
    )
    est = [("R-01", "Zona residencial", 366850, 8007120, 63.0, 52.0),
           ("C-01", "Zona comercial", 367210, 8006540, 68.5, 58.0),
           ("PE-01", "Zona de protección especial", 366400, 8007600, 55.0, 45.0)]
    for cod, zona, e, n, _, _ in est:
        db.guardar_estacion(cid, cod, zona, f"Punto {cod} (ejemplo)", e, n, "19S")
    for cod, _, _, _, dia, noche in est:
        for fecha, nrep in (("2026-12-03", 4),):
            for h, base in (("09:30", dia), ("23:00", noche)):
                for k in range(nrep):
                    leq = base + rng.normal(0, 1.2)
                    hh = int(h[:2]); mm = int(h[3:]) + 20 * k
                    hh, mm = hh + mm // 60, mm % 60
                    db.insertar_medicion(
                        cid, estacion_codigo=cod, fecha=fecha, hora_inicio=f"{hh % 24:02d}:{mm:02d}",
                        duracion_min=15, laeqt=round(leq, 1), lmax=round(leq + rng.uniform(8, 14), 1),
                        lmin=round(leq - rng.uniform(10, 16), 1), l10=round(leq + 2.5, 1),
                        l50=round(leq - 2.0, 1), l90=round(leq - 6.0, 1),
                        ruido_fondo=round(base - 12 + rng.normal(0, 0.8), 1),
                        temperatura=24.0, humedad=48.0, viento_ms=1.5, viento_dir="SO", precipitacion="Ninguna")
    return cid
