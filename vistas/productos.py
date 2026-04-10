import customtkinter as ctk
import sqlite3
from tkinter import messagebox
import tkinter as tk
import threading
from database import CloudManager, DB_PATH
from datetime import datetime

def mostrar_gestion_productos(panel_derecho, db_path, colores):
    for widget in panel_derecho.winfo_children():
        widget.destroy()
    
    # --- FUNCIONES DE VALIDACIÓN ---
    def validar_solo_numeros(p):
        return p.isdigit() or p == ""

    def validar_solo_precios(p):
        if p == "": return True
        try:
            float(p)
            return True
        except ValueError:
            return False

    v_num = (panel_derecho.register(validar_solo_numeros), '%P')
    v_pre = (panel_derecho.register(validar_solo_precios), '%P')

    # --- LÓGICA DE NEGOCIO ---
    def generar_codigo_auto():
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT codigo FROM productos WHERE codigo LIKE 'J%' ORDER BY LENGTH(codigo) DESC, codigo DESC LIMIT 1")
            ultimo = cursor.fetchone()
            conn.close()
            if ultimo:
                numero = int(ultimo[0][1:]) + 1
                return f"J{numero}"
            return "J1"
        except: return "JERR"

    def buscar_producto(event=None):
        nombre = ent_busqueda.get().strip()
        listbox_resultados.delete(0, 'end')
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        if nombre:
            cursor.execute("SELECT codigo, nombre FROM productos WHERE nombre LIKE ?", ('%' + nombre + '%',))
        else:
            cursor.execute("SELECT codigo, nombre FROM productos LIMIT 20")
        
        for cod, nom in cursor.fetchall():
            listbox_resultados.insert('end', f" {cod}  |  {nom}")
        conn.close()

    def cargar_datos_producto(event):
        seleccion = listbox_resultados.curselection()
        if not seleccion: return
        
        texto_sel = listbox_resultados.get(seleccion[0])
        codigo = texto_sel.split("  |  ")[0].strip()
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM productos WHERE codigo = ?", (codigo,))
        p = cursor.fetchone()
        conn.close()

        if p:
            ent_cod.configure(state="normal")
            ent_cod.delete(0, 'end'); ent_cod.insert(0, p[1])
            ent_cod.configure(state="readonly")
            ent_nom.delete(0, 'end'); ent_nom.insert(0, p[2])
            ent_pre.delete(0, 'end'); ent_pre.insert(0, str(p[3]))
            ent_sto.delete(0, 'end'); ent_sto.insert(0, str(p[4]))
            
            if p[5]: 
                var_prev.set(1); ent_pre_prev.configure(state="normal")
                ent_pre_prev.delete(0, 'end'); ent_pre_prev.insert(0, str(p[6]))
            else:
                var_prev.set(0); toggle_preventa()

    def toggle_preventa():
        if var_prev.get():
            ent_pre_prev.configure(state="normal")
            if ent_pre_prev.get() == "No aplica": ent_pre_prev.delete(0, 'end')
        else:
            ent_pre_prev.delete(0, 'end'); ent_pre_prev.insert(0, "No aplica")
            ent_pre_prev.configure(state="disabled")

    def guardar_producto(nuevo=True):
        datos = {
            "cod": ent_cod.get(), "nom": ent_nom.get(), "pre": ent_pre.get(), 
            "sto": ent_sto.get(), "is_p": var_prev.get(), "pre_p": ent_pre_prev.get()
        }
        if not datos["nom"] or not datos["pre"]:
            messagebox.showwarning("Atención", "Nombre y Precio son campos obligatorios."); return

        try:
            val_pre = float(datos["pre"])
            val_sto = int(datos["sto"])
            val_pre_p = float(datos["pre_p"]) if datos["is_p"] else None
            
            conn = sqlite3.connect(db_path); cursor = conn.cursor()
            if nuevo:
                cursor.execute("INSERT INTO productos (codigo, nombre, precio, stock, en_preventa, precio_preventa, sincronizado) VALUES (?,?,?,?,?,?,0)",
                            (datos["cod"], datos["nom"], val_pre, val_sto, datos["is_p"], val_pre_p))
            else:
                cursor.execute("UPDATE productos SET nombre=?, precio=?, stock=?, en_preventa=?, precio_preventa=?, sincronizado=0 WHERE codigo=?",
                            (datos["nom"], val_pre, val_sto, datos["is_p"], val_pre_p, datos["cod"]))
            conn.commit(); conn.close()

            # Sincronización asíncrona
            def sincronizar():
                datos_nube = {"codigo": datos["cod"], "nombre": datos["nom"], "precio": val_pre, "stock": val_sto, "en_preventa": int(datos["is_p"]), "precio_preventa": val_pre_p}
                CloudManager().sincronizar_registro("productos", datos_nube)
            
            threading.Thread(target=sincronizar, daemon=True).start()

            messagebox.showinfo("Éxito", "Producto guardado localmente y sincronizando...")
            limpiar_formulario()
        except Exception as e: messagebox.showerror("Error", f"Fallo al guardar: {e}")

    def limpiar_formulario():
        for e in [ent_nom, ent_pre, ent_sto, ent_pre_prev]: e.delete(0, 'end')
        ent_cod.configure(state="normal"); ent_cod.delete(0, 'end'); ent_cod.insert(0, generar_codigo_auto()); ent_cod.configure(state="readonly")
        var_prev.set(0); toggle_preventa(); buscar_producto()

    # --- DISEÑO DE INTERFAZ (ESTILO BENTO) ---
    header = ctk.CTkFrame(panel_derecho, fg_color="transparent")
    header.pack(fill="x", padx=40, pady=(30, 10))
    ctk.CTkLabel(header, text="Almacén de Juegos", font=("Outfit", 28, "bold"), text_color=colores['texto_oscuro']).pack(side="left")
    
    # Buscador rápido en el header según boceto
    search_bar = ctk.CTkFrame(header, fg_color="white", corner_radius=15, border_width=1, border_color=colores['borde'])
    search_bar.pack(side="right")
    ctk.CTkLabel(search_bar, text="🔍", font=("Segoe UI", 14)).pack(side="left", padx=(15, 5))
    ent_busqueda = ctk.CTkEntry(search_bar, placeholder_text="Buscador rápido...", width=250, height=40, border_width=0, fg_color="transparent")
    ent_busqueda.pack(side="left", padx=(0, 10))
    ent_busqueda.bind("<KeyRelease>", buscar_producto)

    body = ctk.CTkFrame(panel_derecho, fg_color="transparent")
    body.pack(fill="both", expand=True, padx=30, pady=10)

    # COLUMNA IZQUIERDA: Inventario
    col_izq = ctk.CTkFrame(body, fg_color="#FFFFFF", corner_radius=25, border_width=1, border_color=colores['borde'], width=380)
    col_izq.pack(side="left", fill="both", padx=10, pady=10)
    col_izq.pack_propagate(False)

    ctk.CTkLabel(col_izq, text="📦 INVENTARIO ACTUAL", font=("Outfit", 12, "bold"), text_color="#94A3B8").pack(pady=(30, 15))
    
    # Listbox personalizado con scrollbar
    list_container = ctk.CTkFrame(col_izq, fg_color="transparent")
    list_container.pack(fill="both", expand=True, padx=20, pady=(0, 20))
    
    listbox_resultados = tk.Listbox(list_container, bg="white", font=("Outfit", 11), borderwidth=0, highlightthickness=0, 
                                    selectbackground=colores['primario'], selectforeground="white", activestyle='none')
    listbox_resultados.pack(side="left", fill="both", expand=True)
    
    scrollbar = ctk.CTkScrollbar(list_container, command=listbox_resultados.yview)
    scrollbar.pack(side="right", fill="y")
    listbox_resultados.config(yscrollcommand=scrollbar.set)
    listbox_resultados.bind("<<ListboxSelect>>", cargar_datos_producto)

    # COLUMNA DERECHA: Editor
    col_der = ctk.CTkFrame(body, fg_color="#FFFFFF", corner_radius=25, border_width=1, border_color=colores['borde'])
    col_der.pack(side="right", fill="both", expand=True, padx=10, pady=10)

    title_edit = ctk.CTkFrame(col_der, fg_color="transparent")
    title_edit.pack(fill="x", padx=40, pady=(30, 20))
    ctk.CTkLabel(title_edit, text="📝", font=("Segoe UI", 24)).pack(side="left")
    ctk.CTkLabel(title_edit, text=" DETALLES DEL PRODUCTO", font=("Outfit", 18, "bold"), text_color=colores['texto_oscuro']).pack(side="left", padx=10)

    form = ctk.CTkFrame(col_der, fg_color="transparent")
    form.pack(padx=40, fill="both", expand=True)

    # Grid de campos
    grid_f = ctk.CTkFrame(form, fg_color="transparent")
    grid_f.pack(fill="x")
    grid_f.columnconfigure(0, weight=1); grid_f.columnconfigure(1, weight=1)

    # Código y Precio en una fila
    f1_l = ctk.CTkFrame(grid_f, fg_color="transparent"); f1_l.grid(row=0, column=0, sticky="ew", padx=(0, 10))
    ctk.CTkLabel(f1_l, text="CÓDIGO DE JUEGO", font=("Outfit", 10, "bold"), text_color="#94A3B8").pack(anchor="w")
    ent_cod = ctk.CTkEntry(f1_l, height=45, corner_radius=12, fg_color="#F8FAFC", font=("Outfit", 12, "bold"))
    ent_cod.insert(0, generar_codigo_auto()); ent_cod.configure(state="readonly"); ent_cod.pack(fill="x", pady=5)

    f1_r = ctk.CTkFrame(grid_f, fg_color="transparent"); f1_r.grid(row=0, column=1, sticky="ew")
    ctk.CTkLabel(f1_r, text="PRECIO REGULAR (S/.)", font=("Outfit", 10, "bold"), text_color="#94A3B8").pack(anchor="w")
    ent_pre = ctk.CTkEntry(f1_r, height=45, corner_radius=12, fg_color="#F8FAFC", validate="key", validatecommand=v_pre)
    ent_pre.pack(fill="x", pady=5)

    # Nombre del Juego
    ctk.CTkLabel(form, text="NOMBRE DEL JUEGO", font=("Outfit", 10, "bold"), text_color="#94A3B8").pack(anchor="w", pady=(15, 0))
    ent_nom = ctk.CTkEntry(form, height=45, corner_radius=12, fg_color="#F8FAFC", placeholder_text="Ej: Catan, Dixit..."); ent_nom.pack(fill="x", pady=5)

    # Stock
    ctk.CTkLabel(form, text="CANTIDAD EN STOCK", font=("Outfit", 10, "bold"), text_color="#94A3B8").pack(anchor="w", pady=(15, 0))
    ent_sto = ctk.CTkEntry(form, height=45, corner_radius=12, fg_color="#F8FAFC", validate="key", validatecommand=v_num); ent_sto.pack(fill="x", pady=5)

    # Preventa
    var_prev = ctk.IntVar()
    ctk.CTkCheckBox(form, text="Marcar como Producto en Preventa", variable=var_prev, command=toggle_preventa, 
                    font=("Outfit", 12), border_width=2, corner_radius=6).pack(pady=20, anchor="w")
    
    ctk.CTkLabel(form, text="MONTO PREVENTA (S/.)", font=("Outfit", 10, "bold"), text_color="#94A3B8").pack(anchor="w")
    ent_pre_prev = ctk.CTkEntry(form, height=45, corner_radius=12, fg_color="#F8FAFC", validate="key", validatecommand=v_pre, state="disabled")
    ent_pre_prev.insert(0, "No aplica"); ent_pre_prev.pack(fill="x", pady=5)

    # Botones de Acción Estilizados
    btn_box = ctk.CTkFrame(col_der, fg_color="transparent")
    btn_box.pack(fill="x", padx=40, pady=(0, 40))
    
    ctk.CTkButton(btn_box, text="➕ Añadir Producto", command=lambda: guardar_producto(True), 
                  fg_color="#C5E1A5", text_color="#2E7D32", font=("Outfit", 13, "bold"), height=50, corner_radius=15).pack(side="left", expand=True, padx=(0, 5))
    
    ctk.CTkButton(btn_box, text="💾 Actualizar Datos", command=lambda: guardar_producto(False), 
                  fg_color="#B3E5FC", text_color="#0277BD", font=("Outfit", 13, "bold"), height=50, corner_radius=15).pack(side="left", expand=True, padx=5)
    
    ctk.CTkButton(btn_box, text="🧹 Limpiar", command=limpiar_formulario, 
                  fg_color="#F1F5F9", text_color="#64748B", font=("Outfit", 13, "bold"), height=50, corner_radius=15, width=100).pack(side="left", padx=(5, 0))

    buscar_producto() # Carga inicial de datos