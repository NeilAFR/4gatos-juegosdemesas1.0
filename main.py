import customtkinter as ctk
from database import DB_PATH 
import vistas.clientes as vc 
import vistas.ventas as vv
import vistas.consultas as vcon 
import vistas.reportediario as vrd
import vistas.productos as vprod
import vistas.personalizado as vhist
import vistas.backup as vback
import sys
import os
import threading
import certifi
import sqlite3
from database import inicializar_tablas, procesar_sincronizacion, CloudManager, descargar_actualizaciones
from PIL import Image
os.environ['SSL_CERT_FILE'] = certifi.where()

def obtener_ruta_recurso(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)

COLORES_BENTO = {
    'primario': "#4E342E", 'fondo_crema': "#FDF9F6", 'sidebar': "#FDF2E9",
    'mint': "#D1FAE5", 'peach': "#FFEDD5", 'lavender': "#EDE9FE",
    'texto_oscuro': "#1A161F", 'borde': "#E2E8F0"
}

# ================================================================
# CONFIGURACIÓN DE ROL (CAMBIAR ANTES DE EMPAQUETAR)
# "ADMIN" -> Versión para el Jefe (Dashboard visible)
# "TIENDA" -> Versión para el Local (Dashboard oculto)
# ================================================================
ROL_ACTUAL = "ADMIN" 

