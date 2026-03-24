import paho.mqtt.client as mqtt
import sqlite3
import json
from datetime import datetime
import firebase_admin
from firebase_admin import credentials, messaging
from flask import Flask, jsonify, send_from_directory
from threading import Thread
from flask import request
from flask_cors import CORS

cred = credentials.Certificate(r"C:\Users\Happy\Downloads\temperaturelab.json")
firebase_admin.initialize_app(cred)
# Configuración
MQTT_BROKER = "192.168.1.65" # Tu PC
MQTT_TOPIC = "laboratorio/temperatura"
DB_NAME = r"C:\Users\Happy\OneDrive\Escritorio\NodeJS\mqttServer\sistema_iot.db"

app = Flask(__name__)
CORS(app)

# 1. Inicializar Base de Datos (Requisito 4.1) [cite: 47, 51]
def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    # Ejecutamos la creación de la tabla inmediatamente
    cursor.execute('''CREATE TABLE IF NOT EXISTS lecturas (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        device_id TEXT,
                        temperature REAL,
                        timestamp DATETIME,
                        estado TEXT,
                        notificacion_enviada TEXT
                   )''')
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS dispositivos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        token TEXT UNIQUE,
        fecha_registro DATETIME
    )
    ''')
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS notificaciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id TEXT,
        temperatura REAL,
        fecha DATETIME,
        estado TEXT,
        enviado_a TEXT
    )
    ''')
    conn.commit()
    conn.close()
    print("✅ Tabla 'lecturas' verificada/creada en la base de datos.")

# Contador para la regla de 3 mediciones consecutivas [cite: 59]
consecutive_high_temp = {}

def on_message(client, userdata, msg):
    global consecutive_high_temp
    data = json.loads(msg.payload)
    temp = data['temperature']
    dev_id = data['device_id']
    ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Motor de Reglas (Requisito 4.2) [cite: 57, 59]
    estado = "normal"

    if dev_id not in consecutive_high_temp:
        consecutive_high_temp[dev_id] = 0
    
    if temp > 30.0:
        consecutive_high_temp[dev_id] += 1
    else:
        consecutive_high_temp[dev_id] = 0

    notificacion = "no"
    if consecutive_high_temp[dev_id] == 3:
        estado = "alerta"
        print(f"¡ALERTA! Temperatura crítica en {dev_id}: {temp}°C")
        notificacion = "si"
        enviar_alerta(temp, dev_id)

    # Guardar en SQLite [cite: 56, 61]
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO lecturas (device_id, temperature, timestamp, estado, notificacion_enviada)
        VALUES (?, ?, datetime('now', 'localtime'), ?, ?)
    """, (dev_id, temp, estado, notificacion))
    conn.commit()
    conn.close()
    print(f"[{ts}] Datos guardados: {temp}°C - Estado: {estado}")

def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print("✅ Python conectado exitosamente al Broker Mosquitto")
        # Es mejor subscribirse aquí para asegurar que la conexión esté lista
        client.subscribe(MQTT_TOPIC)
        print(f"📡 Escuchando el tópico: {MQTT_TOPIC}")
    else:
        print(f"❌ Error de conexión. Código: {rc}")

def enviar_alerta(temp, device_id, mensaje_personalizado=None):
    tokens = obtener_tokens()
    if not tokens:
        print("📢 Enviando a 0 dispositivos...")
        return

    titulo = "🔔 Prueba de Sistema" if mensaje_personalizado else "🚨 Alerta de Temperatura"
    cuerpo = mensaje_personalizado if mensaje_personalizado else f"El dispositivo {device_id} registró {temp}°C"

    print(f"📢 Enviando a {len(tokens)} dispositivos...")
    
    mensaje = messaging.MulticastMessage(
        notification=messaging.Notification(
            title=titulo,
            body=cuerpo,
        ),
        apns=messaging.APNSConfig(
            payload=messaging.APNSPayload(
                aps=messaging.Aps(sound='default', badge=1)
            ),
        ),
        tokens=tokens,
    )

    try:
        # Usamos el método compatible con las últimas versiones
        response = messaging.send_each_for_multicast(mensaje)
        print(f"✅ Enviado con éxito. Éxitos: {response.success_count}, Fallos: {response.failure_count}")
        
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO lecturas (device_id, temperature, timestamp, estado, notificacion_enviada)
            VALUES (?, ?, datetime('now'), 'ALERTA', 'SI')
        """, (device_id, temp))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"❌ Error al enviar o registrar: {e}")


@app.route("/datos")
def datos():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("SELECT device_id, temperature, timestamp, estado FROM lecturas ORDER BY id DESC LIMIT 50")
    rows = cursor.fetchall()
    conn.close()

    # Convertir a JSON bonito
    data = []
    for r in rows:
        data.append({
            "device_id": r[0],
            "temperature": r[1],
            "timestamp": r[2],
            "estado": r[3]
        })

    return jsonify(data)

@app.route("/")
def home():
    return send_from_directory(".", "index.html")

@app.route("/firebase-messaging-sw.js")
def sw():
    return send_from_directory(".", "firebase-messaging-sw.js")

def obtener_tokens():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("SELECT token FROM dispositivos")
    rows = cursor.fetchall()

    conn.close()

    return [r[0] for r in rows]

@app.route("/token", methods=["POST"])
def guardar_token():
    data = request.json
    token = data.get("token")

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT OR IGNORE INTO dispositivos (token, fecha_registro)
        VALUES (?, datetime('now'))
    """, (token,))

    conn.commit()
    conn.close()

    print("📱 Token guardado en DB:", token)
        
    
    return "OK"

@app.route("/test")
def test():
    mensaje_usuario = request.args.get('texto')
    
    if mensaje_usuario:
        enviar_alerta(0, "SISTEMA", mensaje_personalizado=mensaje_usuario)
        return f"Notificación enviada a todos: {mensaje_usuario}"
    else:
        # Si entras solo a /test sin parámetros
        enviar_alerta(35, "BPM180_TEST")
        return "Notificación de prueba de temperatura enviada."

@app.route("/manifest.json")
def manifest():
    return send_from_directory(".", "manifest.json")

def start_mqtt():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message

    client.connect(MQTT_BROKER, 1883, 60)
    client.loop_forever()

if __name__ == "__main__":
    init_db()

    # MQTT en hilo separado
    mqtt_thread = Thread(target=start_mqtt)
    mqtt_thread.start()

    # Flask server
    print("🌐 API corriendo en http://localhost:8080")
    app.run(host="0.0.0.0", port=8080)