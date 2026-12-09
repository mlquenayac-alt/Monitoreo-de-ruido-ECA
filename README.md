# Monitoreo de ruido ambiental – ECA (D.S. N° 085-2003-PCM)

Software para registrar mediciones de ruido por estación de muestreo, compararlas estadísticamente
(promedios logarítmicos) y generar un informe Word con interpretación frente al ECA.

## Qué guarda
LAeqT, Lmax, Lmin, percentiles L10/L50/L90, ruido de fondo, hora, día, condiciones meteorológicas,
estaciones (código, zonificación, coordenadas UTM), sonómetro y calibrador con certificados.

## Qué calcula
- Promedio logarítmico: `10·log10(media(10^(Li/10)))` para todos los indicadores.
- Corrección por ruido de fondo (Δ ≥ 10 dB sin corrección; 3–10 dB resta energética; < 3 dB no válida).
- Horario automático: diurno 07:01–22:00, nocturno 22:01–07:00.
- Descriptiva por estación y horario; comparación con el ECA (cumple / no cumple).
- Inferencial (α = 0,05): Shapiro-Wilk, Levene, t de Welch / ANOVA o Mann-Whitney / Kruskal-Wallis,
  post hoc con Holm, y t unilateral frente al ECA.

| Zona | Diurno | Nocturno |
|---|---|---|
| Protección especial | 50 | 40 |
| Residencial | 60 | 50 |
| Comercial | 70 | 60 |
| Industrial | 80 | 70 |

## Uso
```bash
pip install -r requirements.txt
streamlit run app.py      # interfaz web
pytest -q                 # pruebas
```
En la barra lateral puedes cargar datos de ejemplo (ficticios). Los datos se guardan en `ruido.db` (SQLite).

## Informe (.docx)
Encargado de monitoreo, códigos de estación, zonificación, horario, día, coordenadas UTM, hora,
sonómetro y calibrador con certificados (observación de vigencia automática), meteorología, marco legal,
resultados, interpretación, conclusiones y espacio para firma.

## Limitaciones
- Las pruebas inferenciales usan los LAeqT individuales en dB; con pocas repeticiones tienen poca potencia.
- Verifica el marco legal y el criterio de ruido de fondo con la norma vigente antes de presentar el informe.
