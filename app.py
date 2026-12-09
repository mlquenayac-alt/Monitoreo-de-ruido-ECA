"""Interfaz web (Streamlit):  streamlit run app.py"""
import os
from datetime import date, time

import pandas as pd
import streamlit as st

from ruido_eca import db, ejemplo, estadistica as es
from ruido_eca.eca import ZONAS, HORARIOS, horario_de, limite_eca
from ruido_eca.informe import generar_informe

st.set_page_config(page_title="Monitoreo de ruido – ECA", page_icon="🔊", layout="wide")
db.init_db(os.environ.get("RUIDO_DB", "ruido.db"))

st.title("🔊 Monitoreo de ruido ambiental – ECA D.S. N° 085-2003-PCM")

# ------------------------------------------------------------------ barra lateral
with st.sidebar:
    st.header("Campaña")
    camps = db.listar_campanas()
    if not camps.empty:
        etiquetas = {int(r.id): f"{r.nombre}" for r in camps.itertuples()}
        cid = st.selectbox("Seleccionar", list(etiquetas), format_func=etiquetas.get)
    else:
        cid = None
    nuevo = st.text_input("Nueva campaña")
    if st.button("Crear campaña") and nuevo.strip():
        db.crear_campana(nuevo.strip())
        st.rerun()
    if st.button("Cargar datos de ejemplo"):
        ejemplo.cargar_ejemplo()
        st.rerun()
    if cid and st.button("🗑️ Eliminar campaña"):
        db.eliminar_campana(cid)
        st.rerun()

if cid is None:
    st.info("Crea una campaña (o carga los datos de ejemplo) para comenzar.")
    st.stop()

camp = db.obtener_campana(cid)
t1, t2, t3, t4, t5 = st.tabs(["Campaña y equipos", "Estaciones", "Mediciones", "Análisis", "Informe"])

# ------------------------------------------------------------------ 1. campaña y equipos
with t1:
    with st.form("f_campana"):
        c1, c2 = st.columns(2)
        nombre = c1.text_input("Nombre de la campaña", camp.get("nombre") or "")
        encargado = c1.text_input("Encargado de monitoreo", camp.get("encargado") or "")
        institucion = c2.text_input("Institución / empresa", camp.get("institucion") or "")
        st.subheader("Sonómetro")
        a, b, c, d = st.columns(4)
        sono = dict(
            sono_marca=a.text_input("Marca", camp.get("sono_marca") or "", key="sm"),
            sono_modelo=b.text_input("Modelo", camp.get("sono_modelo") or "", key="smo"),
            sono_serie=c.text_input("N.º serie", camp.get("sono_serie") or "", key="ss"),
            sono_clase=d.text_input("Clase", camp.get("sono_clase") or "", key="sc"),
            sono_cert_n=a.text_input("N.º certificado", camp.get("sono_cert_n") or "", key="scn"),
            sono_cert_emision=b.text_input("Emisión (AAAA-MM-DD)", camp.get("sono_cert_emision") or "", key="sce"),
            sono_cert_vence=c.text_input("Vencimiento (AAAA-MM-DD)", camp.get("sono_cert_vence") or "", key="scv"),
        )
        st.subheader("Calibrador acústico")
        a, b, c, d = st.columns(4)
        cal = dict(
            cal_marca=a.text_input("Marca", camp.get("cal_marca") or "", key="cm"),
            cal_modelo=b.text_input("Modelo", camp.get("cal_modelo") or "", key="cmo"),
            cal_serie=c.text_input("N.º serie", camp.get("cal_serie") or "", key="cs"),
            cal_nivel_db=d.text_input("Nivel (dB)", camp.get("cal_nivel_db") or "94.0", key="cn"),
            cal_cert_n=a.text_input("N.º certificado", camp.get("cal_cert_n") or "", key="ccn"),
            cal_cert_emision=b.text_input("Emisión (AAAA-MM-DD)", camp.get("cal_cert_emision") or "", key="cce"),
            cal_cert_vence=c.text_input("Vencimiento (AAAA-MM-DD)", camp.get("cal_cert_vence") or "", key="ccv"),
            cal_antes_db=a.text_input("Calibración antes (dB)", camp.get("cal_antes_db") or "", key="ca"),
            cal_despues_db=b.text_input("Calibración después (dB)", camp.get("cal_despues_db") or "", key="cd"),
        )
        marco = st.text_area("Marco legal (una norma por línea)", camp.get("marco_legal") or db.MARCO_LEGAL_DEFECTO, height=130)
        obs = st.text_area("Observaciones", camp.get("observaciones") or "")
        if st.form_submit_button("Guardar"):
            db.actualizar_campana(cid, nombre=nombre, encargado=encargado, institucion=institucion,
                                  marco_legal=marco, observaciones=obs, **sono, **cal)
            st.success("Guardado")
            st.rerun()

