# app.py

# 1. Importações
import pandas as pd
import folium
from folium.plugins import MarkerCluster
import streamlit as st
from streamlit_folium import st_folium
from sqlalchemy import create_engine

# 2. Título do aplicativo
st.title("Mapa de Propriedades")
st.markdown("Use os filtros abaixo para visualizar as propriedades no mapa.")

# 3. Conexão e Consulta SQL
db_string = "postgresql://postgres:faecsenar2022@localhost:5432/api_sisateg"
engine = create_engine(db_string)

@st.cache_data
def load_data():
    query = """
    WITH UltimaVisita AS (
        SELECT
            v.projeto, v.produtor, v.supervisor, v.tecnico, v.atividade, v.dt_visita AS ultima_visita,
            p.municipio, p.status_propriedade,
            CAST(REPLACE(p.latitude_sede_propriedade, ',', '.') AS FLOAT) AS latitude,
            CAST(REPLACE(p.longitude_sede_propriedade, ',', '.') AS FLOAT) AS longitude,
            ROW_NUMBER() OVER(PARTITION BY v.projeto, v.produtor ORDER BY v.dt_visita DESC) as rn
        FROM sisateg_visita v
        LEFT JOIN sisateg_propriedade p ON v.id_propriedade = p.id_propriedade
        WHERE v.status_visita = 'ATIVA' AND v.tipo_visita = 'PADRAO' AND v.projeto <> 'Treinamento SP'
        AND p.latitude_sede_propriedade IS NOT NULL AND p.longitude_sede_propriedade IS NOT NULL
        AND p.latitude_sede_propriedade ~ '^[-]?\\d+([,.]\\d+)?$' AND p.longitude_sede_propriedade ~ '^[-]?\\d+([,.]\\d+)?$'
    ),
    PrimeiraVisita AS (
        SELECT projeto, produtor, MIN(dt_visita) AS primeira_visita
        FROM sisateg_visita GROUP BY projeto, produtor
    )
    SELECT
        uv.*, pv.primeira_visita,
        (EXTRACT(YEAR FROM AGE(uv.ultima_visita, pv.primeira_visita)) * 12 +
         EXTRACT(MONTH FROM AGE(uv.ultima_visita, pv.primeira_visita))) AS tempo_projeto_meses
    FROM UltimaVisita uv JOIN PrimeiraVisita pv ON uv.projeto = pv.projeto AND uv.produtor = pv.produtor
    WHERE uv.rn = 1;
    """
    df = pd.read_sql_query(query, engine)
    return df

df = load_data()

# 4. Criar os filtros (dropdowns)
st.sidebar.header("Filtros")
municipios = sorted(df['municipio'].unique())
tecnicos = sorted(df['tecnico'].unique())

municipio_selecionado = st.sidebar.selectbox(
    'Selecione o Município:',
    options=['Todos'] + municipios
)

tecnico_selecionado = st.sidebar.selectbox(
    'Selecione o Técnico:',
    options=['Todos'] + tecnicos
)

# 5. Filtrar e exibir o mapa
df_filtrado = df.copy()
if municipio_selecionado != 'Todos':
    df_filtrado = df_filtrado[df_filtrado['municipio'] == municipio_selecionado]
if tecnico_selecionado != 'Todos':
    df_filtrado = df_filtrado[df_filtrado['tecnico'] == tecnico_selecionado]

if not df_filtrado.empty:
    m = folium.Map(location=[-6.5, -39], zoom_start=7)
    marker_cluster = MarkerCluster().add_to(m)

    for _, row in df_filtrado.iterrows():
        cor = 'green' if row['status_propriedade'] == 'ATIVO' else 'red'
        
        popup_text = (
            f"<b>Projeto:</b> {row['projeto']}<br>"
            f"<b>Produtor:</b> {row['produtor']}<br>"
            f"<b>Município:</b> {row['municipio']}<br>"
            f"<b>Técnico:</b> {row['tecnico']}<br>"
            f"<b>Supervisor:</b> {row['supervisor']}<br>"
            f"<b>Última visita:</b> {row['ultima_visita'].strftime('%d/%m/%Y')}<br>"
            f"<b>Tempo de Projeto:</b> {row['tempo_projeto_meses']} meses<br>"
        )

        iframe = folium.IFrame(popup_text, width=250, height=200)
        popup = folium.Popup(iframe, max_width=250)
        
        folium.Marker(
            location=[row['latitude'], row['longitude']],
            popup=popup,
            icon=folium.Icon(color=cor)
        ).add_to(marker_cluster)

    # Exibe o mapa no Streamlit
    st_folium(m, width=725)
else:
    st.warning("Nenhuma propriedade encontrada para os filtros selecionados.")