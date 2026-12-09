"""Generación del informe técnico en Word (.docx)."""
from __future__ import annotations
import io
from datetime import date
import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, Cm
from . import estadistica as es
from .eca import ECA_LAEQT, HORARIOS, certificado_vigente

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]


def _f(x, d=1):
    return es._f(x, d)


def _tabla(doc, encabezados, filas, ancho_fuente=8):
    t = doc.add_table(rows=1, cols=len(encabezados))
    t.style = "Table Grid"
    for i, h in enumerate(encabezados):
        c = t.rows[0].cells[i]
        c.text = ""
        run = c.paragraphs[0].add_run(h)
        run.bold, run.font.size = True, Pt(ancho_fuente)
    for fila in filas:
        celdas = t.add_row().cells
        for i, v in enumerate(fila):
            celdas[i].text = ""
            celdas[i].paragraphs[0].add_run(str(v)).font.size = Pt(ancho_fuente)
    doc.add_paragraph()
    return t


def _fecha_larga(iso):
    try:
        d = date.fromisoformat(str(iso)[:10])
        return f"{d.day} de {MESES[d.month - 1]} de {d.year}"
    except ValueError:
        return str(iso)


def _obs_cert(venc, fechas):
    if not fechas:
        return "sin fecha de medición"
    estados = [certificado_vigente(venc, f) for f in fechas]
    if any(e is None for e in estados):
        return "NO SE PUDO VERIFICAR (fecha de vencimiento no registrada)"
    return "VIGENTE a la fecha del monitoreo" if all(estados) else "VENCIDO en al menos una fecha del monitoreo"


