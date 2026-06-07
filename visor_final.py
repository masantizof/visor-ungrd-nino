import streamlit as st
import pandas as pd
import folium
import os
import json
import altair as alt
from streamlit_folium import st_folium
import base64
import io

# --- 1. CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Visor Analítico Maestro UNGRD", layout="wide", page_icon="🌍")

st.markdown("""
<style>
    #MainMenu {visibility: hidden;}
    header {background: transparent !important;}
    div.block-container { padding-top: 2rem !important; }
    .stApp::before {
        content: ""; position: fixed; top: 0; left: 0; width: 110px; height: 110px;
        background: linear-gradient(135deg, #F9E031 30%, #003366 30%, #003366 40%, transparent 40%);
        z-index: 999; pointer-events: none;
    }
    .seccion-titulo { color: #003366; font-weight: 900; font-size: 26px; margin-top: -40px; margin-bottom: 15px; line-height: 1.2;}
    [data-testid="stSidebarUserContent"] > div:first-child {
        position: -webkit-sticky; position: sticky; top: 0px; z-index: 999999;
        background-color: #f0f2f6; padding-top: 1rem; padding-bottom: 0.5rem; margin-top: -4rem;
    }
    .cajon-logo { background-color: #ffffff; padding: 15px 15px 10px 15px; border-radius: 12px; box-shadow: 0px 4px 10px rgba(0,0,0,0.1); text-align: center; }
    .cinta-institucional { height: 6px; width: 100%; background: linear-gradient(to right, #00A650 25%, #F9E031 25% 50%, #004F9F 50% 75%, #E30613 75%); border-radius: 3px; margin-top: 12px; }
    .kpi-card { background-color: #ffffff; border-left: 5px solid #0056b3; padding: 10px 8px; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); text-align: center;}
    .kpi-valor { font-size: clamp(13px, 1.4vw, 20px); font-weight: 900; color: #2c3e50; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .kpi-titulo { font-size: 10px; color: #7f8c8d; font-weight: bold; text-transform: uppercase; white-space: nowrap; }
    .footer { font-family: 'Segoe UI', sans-serif; font-size: 13px; color: #495057; margin-top: 40px; padding-top: 15px; border-top: 2px solid #dee2e6; background-color: #f8f9fa; padding: 20px; border-radius: 5px; }
    .glosario-caja { background-color: #e9ecef; padding: 15px 20px; border-radius: 5px; border-left: 4px solid #17a2b8; margin-top: 40px; font-size: 13.5px; color: #495057; }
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

k1, k2, k3, k4, k5, k6, k7 = st.columns(7)
with k1: st.markdown(f"<div class='kpi-card'><div class='kpi-titulo'>Eventos</div><div class='kpi-valor'>{len(df_dinamico):,}</div></div>", unsafe_allow_html=True)
with k2: st.markdown(f"<div class='kpi-card'><div class='kpi-titulo'>Familias</div><div class='kpi-valor'>{int(df_dinamico['FAMILIAS'].sum()) if 'FAMILIAS' in df_dinamico else 0:,}</div></div>", unsafe_allow_html=True)
with k3: st.markdown(f"<div class='kpi-card'><div class='kpi-titulo'>Personas</div><div class='kpi-valor'>{int(df_dinamico['PERSONAS'].sum()) if 'PERSONAS' in df_dinamico else 0:,}</div></div>", unsafe_allow_html=True)
with k4: st.markdown(f"<div class='kpi-card'><div class='kpi-titulo'>Acueductos</div><div class='kpi-valor'>{int(df_dinamico['ACUED.'].sum()) if 'ACUED.' in df_dinamico else 0:,}</div></div>", unsafe_allow_html=True)
with k5: st.markdown(f"<div class='kpi-card'><div class='kpi-titulo'>C. Salud</div><div class='kpi-valor'>{int(df_dinamico['C.SALUD'].sum()) if 'C.SALUD' in df_dinamico else 0:,}</div></div>", unsafe_allow_html=True)
with k6: st.markdown(f"<div class='kpi-card'><div class='kpi-titulo'>Vías</div><div class='kpi-valor'>{int(df_dinamico['VIAS'].sum()) if 'VIAS' in df_dinamico else 0:,}</div></div>", unsafe_allow_html=True)
with k7: st.markdown(f"<div class='kpi-card'><div class='kpi-titulo'>Hectáreas</div><div class='kpi-valor'>{int(df_dinamico['HECTAREAS'].sum()) if 'HECTAREAS' in df_dinamico else 0:,}</div></div>", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

col_mapa, col_graficos = st.columns([0.5, 0.5])

with col_mapa:
    metrica_mapa_txt = st.selectbox("¿Qué variable específica desea mapear y graficar?", list(DIC_METRICAS.keys()))
    metrica_columna = DIC_METRICAS[metrica_mapa_txt]
    st.markdown(f"**{titulo_zoom}**")
    
    if metrica_columna == "FRECUENCIA":
        escala_c_fol, escala_c_alt = ('YlOrRd', 'yelloworangered') if cat_clima == "Todas" else (('PuBu', 'tealblues') if cat_clima == "Lluviosos" else ('OrRd', 'orangered'))
    else:
        escala_c_fol, escala_c_alt = ('YlGn', 'yellowgreen') if "HECTAREAS" in metrica_columna else (('PuRd', 'purplered') if "VIAS" in metrica_columna else ('YlOrBr', 'yelloworangebrown'))
    
    if not df_dinamico.empty and len(geo_data_activa['features']) > 0:
        if metrica_columna == "FRECUENCIA": agrup_dinamico = df_dinamico.groupby(col_agrup).size().reset_index(name='Valor')
        else: agrup_dinamico = df_dinamico.groupby(col_agrup)[metrica_columna].sum().reset_index(name='Valor') if metrica_columna in df_dinamico.columns else pd.DataFrame(columns=[col_agrup, 'Valor'])

        agrup_dinamico[col_agrup] = agrup_dinamico[col_agrup].astype(str).str.zfill(2) if depto_sel == "Todos (Nacional)" else agrup_dinamico[col_agrup].astype(str).str.zfill(5)
        m_dinamico = folium.Map(location=[4.5709, -74.2973], zoom_start=5, tiles="CartoDB positron", control_scale=True)
        m_dinamico.get_root().html.add_child(folium.Element("<style>svg text { fill: #000000 !important; font-weight: bold !important; font-size: 10px !important; } .legend { transform: scale(0.85); transform-origin: top right; background-color: rgba(255,255,255,0.7); border-radius: 4px; padding: 2px;}</style>"))
        
        if agrup_dinamico['Valor'].sum() > 0:
            min_val, max_val = agrup_dinamico['Valor'].min(), agrup_dinamico['Valor'].max()
            final_bins = [0, max_val * 0.5, max_val, max_val * 1.5] if min_val == max_val else (lambda u: u if len(u)>=4 else 3)(sorted(list(set([0] + [int(round(b)) for b in agrup_dinamico['Valor'].quantile([0, 0.25, 0.5, 0.75, 1.0]).tolist()]))))

            cp = folium.Choropleth(geo_data=geo_data_activa, name='choropleth', data=agrup_dinamico, columns=[col_agrup, 'Valor'], key_on='feature.properties.COD_GEO', fill_color=escala_c_fol, fill_opacity=0.85, line_opacity=0.3, legend_name=metrica_mapa_txt, bins=final_bins).add_to(m_dinamico)
            for s in cp.geojson.data['features']:
                val = agrup_dinamico.loc[agrup_dinamico[col_agrup] == s['properties']['COD_GEO'], 'Valor'].values
                s['properties']['Met'] = f"{int(val[0]):,}".replace(",", ".") if len(val)>0 else "0"
            folium.GeoJsonTooltip(['NOMBRE_GEO', 'Met'], aliases=[alias_geo, f'{metrica_mapa_txt}:'], style="font-size: 11px; font-family: sans-serif; padding: 5px; background: rgba(255,255,255,0.9); border: 1px solid #005; border-radius: 4px; z-index: 99999; color: black;").add_to(cp.geojson)
            folium.GeoJson(geo_deptos, style_function=lambda x: {'color': '#333333', 'weight': 1.5, 'fillOpacity': 0}, interactive=False).add_to(m_dinamico)
            if depto_sel != "Todos (Nacional)": m_dinamico.fit_bounds(cp.get_bounds())
            st_folium(m_dinamico, width=500, height=450, returned_objects=[])
        else: st.warning(f"No hay registros de {metrica_mapa_txt.lower()} para esta selección.")
    else: st.info("Sin datos para dibujar el mapa.")

with col_graficos:
    st.write(""); st.write("") 
    if not df_dinamico.empty:
        if metrica_columna == "FRECUENCIA": df_top = df_dinamico[col_nom].value_counts().reset_index().rename(columns={'count': 'Valor', col_nom: 'Territorio'})
        else: df_top = df_dinamico.groupby(col_nom)[metrica_columna].sum().reset_index().rename(columns={metrica_columna: 'Valor', col_nom: 'Territorio'}) if metrica_columna in df_dinamico.columns else pd.DataFrame(columns=['Territorio', 'Valor'])
        df_top = df_top[df_top['Valor'] > 0].sort_values('Valor', ascending=False)
        
        if not df_top.empty:
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine='openpyxl') as writer: df_top.to_excel(writer, index=False, sheet_name='Ranking')
            st.download_button(label=f"📥 Descargar ranking de {metrica_mapa_txt.lower()} en Excel", data=buffer.getvalue(), file_name=f"Ranking_{metrica_mapa_txt}_{depto_sel}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
            chart1 = alt.Chart(df_top.head(10)).mark_bar(cornerRadiusEnd=4).encode(x=alt.X('Valor:Q', title=metrica_mapa_txt, axis=alt.Axis(format='d', tickMinStep=1)), y=alt.Y('Territorio:N', sort='-x', title='', axis=alt.Axis(labelLimit=500, labelFontSize=11)), color=alt.Color('Valor:Q', scale=alt.Scale(scheme=escala_c_alt), legend=None), tooltip=['Territorio', 'Valor']).properties(height=350, title=alt.TitleParams(text=f"Top 10 Afectación")).configure_axis(labelColor='black', titleColor='black', tickColor='black', domainColor='black').configure_title(color='black')
            st.altair_chart(chart1, use_container_width=True)

st.markdown("""
<div class="glosario-caja"><b>📖 Clasificación climática de eventos:</b><br><b>🌧️ Condiciones lluviosas:</b> Avenida torrencial, creciente súbita, inundación, movimiento en masa, tormenta eléctrica, vendaval.<br><b>☀️ Condiciones secas:</b> Desabastecimiento de agua, helada, incendio forestal, racionamiento, sequía.</div>
<div class="footer"><b>Fuentes y créditos técnicos:</b><ul><li>Reportes históricos (UNGRD).</li><li>Geografía oficial DANE (DIVIPOLA).</li></ul><b>Realizado por:</b> Christian Euscátegui. (SCR/UNGRD).<br><b>Elaboración:</b> Junio de 2026.</div>
""", unsafe_allow_html=True)