# ------------------------------------------------------------------ 2. estaciones
with t2:
    with st.form("f_est", clear_on_submit=True):
        a, b, c = st.columns(3)
        cod = a.text_input("Código de estación (p. ej. R-01)")
        zona = b.selectbox("Zonificación", ZONAS)
        desc_e = c.text_input("Descripción / ubicación")
        a, b, c = st.columns(3)
        este = a.number_input("UTM Este (m)", value=0.0, step=1.0, format="%.0f")
        norte = b.number_input("UTM Norte (m)", value=0.0, step=1.0, format="%.0f")
        zutm = c.text_input("Zona UTM", "19S")
        if st.form_submit_button("Guardar estación") and cod.strip():
            db.guardar_estacion(cid, cod, zona, desc_e, este, norte, zutm)
            st.rerun()
    est = db.estaciones_df(cid)
    st.dataframe(est, use_container_width=True, hide_index=True)
    if not est.empty:
        borrar = st.selectbox("Eliminar estación", [""] + est["codigo"].tolist())
        if borrar and st.button("Eliminar"):
            db.eliminar_estacion(cid, borrar)
            st.rerun()

# ------------------------------------------------------------------ 3. mediciones
with t3:
    est = db.estaciones_df(cid)
    if est.empty:
        st.warning("Primero registra al menos una estación.")
    else:
        with st.form("f_med", clear_on_submit=False):
            a, b, c, d = st.columns(4)
            e_cod = a.selectbox("Estación", est["codigo"].tolist())
            fecha = b.date_input("Día", date.today())
            hora = c.time_input("Hora de inicio", time(9, 0))
            dur = d.number_input("Duración (min)", value=15.0, min_value=0.0)
            st.caption(f"Horario según hora: **{horario_de(hora)}** ({HORARIOS[horario_de(hora)]})")
            a, b, c, d = st.columns(4)
            laeq = a.number_input("LAeqT dB(A)", value=0.0, step=0.1)
            lmax = b.number_input("Lmax", value=0.0, step=0.1)
            lmin = c.number_input("Lmin", value=0.0, step=0.1)
            fondo = d.number_input("Ruido de fondo", value=0.0, step=0.1)
            a, b, c = st.columns(3)
            l10 = a.number_input("L10", value=0.0, step=0.1)
            l50 = b.number_input("L50", value=0.0, step=0.1)
            l90 = c.number_input("L90", value=0.0, step=0.1)
            a, b, c, d, e = st.columns(5)
            temp = a.number_input("Temperatura (°C)", value=20.0)
            hr = b.number_input("Humedad (%)", value=50.0)
            vel = c.number_input("Viento (m/s)", value=0.0)
            vdir = d.text_input("Dirección viento", "")
            prec = e.text_input("Precipitación", "Ninguna")
            if st.form_submit_button("Guardar medición"):
                db.insertar_medicion(
                    cid, estacion_codigo=e_cod, fecha=fecha.isoformat(), hora_inicio=hora.strftime("%H:%M"),
                    duracion_min=dur, laeqt=laeq, lmax=lmax, lmin=lmin, l10=l10, l50=l50, l90=l90,
                    ruido_fondo=fondo, temperatura=temp, humedad=hr, viento_ms=vel, viento_dir=vdir, precipitacion=prec)
                st.rerun()
        with st.expander("Importar CSV"):
            st.caption("Columnas: " + ", ".join(db.CAMPOS_MEDICION))
            up = st.file_uploader("Archivo CSV", type="csv")
            if up is not None and st.button("Importar"):
                try:
                    n = db.importar_csv(cid, pd.read_csv(up))
                    st.success(f"{n} mediciones importadas")
                    st.rerun()
                except ValueError as ex:
                    st.error(str(ex))
    med = db.mediciones_df(cid)
    st.dataframe(med, use_container_width=True, hide_index=True)
    if not med.empty:
        mid = st.selectbox("Eliminar medición (id)", [None] + med["id"].tolist())
        if mid and st.button("Eliminar medición"):
            db.eliminar_medicion(int(mid))
            st.rerun()

# ------------------------------------------------------------------ 4. análisis
with t4:
    est, med = db.estaciones_df(cid), db.mediciones_df(cid)
    if est.empty or med.empty:
        st.info("Registra estaciones y mediciones para ver el análisis.")
    else:
        for aviso in es.validar_mediciones(med):
            st.warning(aviso)
        df = es.preparar(est, med)
        desc, inf = es.descriptivo(df), es.inferencial(df)
        st.subheader("Estadística descriptiva (promedios logarítmicos)")
        st.dataframe(desc, use_container_width=True, hide_index=True)
        st.subheader("Estadística inferencial")
        st.dataframe(pd.DataFrame(inf["vs_eca"]), use_container_width=True, hide_index=True)
        for hor, comp in inf["comparaciones"].items():
            st.write(f"**{hor.capitalize()}** – {comp['prueba']}: estadístico = {comp['estadistico']:.3f}, p = {comp['p']:.4f}")
            if comp["post_hoc"]:
                st.dataframe(pd.DataFrame(comp["post_hoc"]), use_container_width=True, hide_index=True)
        st.subheader("Interpretación")
        for t in es.interpretar(desc, inf):
            st.write(t)

# ------------------------------------------------------------------ 5. informe
with t5:
    est, med = db.estaciones_df(cid), db.mediciones_df(cid)
    if est.empty or med.empty:
        st.info("Registra estaciones y mediciones para generar el informe.")
    else:
        if st.button("Generar informe (.docx)"):
            st.session_state["informe"] = generar_informe(camp, est, med)
        if "informe" in st.session_state:
            st.download_button("⬇️ Descargar informe", st.session_state["informe"],
                               file_name=f"informe_ruido_{cid}.docx",
                               mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
