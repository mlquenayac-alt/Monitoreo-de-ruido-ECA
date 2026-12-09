import math
import pandas as pd
import pytest
from ruido_eca import db, ejemplo, estadistica as es
from ruido_eca.eca import horario_de, limite_eca, certificado_vigente
from ruido_eca.informe import generar_informe


def test_promedio_log():
    assert es.promedio_log([60, 60]) == pytest.approx(60)
    assert es.promedio_log([60, 70]) == pytest.approx(67.40, abs=0.01)


def test_ruido_fondo():
    assert es.corregir_ruido_fondo(70, 55)[0] == 70
    assert es.corregir_ruido_fondo(70, 60)[0] == 70  # Δ = 10 dB: sin corrección
    assert es.corregir_ruido_fondo(68, 60)[0] == pytest.approx(67.25, abs=0.01)
    assert math.isnan(es.corregir_ruido_fondo(60, 59)[0])


def test_horario_y_eca():
    assert horario_de("07:00") == "nocturno" and horario_de("07:01") == "diurno"
    assert horario_de("22:00") == "diurno" and horario_de("22:01") == "nocturno"
    assert limite_eca("Zona residencial", "nocturno") == 50
    assert limite_eca("Zona industrial", "diurno") == 80
    assert certificado_vigente("2027-01-01", "2026-12-03") is True
    assert certificado_vigente("2026-01-01", "2026-12-03") is False


def test_flujo_completo(tmp_path):
    db.init_db(str(tmp_path / "t.db"))
    cid = ejemplo.cargar_ejemplo()
    est, med = db.estaciones_df(cid), db.mediciones_df(cid)
    df = es.preparar(est, med)
    desc, inf = es.descriptivo(df), es.inferencial(df)
    assert len(desc) == 6 and set(desc["horario"]) == {"diurno", "nocturno"}
    assert set(inf["comparaciones"]) == {"diurno", "nocturno"}
    data = generar_informe(db.obtener_campana(cid), est, med)
    assert data[:2] == b"PK"  # docx es un zip
