import streamlit as st
import pandas as pd
import sqlite3
import time

st.set_page_config(page_title="Dashboard IoT - Monitoreo de Temperatura", layout="wide")

st.title("🌡️ Sistema de Monitoreo Térmico (Requisito 4.5)")
st.write("Datos obtenidos en tiempo real desde la base de datos SQLite.")

def cargar_datos():
    # Asegúrate de usar la misma ruta de tu server.py
    conn = sqlite3.connect("sistema_iot.db")
    query = "SELECT * FROM lecturas ORDER BY timestamp DESC LIMIT 50"
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df

# Espacio para la métrica principal
placeholder = st.empty()

while True:
    df = cargar_datos()
    
    with placeholder.container():
        if not df.empty:
            latest_temp = df.iloc[0]['temperature']
            latest_status = df.iloc[0]['estado']
            
            # Columnas para métricas
            col1, col2 = st.columns(2)
            col1.metric("Temperatura Actual", f"{latest_temp} °C")
            col2.metric("Estado del Sistema", latest_status.upper())

            # Gráfica histórica
            st.subheader("Histórico de Temperatura")
            # Convertimos timestamp a formato fecha para la gráfica
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            st.line_chart(df.set_index('timestamp')['temperature'])

            # Tabla de registros de Alerta (Motor de Reglas)
            st.subheader("🚨 Registro de Alertas Detectadas")
            alertas = df[df['estado'] == 'alerta']
            st.table(alertas)
        else:
            st.warning("Esperando datos del ESP8266...")

    time.sleep(5) # Actualiza cada 5 segundos
    st.rerun()