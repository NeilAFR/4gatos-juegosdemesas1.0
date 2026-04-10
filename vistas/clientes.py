import customtkinter as ctk
import sqlite3
import re
import threading # Necesario para el hilo de red
from tkinter import messagebox
from datetime import datetime
from database import procesar_sincronizacion # Importamos la función de sincronización

def mostrar_gestion_clientes(panel_derecho, db_path, colores):
    for widget in panel_derecho.winfo_children():
        widget.destroy()

    # --- FUNCIONES DE VALIDACIÓN (Mantenidas) ---
    def validar_dni(p):
        return p.isdigit() and len(p) <= 8 or p == ""

    def validar_celular(p):
        return p.isdigit() and len(p) <= 9 or p == ""

    def validar_correo(correo):
        if correo == "": return True
        return re.match(r"^[\w\.-]+@[\w\.-]+\.\w+$", correo)

    # --- LÓGICA DE BASE DE DATOS ---
    def buscar_cliente():
        dni = entries['dni'].get().strip()
        if not dni:
            lbl_mensaje.configure(text="⚠️ Ingrese un DNI", text_color="red")
            return

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM clientes WHERE dni = ?", (dni,))
        cliente = cursor.fetchone()
        conn.close()

        if cliente:
            limpiar_campos(solo_visual=True)
            entries['nombres'].insert(0, cliente[1])
            entries['correo'].insert(0, cliente[2] if cliente[2] else "")
            entries['numero'].insert(0, cliente[3])
            
            lbl_res_nombre.configure(text=f"{cliente[1]}", text_color=colores['texto_oscuro'])
            lbl_val_dni.configure(text=cliente[0])
            lbl_val_cel.configure(text=cliente[3])
            lbl_val_mail.configure(text=cliente[2] if cliente[2] else "No registrado")
            
            if cliente[4] == 1:
                status_dot.configure(fg_color="#10B981")
                lbl_res_estado.configure(text="ACTIVO", text_color="#10B981", fg_color="#D1FAE5")
                check_activar.select(); check_baja.deselect()
            else:
                status_dot.configure(fg_color="#EF4444")
                lbl_res_estado.configure(text="BAJA", text_color="#EF4444", fg_color="#FEE2E2")
                check_baja.select(); check_activar.deselect()
            
            lbl_mensaje.configure(text="✅ Cliente cargado", text_color="#10B981")
        else:
            lbl_mensaje.configure(text="❌ No encontrado", text_color="#EF4444")
            limpiar_campos()

    def registrar_cliente():
        dni, nombre, correo, numero = entries['dni'].get(), entries['nombres'].get(), entries['correo'].get(), entries['numero'].get()
        if len(dni) != 8 or len(numero) != 9 or not nombre:
            messagebox.showwarning("Atención", "DNI (8 dígitos), Nombre y Celular (9 dígitos) son obligatorios.")
            return
        if not validar_correo(correo):
            messagebox.showerror("Error", "Formato de correo inválido.")
            return

        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            # Aseguramos sincronizado=0 para que el CloudManager lo detecte
            cursor.execute("INSERT INTO clientes (dni, nombre, correo, numero, estado, sincronizado) VALUES (?, ?, ?, ?, 1, 0)",
                           (dni, nombre, correo if correo else None, numero))
            conn.commit()
            conn.close()
            
            # --- DISPARAR SINCRONIZACIÓN ---
            threading.Thread(target=procesar_sincronizacion, daemon=True).start() #
            
            lbl_mensaje.configure(text="✨ ¡Registrado con éxito!", text_color="#10B981")
            buscar_cliente()
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "El DNI ya existe.")

    def modificar_con_clave():
        pwd_dialog = ctk.CTkInputDialog(text="Seguridad: Ingrese clave 'Torahiko':", title="Verificación")
        token = pwd_dialog.get_input()
        if token == "Torahiko":
            realizar_modificacion()
        elif token is not None:
            messagebox.showerror("Error", "Contraseña incorrecta")

    def realizar_modificacion():
        dni = entries['dni'].get()
        nuevo_estado = 1 if check_activar.get() else 0
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            # Marcamos sincronizado=0 para que se actualice en la nube
            cursor.execute("UPDATE clientes SET nombre=?, correo=?, numero=?, estado=?, sincronizado=0 WHERE dni=?",
                           (entries['nombres'].get(), entries['correo'].get(), entries['numero'].get(), nuevo_estado, dni))
            conn.commit()
            conn.close()
            
            # --- DISPARAR SINCRONIZACIÓN ---
            threading.Thread(target=procesar_sincronizacion, daemon=True).start() #
            
            messagebox.showinfo("Éxito", "Datos actualizados correctamente")
            buscar_cliente()
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo modificar: {e}")

    def limpiar_campos(solo_visual=False):
        if not solo_visual: entries['dni'].delete(0, 'end')
        entries['nombres'].delete(0, 'end')
        entries['correo'].delete(0, 'end')
        entries['numero'].delete(0, 'end')
        lbl_res_nombre.configure(text="Esperando...")
        lbl_val_dni.configure(text="--------")
        lbl_val_cel.configure(text="--------")
        lbl_val_mail.configure(text="--------")
        status_dot.configure(fg_color="#CBD5E1")
        lbl_res_estado.configure(text="---", text_color="#64748B", fg_color="#F1F5F9")

    def toggle_check(var):
        if var == "activo" and check_activar.get(): check_baja.deselect()
        if var == "baja" and check_baja.get(): check_activar.deselect()

    # --- DISEÑO DE INTERFAZ (Mantenido igual) ---
    v_dni = (panel_derecho.register(validar_dni), '%P')
    v_cel = (panel_derecho.register(validar_celular), '%P')

    header_box = ctk.CTkFrame(panel_derecho, fg_color="transparent")
    header_box.pack(fill="x", padx=40, pady=(30, 10))
    ctk.CTkLabel(header_box, text="Gestionar Cliente", font=("Outfit", 28, "bold"), text_color=colores['texto_oscuro']).pack(side="left")
    ctk.CTkLabel(header_box, text=f"Fecha Actual: {datetime.now().strftime('%d de %B, %Y')}", font=("Outfit", 12), text_color="#94A3B8").pack(side="right")

    main_body = ctk.CTkFrame(panel_derecho, fg_color="transparent")
    main_body.pack(fill="both", expand=True, padx=30, pady=10)

    form_card = ctk.CTkFrame(main_body, fg_color="#FFFFFF", corner_radius=30, border_width=1, border_color=colores['borde'])
    form_card.pack(side="left", fill="both", expand=True, padx=10, pady=10)

    title_frame = ctk.CTkFrame(form_card, fg_color="transparent")
    title_frame.pack(fill="x", padx=40, pady=(30, 20))
    ctk.CTkLabel(title_frame, text="📋", font=("Segoe UI", 24)).pack(side="left")
    ctk.CTkLabel(title_frame, text=" DATOS DEL CLIENTE", font=("Outfit", 18, "bold"), text_color=colores['texto_oscuro']).pack(side="left", padx=10)

    entries = {}
    fields = [("DNI *", 'dni', v_dni, "Ingrese documento"), ("Nombres y Apellidos *", 'nombres', None, "Nombre completo del cliente"), 
              ("Correo Electrónico", 'correo', None, "ejemplo@correo.com"), ("Celular *", 'numero', v_cel, "900 000 000")]

    for lab, key, validate, placeholder in fields:
        ctk.CTkLabel(form_card, text=lab, font=("Outfit", 13, "bold"), text_color=colores['texto_oscuro']).pack(anchor="w", padx=40, pady=(5, 0))
        e = ctk.CTkEntry(form_card, height=45, corner_radius=15, border_width=2, placeholder_text=placeholder,
                         fg_color="#F8FAFC", validate="key", validatecommand=validate if validate else None)
        e.pack(fill="x", padx=40, pady=(5, 15))
        entries[key] = e

    check_frame = ctk.CTkFrame(form_card, fg_color="transparent")
    check_frame.pack(fill="x", padx=40, pady=5)
    check_activar = ctk.CTkCheckBox(check_frame, text="Activo", font=("Outfit", 13), command=lambda: toggle_check("activo"), 
                                    hover_color=colores['primario'], border_color=colores['primario'], checkbox_width=22, checkbox_height=22)
    check_activar.pack(side="left", padx=(0, 20))
    
    check_activar.select()
    
    check_baja = ctk.CTkCheckBox(check_frame, text="Baja", font=("Outfit", 13), command=lambda: toggle_check("baja"), 
                                 hover_color=colores['primario'], border_color=colores['primario'], checkbox_width=22, checkbox_height=22)
    check_baja.pack(side="left")

    btn_area = ctk.CTkFrame(form_card, fg_color="transparent")
    btn_area.pack(fill="x", padx=40, pady=(30, 40))
    ctk.CTkButton(btn_area, text="Buscar", command=buscar_cliente, font=("Outfit", 13, "bold"), fg_color="#F1F5F9", text_color="#9A3412", hover_color="#FFEDD5", height=45, corner_radius=12).pack(side="left", expand=True, padx=(0, 5))
    ctk.CTkButton(btn_area, text="Registrar", command=registrar_cliente, font=("Outfit", 13, "bold"), fg_color="#F1F5F9", text_color="#9A3412", hover_color="#FFEDD5", height=45, corner_radius=12).pack(side="left", expand=True, padx=5)
    ctk.CTkButton(btn_area, text="Modificar", command=modificar_con_clave, font=("Outfit", 13, "bold"), fg_color="#F1F5F9", text_color="#9A3412", hover_color="#FFEDD5", height=45, corner_radius=12).pack(side="left", expand=True, padx=5)
    ctk.CTkButton(btn_area, text="Limpiar", command=limpiar_campos, font=("Outfit", 13, "bold"), fg_color="#F1F5F9", text_color="#9A3412", hover_color="#FFEDD5", height=45, corner_radius=12, width=80).pack(side="left", padx=(5, 0))

    # --- Perfil y Puntos (Mantenidos igual) ---
    perfil_container = ctk.CTkFrame(main_body, fg_color="transparent", width=420)
    perfil_container.pack(side="right", fill="both", padx=10, pady=10)
    perfil_container.pack_propagate(False)

    card_perfil = ctk.CTkFrame(perfil_container, fg_color="#FFFFFF", corner_radius=35, border_width=1, border_color=colores['borde'])
    card_perfil.pack(fill="both", expand=True, pady=(0, 20))

    avatar_bg = ctk.CTkFrame(card_perfil, width=120, height=120, corner_radius=60, fg_color="#E2E8F0")
    avatar_bg.pack(pady=(40, 10))
    ctk.CTkLabel(avatar_bg, text="👤", font=("Segoe UI", 50)).place(relx=0.5, rely=0.5, anchor="center")
    status_dot = ctk.CTkFrame(avatar_bg, width=22, height=22, corner_radius=11, fg_color="#CBD5E1", border_width=3, border_color="white")
    status_dot.place(relx=0.85, rely=0.85, anchor="center")

    lbl_res_nombre = ctk.CTkLabel(card_perfil, text="Esperando...", font=("Outfit", 22, "bold"), text_color=colores['texto_oscuro'], wraplength=350)
    lbl_res_nombre.pack(pady=5)
    ctk.CTkLabel(card_perfil, text="Ingrese datos para visualizar el perfil", font=("Outfit", 13), text_color="#94A3B8").pack(pady=(0, 20))

    info_box = ctk.CTkFrame(card_perfil, fg_color="transparent")
    info_box.pack(fill="x", padx=40)
    for icon, label, key in [("🆔", "DNI", "dni"), ("📞", "CEL", "cel"), ("✉️", "EMAIL", "mail")]:
        row = ctk.CTkFrame(info_box, fg_color="transparent"); row.pack(fill="x", pady=8)
        ctk.CTkLabel(row, text=label, font=("Outfit", 11, "bold"), text_color="#94A3B8").pack(side="left")
        val = ctk.CTkLabel(row, text="--------", font=("Outfit", 13, "bold"), text_color=colores['texto_oscuro']); val.pack(side="right")
        if key == "dni": lbl_val_dni = val
        elif key == "cel": lbl_val_cel = val
        else: lbl_val_mail = val
        ctk.CTkFrame(info_box, height=1, fg_color="#F1F5F9").pack(fill="x")

    lbl_res_estado = ctk.CTkLabel(card_perfil, text="---", font=("Outfit", 12, "bold"), corner_radius=10, width=100, height=30, fg_color="#F1F5F9", text_color="#64748B")
    lbl_res_estado.pack(pady=30)

    lbl_mensaje = ctk.CTkLabel(form_card, text="", font=("Outfit", 12))
    lbl_mensaje.pack(pady=(0, 20))