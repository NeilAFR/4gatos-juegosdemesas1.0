import sqlite3
import os
import sys
from supabase import create_client, Client
import httpx

# --- RUTAS ---
def obtener_ruta_db():
    # Eliminamos el IF para que SIEMPRE vaya a AppData, 
    # así evitas confusiones de archivos duplicados.
    base_dir = os.environ.get('APPDATA', os.path.expanduser("~"))
    app_dir = os.path.join(base_dir, "CafeteriaPOS") 
    
    os.makedirs(app_dir, exist_ok=True)
    return os.path.join(app_dir, "cafeteria_pos.db")

DB_PATH = obtener_ruta_db()

# --- CLASE DE NUBE ---
class CloudManager:
    URL = "https://ecetrexindkbrlfbwlbw.supabase.co"
    KEY = "sb_publishable_91s6fEdwLHB8JVAqInu6EQ_TpIiahJz"

    def __init__(self):
        try:
            # Usamos la inicialización estándar que es más estable en ejecutables
            self.client: Client = create_client(self.URL, self.KEY)
        except Exception as e:
            print(f"Error inicializando Supabase: {e}")
            self.client = None

    def hay_conexion(self):
        if not self.client: return False
        try:
            # Una consulta simple para verificar el estado
            self.client.table("productos").select("id").limit(1).execute()
            return True
        except Exception as e: 
            print(f"Fallo de conexión: {e}")
            return False
        
    # IMPORTANTE: Este método debe estar identado dentro de la clase
    def sincronizar_registro(self, tabla, datos):
        if not self.client: return False
        try:
            # Definimos la columna clave según la tabla
            p_key = "id"
            if tabla == "productos": p_key = "codigo"
            elif tabla == "clientes": p_key = "dni"
            
            self.client.table(tabla).upsert(datos, on_conflict=p_key).execute()
            return True
        except Exception as e:
            print(f"Error sincronizando {tabla}: {e}")
            return False