class AppCafeteria4Gatos(ctk.CTk):
    def __init__(self):
        super().__init__()
        inicializar_tablas()
        self.img_size = (24, 24) 
        self.img_card_size = (34, 34)
        self.botones_nav = {} 
        
        # Sincronización bidireccional automática al arranque
        threading.Thread(target=descargar_actualizaciones, daemon=True).start()
        threading.Thread(target=procesar_sincronizacion, daemon=True).start()
        
        icon_path = obtener_ruta_recurso("cafe.ico")
        if os.path.exists(icon_path):
            self.iconbitmap(icon_path)

        titulo_rol = "Administrativo" if ROL_ACTUAL == "ADMIN" else "Punto de Venta"
        self.title(f"4 Gatos - {titulo_rol}")
        self.geometry("1536x840")
        ctk.set_appearance_mode("light")
        self.configure(fg_color=COLORES_BENTO['fondo_crema'])

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- SIDEBAR ---
        self.sidebar_frame = ctk.CTkFrame(self, width=280, fg_color=COLORES_BENTO["sidebar"], corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.pack_propagate(False)

        logo_container = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        logo_container.pack(pady=(50, 30), padx=20, fill="x")
        self.logo_label = ctk.CTkLabel(logo_container, text="4  GATOS", font=("Outfit", 34, "bold"), text_color=COLORES_BENTO["texto_oscuro"])
        self.logo_label.pack()
        ctk.CTkFrame(logo_container, height=2, fg_color="#F1F5F9", width=180).pack(pady=10)
        ctk.CTkLabel(logo_container, text="CAFÉ LÚDICO", font=("Outfit", 12, "bold"), text_color="#94A3B8").pack()

        # --- CONSTRUCCIÓN DINÁMICA DEL MENÚ SEGÚN ROL ---
        menu_config = []
        
        # Solo el ADMIN ve el Dashboard
        if ROL_ACTUAL == "ADMIN":
            menu_config.append(("dashboard", "Dashboard Principal", self.show_dashboard))
        
        # Opciones comunes para ambos roles
        menu_config.extend([
            ("clientes", "Gestionar Cliente", self.nav_clientes),
            ("ventas", "Realizar Venta", self.nav_venta),
            ("dni", "Consultar DNI", self.nav_consulta),
            ("productos", "Gestionar Producto", self.nav_almacen),
            ("reportes", "Reporte Diario", self.nav_reporte),
            ("reportes", "Reporte Personalizado", self.nav_personalizado),
            ("database", "Seguridad / Backup", self.nav_backup)
        ])

        for icono, texto, comando in menu_config:
            self.crear_boton_nav(icono, texto, comando)

        self.main_view = ctk.CTkFrame(self, fg_color="transparent")
        self.main_view.grid(row=0, column=1, sticky="nsew", padx=40, pady=30)
        
        # --- CARGA DE VISTA INICIAL SEGÚN ROL ---
        if ROL_ACTUAL == "ADMIN":
            self.actualizar_estilo_nav("Dashboard Principal")
            self.show_dashboard()
        else:
            # Para la tienda, empezamos directamente en la acción de venta
            self.actualizar_estilo_nav("Realizar Venta")
            self.nav_venta()

    def crear_boton_nav(self, nombre_icono, texto, comando):
        ruta_n = obtener_ruta_recurso(os.path.join("assets", f"{nombre_icono}.png"))
        ruta_w = obtener_ruta_recurso(os.path.join("assets", f"{nombre_icono}_w.png"))
        
        iconos = {}
        if os.path.exists(ruta_n):
            img_n = Image.open(ruta_n)
            iconos['normal'] = ctk.CTkImage(light_image=img_n, dark_image=img_n, size=self.img_size)
            if os.path.exists(ruta_w):
                img_w = Image.open(ruta_w)
                iconos['blanco'] = ctk.CTkImage(light_image=img_w, dark_image=img_w, size=self.img_size)

        btn = ctk.CTkButton(self.sidebar_frame, text=f"  {texto}", 
                            command=lambda t=texto, c=comando: self.gestionar_click(t, c),
                            image=iconos.get('normal'), font=("Outfit", 14, "bold"),
                            fg_color="transparent", text_color="#64748B",
                            hover_color="#EAD7C7", height=50, anchor="w", corner_radius=12)
        btn.pack(pady=3, padx=25, fill="x")
        btn.iconos_data = iconos 
        self.botones_nav[texto] = btn

    def gestionar_click(self, texto, comando):
        self.actualizar_estilo_nav(texto)
        comando()

    def actualizar_estilo_nav(self, texto_activo):
        for texto, btn in self.botones_nav.items():
            if texto == texto_activo:
                btn.configure(fg_color="#4E342E", text_color="white", image=btn.iconos_data.get('blanco'))
            else:
                btn.configure(fg_color="transparent", text_color="#64748B", image=btn.iconos_data.get('normal'))

    def show_dashboard(self):
        for widget in self.main_view.winfo_children(): widget.destroy()
        
        header_frame = ctk.CTkFrame(self.main_view, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 30))
        ctk.CTkLabel(header_frame, text="Resumen General", font=("Outfit", 28, "bold"), text_color=COLORES_BENTO['texto_oscuro']).pack(anchor="w")
        ctk.CTkLabel(header_frame, text="Estado actual del café lúdico y sincronización.", font=("Outfit", 15), text_color="#64748B").pack(anchor="w")

        cards_container = ctk.CTkFrame(self.main_view, fg_color="transparent")
        cards_container.pack(fill="x")
        cards_container.columnconfigure((0, 1, 2, 3), weight=1, uniform="equal")

        try:
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("""SELECT SUM(total) FROM ventas WHERE strftime('%Y-%m-%d', fecha_hora) = strftime('%Y-%m-%d', 'now', 'localtime')""")
            ventas_hoy = cur.fetchone()[0] or 0.0
            cur.execute("SELECT COUNT(*) FROM clientes"); total_clientes = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM productos"); total_productos = cur.fetchone()[0]
            cur.execute("SELECT id, total, fecha_hora FROM ventas ORDER BY id DESC LIMIT 5"); ultimas_ventas = cur.fetchall()
            
            cur.execute("""
                SELECT p.nombre, COUNT(d.producto_id) as vtas 
                FROM detalle_venta d JOIN productos p ON d.producto_id = p.id 
                GROUP BY p.nombre ORDER BY vtas DESC LIMIT 3
            """)
            top_db = cur.fetchall()
            conn.close()
        except: ventas_hoy, total_clientes, total_productos, ultimas_ventas, top_db = 0, 0, 0, [], []

        self.crear_card(cards_container, 0, "Ventas del Día", f"S/ {ventas_hoy:.2f}", COLORES_BENTO['mint'], "#065F46", "dinero")
        self.crear_card(cards_container, 1, "Clientes Registrados", str(total_clientes), COLORES_BENTO['peach'], "#9A3412", "clientes2")
        self.crear_card(cards_container, 2, "Juegos en Stock", str(total_productos), COLORES_BENTO['lavender'], "#5B21B6", "almacen")

        status_cloud = CloudManager().hay_conexion()
        color_status = "#10B981" if status_cloud else "#EF4444"
        card_status = ctk.CTkFrame(cards_container, fg_color="white", corner_radius=30, border_width=1, border_color=COLORES_BENTO['borde'])
        card_status.grid(row=0, column=3, padx=(10, 0), sticky="nsew")
        card_status.pack_propagate(False)
        ctk.CTkLabel(card_status, text="Sincronización en la Nube", font=("Outfit", 14, "bold"), text_color="grey").pack(pady=(60, 5))
        ctk.CTkFrame(card_status, width=15, height=15, corner_radius=10, fg_color=color_status).pack(pady=5)
        ctk.CTkLabel(card_status, text="En Línea" if status_cloud else "Desconectado", font=("Outfit", 18, "bold"), text_color=COLORES_BENTO['texto_oscuro']).pack()

        inf_container = ctk.CTkFrame(self.main_view, fg_color="transparent")
        inf_container.pack(fill="both", expand=True, pady=30)
        inf_container.columnconfigure(0, weight=7); inf_container.columnconfigure(1, weight=3)

        tabla_frame = ctk.CTkFrame(inf_container, fg_color="#FFFFFF", corner_radius=30, border_width=1, border_color=COLORES_BENTO['borde'])
        tabla_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 20))
        ctk.CTkLabel(tabla_frame, text="Últimas Ventas", font=("Outfit", 20, "bold"), text_color=COLORES_BENTO['texto_oscuro']).pack(pady=20, padx=30, anchor="w")
        for v in ultimas_ventas:
            fila = ctk.CTkFrame(tabla_frame, fg_color="transparent")
            fila.pack(fill="x", padx=30, pady=8)
            ctk.CTkLabel(fila, text=f"Venta #{v[0]:04d}", font=("Outfit", 13, "bold")).pack(side="left")
            ctk.CTkLabel(fila, text=f"S/ {v[1]:.2f}", font=("Outfit", 13, "bold"), text_color=COLORES_BENTO['primario']).pack(side="right")
            ctk.CTkLabel(fila, text=f"{v[2]}", font=("Outfit", 11), text_color="grey").pack(side="right", padx=25)
            ctk.CTkFrame(tabla_frame, height=1, fg_color="#F1F5F9").pack(fill="x", padx=30)

        ranking_frame = ctk.CTkFrame(inf_container, fg_color="#FFFFFF", corner_radius=30, border_width=1, border_color=COLORES_BENTO['borde'])
        ranking_frame.grid(row=0, column=1, sticky="nsew")
        ctk.CTkLabel(ranking_frame, text="Top Juegos", font=("Outfit", 20, "bold")).pack(pady=25, padx=25, anchor="w")
        
        max_v = top_db[0][1] if top_db else 1
        for i, (nombre, vtas) in enumerate(top_db, 1):
            box = ctk.CTkFrame(ranking_frame, fg_color="transparent")
            box.pack(fill="x", padx=25, pady=5)
            ctk.CTkLabel(box, text=f"{i}. {nombre}", font=("Outfit", 12, "bold")).pack(side="left")
            ctk.CTkLabel(box, text=f"{vtas} vtas", font=("Outfit", 11), text_color="grey").pack(side="right")
            prog = ctk.CTkProgressBar(ranking_frame, width=180, height=8, progress_color=COLORES_BENTO['primario'], fg_color="#F1F5F9")
            prog.set(vtas / max_v)
            prog.pack(padx=25, pady=(0, 15))

    def crear_card(self, master, col, titulo, valor, color_bg, color_txt, nombre_icono):
        card = ctk.CTkFrame(master, fg_color=color_bg, corner_radius=30, height=180)
        card.grid(row=0, column=col, padx=10, sticky="nsew")
        card.pack_propagate(False)
        ruta = obtener_ruta_recurso(os.path.join("assets", f"{nombre_icono}.png"))
        if os.path.exists(ruta):
            img = Image.open(ruta)
            icono = ctk.CTkImage(light_image=img, dark_image=img, size=self.img_card_size)
            h = ctk.CTkFrame(card, fg_color="transparent")
            h.pack(pady=(25, 0), padx=30, fill="x")
            ctk.CTkLabel(h, image=icono, text="").pack(side="left")
            ctk.CTkLabel(h, text=titulo, font=("Outfit", 14, "bold"), text_color=color_txt).pack(side="left", padx=10)
        ctk.CTkLabel(card, text=valor, font=("Outfit", 36, "bold"), text_color=color_txt).pack(padx=30, pady=(50, 0), anchor="w")

    # --- MÉTODOS DE NAVEGACIÓN ---
    def nav_clientes(self):
        threading.Thread(target=descargar_actualizaciones, daemon=True).start()
        vc.mostrar_gestion_clientes(self.main_view, DB_PATH, COLORES_BENTO)
    
    def nav_venta(self):
        threading.Thread(target=descargar_actualizaciones, daemon=True).start()
        vv.mostrar_ventas(self.main_view, DB_PATH, COLORES_BENTO)
    
    def nav_consulta(self): 
        vcon.mostrar_consulta_dni(self.main_view, DB_PATH, COLORES_BENTO)
    
    def nav_reporte(self): 
        vrd.mostrar_reporte_diario(self.main_view, DB_PATH, COLORES_BENTO)
    
    def nav_almacen(self):
        threading.Thread(target=descargar_actualizaciones, daemon=True).start()
        vprod.mostrar_gestion_productos(self.main_view, DB_PATH, COLORES_BENTO)
    
    def nav_personalizado(self): 
        vhist.mostrar_reporte_personalizado(self.main_view, DB_PATH, COLORES_BENTO)
    
    def nav_backup(self): 
        vback.mostrar_seccion_backup(self.main_view, DB_PATH, COLORES_BENTO)

if __name__ == "__main__":
    app = AppCafeteria4Gatos(); app.mainloop()