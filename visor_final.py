import streamlit as st
import pandas as pd
import plotly.express as px
import os
import json
import base64
import io

# --- 1. CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Visor Analítico Maestro UNGRD", layout="wide", page_icon="🌍")

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;900&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', 'Segoe UI', sans-serif; }
    #MainMenu {visibility: hidden;}
    header {background: transparent !important;}
    div.block-container { padding-top: 2rem !important; }
    .stApp::before {
        content: ""; position: fixed; top: 0; left: 0; width: 110px; height: 110px;
        background: linear-gradient(135deg, #F9E031 30%, #003366 30%, #003366 40%, transparent 40%);
        z-index: 999; pointer-events: none;
    }
    .seccion-titulo { color: #003366; font-weight: 900; font-size: 26px; margin-top: -40px; margin-bottom: 15px; line-height: 1.2; }
    [data-testid="stSidebarUserContent"] > div:first-child {
        position: -webkit-sticky; position: sticky; top: 0px; z-index: 999999;
        background-color: #f0f2f6; padding-top: 1rem; padding-bottom: 0.5rem; margin-top: -4rem;
    }
    .cajon-logo { background-color: #ffffff; padding: 15px 15px 10px 15px; border-radius: 12px; box-shadow: 0px 4px 10px rgba(0,0,0,0.1); text-align: center; }
    .cinta-institucional { height: 6px; width: 100%; background: linear-gradient(to right, #00A650 25%, #F9E031 25% 50%, #004F9F 50% 75%, #E30613 75%); border-radius: 3px; margin-top: 12px; }
    .kpi-card {
        background: linear-gradient(160deg, #ffffff 0%, #f4f8ff 100%);
        border-left: 5px solid #0056b3;
        padding: 12px 10px;
        border-radius: 10px;
        box-shadow: 0 2px 12px rgba(0,86,179,0.10);
        text-align: center;
        transition: transform 0.18s, box-shadow 0.18s;
    }
    .kpi-card:hover { transform: translateY(-3px); box-shadow: 0 6px 20px rgba(0,86,179,0.18); }
    .kpi-valor { font-size: clamp(13px, 1.4vw, 20px); font-weight: 900; color: #1a2e50; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; letter-spacing: -0.3px; }
    .kpi-titulo { font-size: 9px; color: #6c7a89; font-weight: 700; text-transform: uppercase; letter-spacing: 0.8px; white-space: nowrap; margin-bottom: 4px; }
    .footer { font-family: 'Inter', 'Segoe UI', sans-serif; font-size: 13px; color: #495057; margin-top: 40px; padding: 20px; border-top: 2px solid #dee2e6; background-color: #f8f9fa; border-radius: 8px; }
    .glosario-caja { background: linear-gradient(135deg, #e8f4f8 0%, #e9ecef 100%); padding: 16px 20px; border-radius: 8px; border-left: 4px solid #17a2b8; margin-top: 40px; font-size: 13.5px; color: #495057; line-height: 1.7; }
    .kpi-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 10px; margin-bottom: 0.5rem; }
    @media (max-width: 900px) {
        .kpi-grid { grid-template-columns: repeat(4, 1fr); }
    }
    @media (max-width: 640px) {
        .stApp::before { width: 60px !important; height: 60px !important; }
        .seccion-titulo { font-size: 17px !important; margin-top: 0 !important; padding-left: 0 !important; }
        div.block-container { padding-top: 0.5rem !important; padding-left: 0.8rem !important; padding-right: 0.8rem !important; }
        .kpi-grid { grid-template-columns: repeat(3, 1fr); gap: 6px; }
        .kpi-card { padding: 8px 5px; }
        .kpi-valor { font-size: clamp(11px, 3.8vw, 16px) !important; }
        .kpi-titulo { font-size: 8px !important; }
    }
    @media (max-width: 400px) {
        .stApp::before { display: none !important; }
        .kpi-grid { grid-template-columns: repeat(2, 1fr); }
    }
</style>
""", unsafe_allow_html=True)

# --- 2. RUTAS BASE ---
RUTA_BASE = os.path.dirname(os.path.abspath(__file__))
ARCHIVO_DATOS = os.path.join(RUTA_BASE, "datos_maestros_limpios.parquet")
GEOJSON_DEPTOS = os.path.join(RUTA_BASE, "colombia_departamentos.json")
GEOJSON_MUNICIPIOS = os.path.join(RUTA_BASE, "colombia_municipios.json")
RUTA_LOGO = os.path.join(RUTA_BASE, "LOGO_UNGRD.png")

DIC_METRICAS = {
    "Frecuencia (Total eventos)": "FRECUENCIA", "Familias afectadas": "FAMILIAS", "Personas afectadas": "PERSONAS",
    "Acueductos afectados": "ACUED.", "Centros de salud afectados": "C.SALUD", "Vías afectadas": "VIAS", "Hectáreas afectadas": "HECTAREAS"
}

def get_image_base64(path):
    try:
        with open(path, "rb") as image_file: return base64.b64encode(image_file.read()).decode()
    except Exception: return None
logo_base64 = get_image_base64(RUTA_LOGO)

@st.cache_data
def cargar_base_maestra():
    df = pd.read_parquet(ARCHIVO_DATOS)
    df['EVENTO'] = df['EVENTO'].str.strip().str.capitalize()
    df['EVENTO'] = df['EVENTO'].replace({"Sequia": "Sequía", "Creciente subita": "Creciente súbita", "Tormenta electrica": "Tormenta eléctrica", "Inundacion": "Inundación"})
    df = df[(df['FECHA_DATETIME'] >= '2023-06-01') & (df['FECHA_DATETIME'] <= '2024-05-31 23:59:59')].copy()
    df['PERIODO_MENSUAL'] = df['FECHA_DATETIME'].dt.strftime('%Y-%m')

    def clasificar_trimestre(fecha):
        m = fecha.month; y = fecha.year
        if y == 2023 and m in [6, 7, 8]: return "junio a agosto"
        elif y == 2023 and m in [9, 10, 11]: return "septiembre a noviembre"
        elif (y == 2023 and m == 12) or (y == 2024 and m in [1, 2]): return "diciembre a febrero"
        elif y == 2024 and m in [3, 4, 5]: return "marzo a mayo"
        return None

    df['TRIMESTRE_FORMAL'] = df['FECHA_DATETIME'].apply(clasificar_trimestre)
    df['CATEGORIA_CLIMA'] = df['EVENTO'].apply(lambda x: "Secos" if x in ["Desabastecimiento de agua", "Sequía", "Racionamiento", "Incendio forestal", "Helada"] else "Lluviosos")
    if 'Codigo Municipio' in df.columns:
        df['Codigo Municipio'] = df['Codigo Municipio'].astype(str).str.replace(r'\.0$', '', regex=True).str.zfill(5)
        df['Codigo Departamento'] = df['Codigo Municipio'].str[:2]
    return df

@st.cache_data
def cargar_geojsons():
    with open(GEOJSON_DEPTOS, 'r', encoding='utf-8') as f: geo_d = json.load(f)
    for feature in geo_d.get('features', []):
        feature['properties']['COD_GEO'] = str(feature['properties'].get('DPTO_CCDGO', '0')).zfill(2)
        feature['properties']['NOMBRE_GEO'] = feature['properties'].get('DPTO_CNMBR', 'Desconocido')
    with open(GEOJSON_MUNICIPIOS, 'r', encoding='utf-8') as f: geo_m = json.load(f)
    for feature in geo_m.get('features', []):
        cod = feature['properties'].get('MPIO_CCNCT') or feature['properties'].get('DPMP') or "0"
        feature['properties']['COD_GEO'] = str(cod).zfill(5)
        feature['properties']['NOMBRE_GEO'] = feature['properties'].get('MPIO_CNMBR', 'Desconocido')
    return geo_d, geo_m

df = cargar_base_maestra()
geo_deptos, geo_municipios = cargar_geojsons()

# --- 3. SIDEBAR ---
with st.sidebar:
    img_html = f'<img src="data:image/png;base64,{logo_base64}" width="150">' if logo_base64 else '<img src="https://portal.gestiondelriesgo.gov.co/SiteAssets/logo-ungrd.png" width="150">'
    st.markdown(f'<div><div class="cajon-logo">{img_html}<div class="cinta-institucional"></div></div></div>', unsafe_allow_html=True)

    st.markdown("### ⚙️ Filtros de Análisis")
    st.markdown("**1. Temporalidad**")
    tipo_filtro_temp = st.radio("Alcance temporal:", ["Todo el periodo", "Por mes", "Por trimestre"])

    if tipo_filtro_temp == "Todo el periodo":
        f_ini, f_fin = df['FECHA_DATETIME'].min().date(), df['FECHA_DATETIME'].max().date()
        st.info(f"Rango: {f_ini} al {f_fin}")
        mask_temporal = (df['FECHA_DATETIME'].dt.date >= f_ini) & (df['FECHA_DATETIME'].dt.date <= f_fin)
        titulo_fecha = "(Todo el periodo)"
    elif tipo_filtro_temp == "Por mes":
        mes_sel = st.selectbox("Seleccione el mes:", sorted(df['PERIODO_MENSUAL'].dropna().unique()))
        mask_temporal = df['PERIODO_MENSUAL'] == mes_sel
        titulo_fecha = f"({mes_sel})"
    else:
        orden_trimestres = ["junio a agosto", "septiembre a noviembre", "diciembre a febrero", "marzo a mayo"]
        trimestres_presentes = [t for t in orden_trimestres if t in df['TRIMESTRE_FORMAL'].unique()]
        trim_sel = st.selectbox("Seleccione el trimestre:", trimestres_presentes)
        mask_temporal = df['TRIMESTRE_FORMAL'] == trim_sel
        titulo_fecha = f"({trim_sel})"

    st.markdown("---")
    st.markdown("**2. Condición y Evento**")
    cat_clima = st.selectbox("Categoría climática:", ["Todas", "Lluviosos", "Secos"])
    eventos_disp = sorted(df[df['CATEGORIA_CLIMA'] == cat_clima]['EVENTO'].dropna().unique()) if cat_clima != "Todas" else sorted(df['EVENTO'].dropna().unique())
    todos_evt = st.checkbox("Seleccionar todos los eventos", value=True)
    eventos_sel = eventos_disp if todos_evt else st.multiselect("Tipos de evento:", eventos_disp, default=eventos_disp)

    st.markdown("---")
    st.markdown("**3. Nivel Geográfico**")
    deptos_reales = sorted([d for d in df['Nombre Departamento'].dropna().unique() if "BOGOTA" not in d])
    depto_sel = st.selectbox("Departamento a analizar:", ["Todos (Nacional)"] + deptos_reales)

# --- 4. TÍTULO Y FILTRADO ---
st.markdown("<div class='seccion-titulo'>Posibles escenarios de riesgo en los próximos meses ante un eventual Fenómeno El Niño. Análogo Niño 2023-2024</div>", unsafe_allow_html=True)
st.markdown(f"### 📌 Impacto consolidado {titulo_fecha}")

df_dinamico = df[mask_temporal].copy()
if cat_clima != "Todas": df_dinamico = df_dinamico[df_dinamico['CATEGORIA_CLIMA'] == cat_clima]
if eventos_sel: df_dinamico = df_dinamico[df_dinamico['EVENTO'].isin(eventos_sel)]

if depto_sel != "Todos (Nacional)":
    df_dinamico = df_dinamico[df_dinamico['Nombre Departamento'] == depto_sel]
    col_agrup, col_nom = 'Codigo Municipio', 'Nombre Municipio'
    geo_data_activa = {'type': 'FeatureCollection', 'features': []}
    if not df_dinamico.empty:
        cod_depto = df_dinamico['Codigo Departamento'].iloc[0]
        geo_data_activa['features'] = [f for f in geo_municipios['features'] if f['properties'].get('COD_GEO', '').startswith(cod_depto)]
    alias_geo, titulo_zoom = "Municipio:", f"Nivel: Municipios de {depto_sel}"
else:
    col_agrup, col_nom = 'Codigo Departamento', 'Nombre Departamento'
    geo_data_activa, alias_geo, titulo_zoom = geo_deptos, "Departamento:", "Nivel: Nacional (Departamentos)"

# --- 5. KPIs ---
_kpis = [
    ("Eventos",    f"{len(df_dinamico):,}"),
    ("Familias",   f"{int(df_dinamico['FAMILIAS'].sum()) if 'FAMILIAS' in df_dinamico else 0:,}"),
    ("Personas",   f"{int(df_dinamico['PERSONAS'].sum()) if 'PERSONAS' in df_dinamico else 0:,}"),
    ("Acueductos", f"{int(df_dinamico['ACUED.'].sum()) if 'ACUED.' in df_dinamico else 0:,}"),
    ("C. Salud",   f"{int(df_dinamico['C.SALUD'].sum()) if 'C.SALUD' in df_dinamico else 0:,}"),
    ("Vías",       f"{int(df_dinamico['VIAS'].sum()) if 'VIAS' in df_dinamico else 0:,}"),
    ("Hectáreas",  f"{int(df_dinamico['HECTAREAS'].sum()) if 'HECTAREAS' in df_dinamico else 0:,}"),
]
_items = "".join(
    f"<div class='kpi-card'><div class='kpi-titulo'>{t}</div><div class='kpi-valor'>{v}</div></div>"
    for t, v in _kpis
)
st.markdown(f"<div class='kpi-grid'>{_items}</div>", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# --- 6. MAPA Y GRÁFICO ---
col_mapa, col_graficos = st.columns([0.5, 0.5])

with col_mapa:
    metrica_mapa_txt = st.selectbox("¿Qué variable específica desea mapear y graficar?", list(DIC_METRICAS.keys()))
    metrica_columna = DIC_METRICAS[metrica_mapa_txt]
    st.markdown(f"**{titulo_zoom}**")

    if metrica_columna == "FRECUENCIA":
        escala_c = "YlOrRd" if cat_clima == "Todas" else ("Blues" if cat_clima == "Lluviosos" else "Oranges")
    elif "HECTAREAS" in metrica_columna:
        escala_c = "YlGn"
    elif "VIAS" in metrica_columna:
        escala_c = "RdPu"
    else:
        escala_c = "YlOrBr"

    if not df_dinamico.empty and len(geo_data_activa['features']) > 0:
        pad_len = 2 if depto_sel == "Todos (Nacional)" else 5
        if metrica_columna == "FRECUENCIA":
            agrup_dinamico = df_dinamico.groupby(col_agrup).size().reset_index(name='Valor')
        else:
            agrup_dinamico = df_dinamico.groupby(col_agrup)[metrica_columna].sum().reset_index(name='Valor') if metrica_columna in df_dinamico.columns else pd.DataFrame(columns=[col_agrup, 'Valor'])

        agrup_dinamico[col_agrup] = agrup_dinamico[col_agrup].astype(str).str.zfill(pad_len)
        geo_names = {f['properties']['COD_GEO']: f['properties']['NOMBRE_GEO'] for f in geo_data_activa['features']}
        agrup_dinamico['Nombre'] = agrup_dinamico[col_agrup].map(geo_names).fillna('Sin datos')

        if agrup_dinamico['Valor'].sum() > 0:
            # Calcular centro y zoom dinámicamente para nivel departamental
            if depto_sel != "Todos (Nacional)" and geo_data_activa['features']:
                lats, lons = [], []
                for feat in geo_data_activa['features']:
                    geom = feat['geometry']
                    coords = geom['coordinates'][0] if geom['type'] == 'Polygon' else [c for poly in geom['coordinates'] for c in poly[0]]
                    for c in coords:
                        lons.append(c[0]); lats.append(c[1])
                center_lat = (min(lats) + max(lats)) / 2 if lats else 4.5709
                center_lon = (min(lons) + max(lons)) / 2 if lons else -74.2973
                span = max(max(lats) - min(lats), max(lons) - min(lons)) if lats else 10
                zoom = 9 if span < 0.8 else (8 if span < 1.5 else (7 if span < 3 else 6))
            else:
                center_lat, center_lon, zoom = 4.3, -73.0, 4.6

            fig_map = px.choropleth_mapbox(
                agrup_dinamico,
                geojson=geo_data_activa,
                locations=col_agrup,
                featureidkey='properties.COD_GEO',
                color='Valor',
                color_continuous_scale=escala_c,
                range_color=[0, agrup_dinamico['Valor'].max()],
                mapbox_style='carto-positron',
                zoom=zoom,
                center={"lat": center_lat, "lon": center_lon},
                opacity=0.80,
                hover_name='Nombre',
                hover_data={col_agrup: False, 'Nombre': False},
                labels={'Valor': metrica_mapa_txt},
            )
            fig_map.update_traces(
                hovertemplate='<b>%{hovertext}</b><br>' + metrica_mapa_txt + ': <b>%{z:,.0f}</b><extra></extra>'
            )
            fig_map.update_layout(
                margin={"r": 0, "t": 0, "l": 0, "b": 0},
                height=460,
                coloraxis_colorbar=dict(
                    title=dict(text=metrica_mapa_txt[:18], font=dict(size=11, family='Inter, sans-serif')),
                    thickness=12, len=0.65, tickformat=',d', outlinewidth=0, x=0.99,
                ),
                paper_bgcolor='rgba(0,0,0,0)',
            )
            st.plotly_chart(fig_map, use_container_width=True, config={'displayModeBar': False, 'scrollZoom': True})
        else:
            st.warning(f"No hay registros de {metrica_mapa_txt.lower()} para esta selección.")
    else:
        st.info("Sin datos para dibujar el mapa.")

with col_graficos:
    st.write(""); st.write("")
    if not df_dinamico.empty:
        if metrica_columna == "FRECUENCIA":
            df_top = df_dinamico[col_nom].value_counts().reset_index().rename(columns={'count': 'Valor', col_nom: 'Territorio'})
        else:
            df_top = df_dinamico.groupby(col_nom)[metrica_columna].sum().reset_index().rename(columns={metrica_columna: 'Valor', col_nom: 'Territorio'}) if metrica_columna in df_dinamico.columns else pd.DataFrame(columns=['Territorio', 'Valor'])
        df_top = df_top[df_top['Valor'] > 0].sort_values('Valor', ascending=False)

        if not df_top.empty:
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine='openpyxl') as writer: df_top.to_excel(writer, index=False, sheet_name='Ranking')
            st.download_button(
                label=f"📥 Descargar ranking de {metrica_mapa_txt.lower()} en Excel",
                data=buffer.getvalue(),
                file_name=f"Ranking_{metrica_mapa_txt}_{depto_sel}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
            top10 = df_top.head(10).copy()
            fig_bar = px.bar(
                top10,
                x='Valor',
                y='Territorio',
                orientation='h',
                color='Valor',
                color_continuous_scale=escala_c,
                title='Top 10 Afectación',
                labels={'Valor': metrica_mapa_txt, 'Territorio': ''},
                text='Valor',
            )
            fig_bar.update_traces(
                texttemplate='%{text:,.0f}',
                textposition='outside',
                textfont=dict(size=10, family='Inter, sans-serif'),
                marker_line_width=0,
                hovertemplate='<b>%{y}</b><br>' + metrica_mapa_txt + ': %{x:,.0f}<extra></extra>',
            )
            fig_bar.update_layout(
                height=400,
                margin=dict(l=0, r=70, t=40, b=10),
                yaxis=dict(categoryorder='total ascending', tickfont=dict(size=11, family='Inter, sans-serif'), title=''),
                coloraxis_showscale=False,
                plot_bgcolor='rgba(248,250,255,0.6)',
                paper_bgcolor='rgba(0,0,0,0)',
                font=dict(family='Inter, sans-serif', color='#2c3e50'),
                title=dict(font=dict(size=14, color='#003366', family='Inter, sans-serif'), x=0.02),
                xaxis=dict(tickformat=',d', gridcolor='rgba(200,210,230,0.5)', showgrid=True, zeroline=False, tickfont=dict(size=10), title=''),
                hoverlabel=dict(bgcolor='white', bordercolor='#003366', font=dict(family='Inter', size=12)),
                bargap=0.25,
            )
            st.plotly_chart(fig_bar, use_container_width=True, config={'displayModeBar': False})

# --- 7. GLOSARIO Y FOOTER ---
st.markdown("""
<div class="glosario-caja"><b>📖 Clasificación climática de eventos:</b><br><b>🌧️ Condiciones lluviosas:</b> Avenida torrencial, creciente súbita, inundación, movimiento en masa, tormenta eléctrica, vendaval.<br><b>☀️ Condiciones secas:</b> Desabastecimiento de agua, helada, incendio forestal, racionamiento, sequía.</div>
<div class="footer"><b>Fuentes y créditos técnicos:</b><ul><li>Reportes históricos (UNGRD).</li><li>Geografía oficial DANE (DIVIPOLA).</li></ul><b>Realizado por:</b> Christian Euscátegui. (SCR/UNGRD).<br><b>Elaboración:</b> Junio de 2026.</div>
""", unsafe_allow_html=True)