# --- LÓGICA DE TABLAS ---
def inicializar_tablas():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Crear tabla productos si no existe
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE,
            nombre TEXT,
            precio REAL,
            stock INTEGER,
            en_preventa INTEGER DEFAULT 0,
            precio_preventa REAL DEFAULT 0,
            sincronizado INTEGER DEFAULT 0
        )
    """)


    # Crear tabla clientes si no existe
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS clientes (
            dni TEXT PRIMARY KEY,
            nombre TEXT,
            correo TEXT,
            numero TEXT,
            estado INTEGER DEFAULT 1,
            sincronizado INTEGER DEFAULT 0
        )
    """)

    # Tablas de transacciones (Ventas y Detalles)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dni_cliente TEXT,
            total REAL,
            fecha_hora TEXT,
            tickets_usados TEXT,
            sincronizado INTEGER DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS detalle_venta (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            venta_id INTEGER,
            producto_id TEXT,
            precio_unitario REAL,
            cantidad INTEGER,
            precio_total REAL
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dni_cliente TEXT NOT NULL,
            monto REAL NOT NULL,
            usado INTEGER DEFAULT 0,
            fecha_gen TEXT NOT NULL,
            venta_origen_id INTEGER,
            sincronizado INTEGER DEFAULT 0
        )
    """)
    # Asegurar que la columna 'sincronizado' exista en todas (tu lógica original)
    tablas = ["clientes", "productos", "ventas", "detalle_venta", "tickets"]
    for tabla in tablas:
        try:
            cursor.execute(f"ALTER TABLE {tabla} ADD COLUMN sincronizado INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass 
        
    try:
        cursor.execute("ALTER TABLE detalle_venta ADD COLUMN nombre_manual TEXT")
        print("🛠️ [DB FIX] Columna 'nombre_manual' añadida a detalle_venta")
    except sqlite3.OperationalError:
        pass
    
    conn.commit()
    conn.close()
    print("Estructura de base de datos verificada y creada.")

def procesar_sincronizacion():
    cloud = CloudManager()
    if not cloud.hay_conexion(): return 

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # --- 1. SINCRONIZACIÓN DE CLIENTES (Bloque Faltante) ---
    try:
        # Buscamos clientes que no han sido subidos o fueron modificados
        cur.execute("SELECT dni, nombre, correo, numero, estado FROM clientes WHERE sincronizado = 0")
        clientes_pendientes = cur.fetchall()

        for c in clientes_pendientes:
            data_c = {
                "dni": c[0],
                "nombre": c[1],
                "correo": c[2],
                "numero": c[3],
                "estado": c[4]
            }
            # Usamos upsert para que si el DNI ya existe, solo actualice los datos
            if cloud.sincronizar_registro("clientes", data_c):
                cur.execute("UPDATE clientes SET sincronizado = 1 WHERE dni = ?", (c[0],))
                print(f" Cliente {c[0]} sincronizado.")
    except Exception as e:
        print(f"Error en bucle de clientes: {e}")

    # --- 2. PRODUCTOS (Opcional, si también quieres automatizarlos) ---
    try:
        cur.execute("SELECT codigo, nombre, precio, stock FROM productos WHERE sincronizado = 0")
        prods_pendientes = cur.fetchall()
        for p in prods_pendientes:
            data_p = {"codigo": p[0], "nombre": p[1], "precio": p[2], "stock": p[3]}
            if cloud.sincronizar_registro("productos", data_p):
                cur.execute("UPDATE productos SET sincronizado = 1 WHERE codigo = ?", (p[0],))
    except: pass

# --- 3. VENTAS Y SUS DETALLES (Corregido Anti-Duplicados) ---
    cur.execute("SELECT * FROM ventas WHERE sincronizado = 0")
    ventas_pendientes = cur.fetchall()

# --- 3. VENTAS Y SUS DETALLES (Corregido Anti-Duplicados y Anti-Cortes) ---
    cur.execute("SELECT * FROM ventas WHERE sincronizado = 0")
    ventas_pendientes = cur.fetchall()

    for v in ventas_pendientes:
        id_local = v[0]
        try:
            data_v = {"dni_cliente": v[1], "total": v[2], "fecha_hora": v[3], "tickets_usados": v[4]}
            res_v = cloud.client.table("ventas").insert(data_v).execute()
            
            if res_v.data and len(res_v.data) > 0:
                id_nube = res_v.data[0]['id']
                
                cur.execute("SELECT venta_id, producto_id, precio_unitario, cantidad, precio_total, nombre_manual FROM detalle_venta WHERE venta_id = ?", (id_local,))
                detalles = cur.fetchall()
                
                data_d_list = []
                for d in detalles:
                    data_d_list.append({
                        "venta_id": id_nube, 
                        "producto_id": d[1],
                        "precio_unitario": d[2],
                        "cantidad": d[3],
                        "precio_total": d[4],
                        "nombre_manual": d[5]
                    })
                
                if data_d_list:
                    cloud.client.table("detalle_venta").insert(data_d_list).execute()

                # --- MAGIA ANTI-MULTIPLICACIÓN ---
                cur.execute("UPDATE ventas SET id = ?, sincronizado = 1 WHERE id = ?", (id_nube, id_local))
                cur.execute("UPDATE tickets SET venta_origen_id = ? WHERE venta_origen_id = ?", (id_nube, id_local))
                cur.execute("DELETE FROM detalle_venta WHERE venta_id = ?", (id_local,))
                
                # 🚀 GUARDADO INDIVIDUAL: Si se va el internet, las ventas anteriores ya están a salvo
                conn.commit()

        except Exception as e:
            ruta_log = os.path.join(os.path.dirname(DB_PATH), "error_sync.txt")
            with open(ruta_log, "a", encoding="utf-8") as f:
                f.write(f"Error sync venta #{id_local}: {str(e)}\n")

    # --- 4. TICKETS (Tu lógica existente se queda igual aquí abajo) ---
    cur.execute("SELECT id, dni_cliente, monto, usado, venta_origen_id, fecha_gen FROM tickets WHERE sincronizado = 0")
    tickets_pendientes = cur.fetchall()

    for t in tickets_pendientes:
        try:
            data_t = {
                    "id": t[0],
                    "dni_cliente": t[1],
                    "monto": t[2],
                    "usado": t[3],
                    "venta_origen_id": t[4],
                    "fecha_gen": t[5]
                }
            res_t = cloud.client.table("tickets").upsert(data_t, on_conflict="id").execute()
            if res_t.data:
                    cur.execute("UPDATE tickets SET sincronizado = 1 WHERE id = ?", (t[0],))
        except Exception as e:
                print(f"Error conciliando ticket {t[0]}: {e}")

    conn.commit()
    conn.close()

    descargar_actualizaciones()
    
def descargar_actualizaciones():
    cloud = CloudManager()
    if not cloud.hay_conexion(): return 

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    try:
        # --- 1. PRODUCTOS (Precios y Stock del Jefe) ---
        res_prods = cloud.client.table("productos").select("*").execute()
        if res_prods.data:
            for p in res_prods.data:
                cur.execute("""
                    INSERT INTO productos (id, codigo, nombre, precio, stock, en_preventa, precio_preventa, sincronizado) 
                    VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                    ON CONFLICT(codigo) DO UPDATE SET 
                        nombre=excluded.nombre, precio=excluded.precio, stock=excluded.stock, 
                        en_preventa=excluded.en_preventa, precio_preventa=excluded.precio_preventa, sincronizado=1
                """, (p['id'], p['codigo'], p['nombre'], p['precio'], p['stock'], p['en_preventa'], p['precio_preventa']))

        # --- 2. CLIENTES (Estados y Datos Actualizados) ---
        res_clis = cloud.client.table("clientes").select("*").execute()
        if res_clis.data:
            for c in res_clis.data:
                cur.execute("""
                    INSERT INTO clientes (dni, nombre, correo, numero, estado, sincronizado)
                    VALUES (?, ?, ?, ?, ?, 1)
                    ON CONFLICT(dni) DO UPDATE SET 
                        nombre=excluded.nombre, correo=excluded.correo, numero=excluded.numero, 
                        estado=excluded.estado, sincronizado=1
                """, (c['dni'], c['nombre'], c['correo'], c['numero'], c['estado']))

        # --- 3. TICKETS (Cupones usados/generados en otras terminales) ---
        res_tks = cloud.client.table("tickets").select("*").execute()
        if res_tks.data:
            for t in res_tks.data:
                cur.execute("""
                    INSERT INTO tickets (id, dni_cliente, monto, usado, venta_origen_id, fecha_gen, sincronizado)
                    VALUES (?, ?, ?, ?, ?, ?, 1)
                    ON CONFLICT(id) DO UPDATE SET 
                        usado=excluded.usado, sincronizado=1
                """, (t['id'], t['dni_cliente'], t['monto'], t['usado'], t['venta_origen_id'], t['fecha_gen']))
                
        # --- 4. VENTAS (Historial para el Dashboard del Jefe) ---
        res_ventas = cloud.client.table("ventas").select("*").execute()
        if res_ventas.data:
            for v in res_ventas.data:
                # Usamos INSERT OR IGNORE para que si la venta ya está en esta PC, no dé error
                cur.execute("""
                    INSERT OR IGNORE INTO ventas (id, dni_cliente, total, fecha_hora, tickets_usados, sincronizado)
                    VALUES (?, ?, ?, ?, ?, 1)
                """, (v['id'], v['dni_cliente'], v['total'], v['fecha_hora'], v.get('tickets_usados')))

        # --- 5. DETALLE DE VENTAS (Para los Reportes PDF) ---
        res_detalles = cloud.client.table("detalle_venta").select("*").execute()
        if res_detalles.data:
            for d in res_detalles.data:
                # El get('producto_id') y get('nombre_manual') evitan errores si el campo es NULL en Supabase
                cur.execute("""
                    INSERT OR IGNORE INTO detalle_venta (id, venta_id, producto_id, precio_unitario, cantidad, precio_total, nombre_manual)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (d['id'], d['venta_id'], d.get('producto_id'), d['precio_unitario'], d['cantidad'], d['precio_total'], d.get('nombre_manual')))
        conn.commit()
        print(" [SYNC] Datos maestros actualizados desde la nube.")
    except Exception as e:
        print(f" [SYNC ERROR]: {e}")
    finally:
        conn.close()