def generar_informe(campana: dict, est: pd.DataFrame, med: pd.DataFrame) -> bytes:
    df = es.preparar(est, med)
    desc, inf = es.descriptivo(df), es.inferencial(df)
    fechas = sorted(df["fecha"].unique())

    doc = Document()
    doc.styles["Normal"].font.name = "Arial"
    doc.styles["Normal"].font.size = Pt(10)
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("INFORME DE MONITOREO DE RUIDO AMBIENTAL")
    r.bold, r.font.size = True, Pt(15)
    p = doc.add_paragraph(campana.get("nombre", ""))
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 1. Datos generales
    doc.add_heading("1. Datos generales", level=1)
    _tabla(doc, ["Campo", "Detalle"], [
        ["Encargado de monitoreo", campana.get("encargado") or "—"],
        ["Institución / empresa", campana.get("institucion") or "—"],
        ["Fecha(s) de monitoreo", "; ".join(_fecha_larga(f) for f in fechas) or "—"],
        ["N.º de estaciones", len(est)],
        ["N.º de mediciones", len(med)],
    ], 9)

    # 2. Marco legal
    doc.add_heading("2. Marco legal", level=1)
    for linea in (campana.get("marco_legal") or "").splitlines():
        if linea.strip():
            doc.add_paragraph(linea.strip(), style="List Bullet")
    doc.add_paragraph("Estándares de Calidad Ambiental para Ruido, LAeqT en dB(A) (D.S. N° 085-2003-PCM):")
    _tabla(doc, ["Zona de aplicación", f"Diurno ({HORARIOS['diurno']})", f"Nocturno ({HORARIOS['nocturno']})"],
           [[z, v["diurno"], v["nocturno"]] for z, v in ECA_LAEQT.items()], 9)

    # 3. Equipos
    doc.add_heading("3. Equipos de medición", level=1)
    c = campana
    _tabla(doc, ["Dato", "Sonómetro", "Calibrador acústico"], [
        ["Marca / modelo", f"{c.get('sono_marca') or '—'} {c.get('sono_modelo') or ''}",
         f"{c.get('cal_marca') or '—'} {c.get('cal_modelo') or ''}"],
        ["N.º de serie", c.get("sono_serie") or "—", c.get("cal_serie") or "—"],
        ["Clase / nivel", c.get("sono_clase") or "—", f"{c.get('cal_nivel_db') or '—'} dB"],
        ["Certificado N.º", c.get("sono_cert_n") or "—", c.get("cal_cert_n") or "—"],
        ["Fecha de emisión", _fecha_larga(c.get("sono_cert_emision") or "—"), _fecha_larga(c.get("cal_cert_emision") or "—")],
        ["Fecha de vencimiento", _fecha_larga(c.get("sono_cert_vence") or "—"), _fecha_larga(c.get("cal_cert_vence") or "—")],
        ["Observación", "Certificado " + _obs_cert(c.get("sono_cert_vence"), fechas),
         "Certificado " + _obs_cert(c.get("cal_cert_vence"), fechas)],
    ], 9)
    if c.get("cal_antes_db") or c.get("cal_despues_db"):
        doc.add_paragraph(f"Verificación de calibración en campo: antes = {c.get('cal_antes_db') or '—'} dB; "
                          f"después = {c.get('cal_despues_db') or '—'} dB.")

    # 4. Estaciones
    doc.add_heading("4. Estaciones de monitoreo", level=1)
    filas = [[r.estacion_codigo, r.zonificacion, r.horario.capitalize(), _fecha_larga(r.fecha), r.hora_inicio,
              f"{_f(r.utm_este, 0)} E / {_f(r.utm_norte, 0)} N ({r.utm_zona or '19S'})"]
             for r in df.itertuples()]
    _tabla(doc, ["Código", "Zonificación", "Horario", "Día", "Hora", "Coordenadas UTM (WGS84)"], filas)

    # 5. Meteorología
    doc.add_heading("5. Condiciones meteorológicas", level=1)
    _tabla(doc, ["Código", "Día", "Hora", "T (°C)", "HR (%)", "Viento (m/s)", "Dirección", "Precipitación"],
           [[r.estacion_codigo, str(r.fecha)[:10], r.hora_inicio, _f(r.temperatura), _f(r.humedad, 0),
             _f(r.viento_ms), r.viento_dir or "—", r.precipitacion or "—"] for r in df.itertuples()])

    # 6. Metodología estadística
    doc.add_heading("6. Metodología de análisis", level=1)
    for t in [
        "Los niveles en dB se promedian de forma logarítmica (energética): L = 10·log10[(1/n)·Σ10^(Li/10)]. "
        "Esto se aplica a LAeqT, Lmax, Lmin, L10, L50, L90 y ruido de fondo.",
        "Corrección por ruido de fondo: Δ ≥ 10 dB sin corrección; 3 ≤ Δ < 10 dB resta energética; Δ < 3 dB medición no válida.",
        f"Estadística inferencial (α = {inf['alfa']}): normalidad (Shapiro-Wilk) y homogeneidad de varianzas (Levene); "
        "comparación entre estaciones por horario con t de Welch / ANOVA, o U de Mann-Whitney / Kruskal-Wallis si no se "
        "cumplen los supuestos, con post hoc corregido por Holm; y t unilateral frente al ECA. Las pruebas se aplican a los "
        "niveles LAeqT individuales en dB, por lo que con pocas repeticiones su potencia es limitada.",
        "El cumplimiento del ECA se determina con el LAeqT promedio logarítmico de cada estación y horario.",
    ]:
        doc.add_paragraph(t, style="List Bullet")

    # 7. Resultados
    doc.add_heading("7. Resultados", level=1)
    doc.add_heading("7.1 LAeqT y comparación con el ECA", level=2)
    _tabla(doc, ["Estación", "Horario", "Zonificación", "n", "LAeqT dB(A)", "DE (dB)", "Ruido fondo", "ECA", "Dif.", "Cumple"],
           [[r.estacion, r.horario, r.zonificacion, r.n_validas, _f(r.laeqt), _f(r.de_laeqt), _f(r.ruido_fondo),
             _f(r.eca, 0), _f(r.excedencia), "—" if r.cumple is None else ("SÍ" if r.cumple else "NO")]
            for r in desc.itertuples()])
    doc.add_heading("7.2 Niveles máximos, mínimos y percentiles", level=2)
    _tabla(doc, ["Estación", "Horario", "Lmax prom.", "Lmax máx.", "Lmin prom.", "Lmin mín.", "L10", "L50", "L90"],
           [[r.estacion, r.horario, _f(r.lmax_log), _f(r.lmax_abs), _f(r.lmin_log), _f(r.lmin_abs),
             _f(r.l10), _f(r.l50), _f(r.l90)] for r in desc.itertuples()])
    doc.add_heading("7.3 Estadística inferencial", level=2)
    _tabla(doc, ["Estación", "Horario", "n", "ECA", "t", "p (unilateral)", "¿Excede ECA?"],
           [[v["estacion"], v["horario"], v["n"], _f(v["eca"], 0), _f(v["t"], 2),
             "—" if v["p"] is None else f"{v['p']:.4f}",
             "—" if v["excede"] is None else ("Sí" if v["excede"] else "No")] for v in inf["vs_eca"]])
    for hor, comp in inf["comparaciones"].items():
        doc.add_paragraph(f"Comparación entre estaciones – horario {hor}: {comp['prueba']} = "
                          f"{comp['estadistico']:.3f}; p = {comp['p']:.4f} "
                          f"({'significativa' if comp['significativo'] else 'no significativa'}).")
        if comp["post_hoc"]:
            _tabla(doc, ["Par", "Dif. LAeq (dB)", "p", "p Holm", "Signif."],
                   [[h["par"], _f(h["dif_laeq_db"]), f"{h['p']:.4f}", f"{h['p_holm']:.4f}",
                     "Sí" if h["significativo"] else "No"] for h in comp["post_hoc"]])
    if not inf["comparaciones"]:
        doc.add_paragraph("No hay suficientes repeticiones (n ≥ 2 en al menos dos estaciones) para comparar estaciones.")

    # 8. Interpretación
    doc.add_heading("8. Interpretación de resultados", level=1)
    for t in es.interpretar(desc, inf):
        doc.add_paragraph(t.strip(), style="List Bullet" if not t.startswith("   ") else "Normal")
    notas = df[df["nota_fondo"].str.startswith("no válida")]
    if not notas.empty:
        doc.add_paragraph(f"Atención: {len(notas)} medición(es) se excluyeron del análisis por ruido de fondo "
                          "excesivo (Δ < 3 dB).")
    avisos = es.validar_mediciones(med)
    if avisos:
        doc.add_paragraph("Advertencias de consistencia de datos: " + "; ".join(avisos) + ".")

    # 9. Conclusiones
    doc.add_heading("9. Conclusiones", level=1)
    for t in es.conclusiones(desc, inf):
        doc.add_paragraph(t, style="List Number")
    if c.get("observaciones"):
        doc.add_heading("Observaciones", level=2)
        doc.add_paragraph(c["observaciones"])

    # Firma
    doc.add_paragraph("\n\n")
    p = doc.add_paragraph("_______________________________________")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph(f"{c.get('encargado') or 'Encargado de monitoreo'}\nEncargado de monitoreo")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph("Firma y sello")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
