import customtkinter as ctk
import sqlite3
from tkinter import messagebox, ttk

def mostrar_consulta_dni(panel_derecho, db_path, colores):
    # Limpiar panel para evitar duplicados
    for widget in panel_derecho.winfo_children():
        widget.destroy()

    # --- HEADER DE BÚSQUEDA ---
    header_frame = ctk.CTkFrame(panel_derecho, fg_color="transparent")
    header_frame.pack(fill="x", padx=40, pady=(30, 20))

    ctk.CTkLabel(header_frame, text="Consulta de Beneficios", 
                 font=("Outfit", 28, "bold"), text_color=colores['texto_oscuro']).pack(side="left")

    # Contenedor de Búsqueda (Input + Botón Buscar)
    search_container = ctk.CTkFrame(header_frame, fg_color="white", corner_radius=15, border_width=1, border_color=colores['borde'])
    search_container.pack(side="right")

    ent_dni_query = ctk.CTkEntry(search_container, placeholder_text="Ingrese DNI a consultar...", 
                                 width=250, height=45, border_width=0, fg_color="transparent", font=("Outfit", 13))
    ent_dni_query.pack(side="left", padx=(15, 5))

    # --- CUERPO PRINCIPAL (DISEÑO BENTO) ---
    container = ctk.CTkFrame(panel_derecho, fg_color="transparent")
    container.pack(fill="both", expand=True, padx=30, pady=10)

    # Panel Izquierdo: Datos del Cliente
    panel_info = ctk.CTkFrame(container, fg_color="#FFFFFF", corner_radius=25, border_width=1, border_color=colores['borde'])
    panel_info.pack(side="left", fill="both", expand=True, padx=10, pady=10)
    panel_info.pack_propagate(False)

    ctk.CTkLabel(panel_info, text="DATOS DEL CLIENTE", font=("Outfit", 12, "bold"), text_color="#94A3B8").pack(pady=(40, 20))
    
    info_layout = ctk.CTkFrame(panel_info, fg_color="transparent")
    info_layout.pack(fill="x", padx=40)

    def crear_campo_info(master, titulo):
        f = ctk.CTkFrame(master, fg_color="transparent")
        f.pack(fill="x", pady=15)
        ctk.CTkLabel(f, text=titulo, font=("Outfit", 11, "bold"), text_color="#94A3B8").pack(anchor="w")
        lbl = ctk.CTkLabel(f, text="---", font=("Outfit", 15, "bold"), text_color=colores['texto_oscuro'])
        lbl.pack(anchor="w")
        return lbl

    lbl_nombre = crear_campo_info(info_layout, "Nombre")
    lbl_correo = crear_campo_info(info_layout, "Correo")
    
    ctk.CTkLabel(info_layout, text="Estado", font=("Outfit", 11, "bold"), text_color="#94A3B8").pack(anchor="w", pady=(15, 5))
    lbl_estado = ctk.CTkLabel(info_layout, text="---", font=("Outfit", 12, "bold"), corner_radius=10, width=100, height=30, fg_color="#F1F5F9", text_color="#64748B")
    lbl_estado.pack(anchor="w")

    # Panel Derecho: Cupones
    panel_tickets = ctk.CTkFrame(container, fg_color="#FFFFFF", corner_radius=25, border_width=1, border_color=colores['borde'])
    panel_tickets.pack(side="right", fill="both", expand=True, padx=10, pady=10)

    title_tk = ctk.CTkFrame(panel_tickets, fg_color="transparent")
    title_tk.pack(pady=(40, 10))
    ctk.CTkLabel(title_tk, text="🎟️", font=("Segoe UI", 24)).pack(side="left", padx=10)
    ctk.CTkLabel(title_tk, text="CUPONES DISPONIBLES", font=("Outfit", 14, "bold"), text_color=colores['texto_oscuro']).pack(side="left")

    style = ttk.Style()
    style.configure("Consulta.Treeview", font=("Outfit", 11), rowheight=35)
    
    tree_frame = ctk.CTkFrame(panel_tickets, fg_color="white", corner_radius=15, border_width=1, border_color="#F1F5F9")
    tree_frame.pack(padx=30, pady=20, fill="both", expand=True)

    tree = ttk.Treeview(tree_frame, columns=("ID", "Valor"), show="headings", style="Consulta.Treeview")
    tree.heading("ID", text="CÓDIGO TICKET")
    tree.heading("Valor", text="VALOR (S/.)")
    tree.column("ID", anchor="center", width=120)
    tree.column("Valor", anchor="center", width=120)
    tree.pack(padx=5, pady=5, fill="both", expand=True)

    # --- LÓGICA DE BÚSQUEDA ---
    def ejecutar_busqueda():
        dni = ent_dni_query.get().strip()
        if len(dni) != 8 or not dni.isdigit():
            messagebox.showwarning("DNI Inválido", "Por favor, ingrese un DNI de 8 dígitos.")
            return

        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("SELECT nombre, correo, estado FROM clientes WHERE dni = ?", (dni,))
        cliente = cur.fetchone()

        for item in tree.get_children():
            tree.delete(item)

        if cliente:
            nombre, correo, estado = cliente
            lbl_nombre.configure(text=nombre)
            lbl_correo.configure(text=correo if correo else 'No registrado')
            
            if estado == 1:
                lbl_estado.configure(text="ACTIVO", text_color="#10B981", fg_color="#D1FAE5")
            else:
                lbl_estado.configure(text="DADO DE BAJA", text_color="#EF4444", fg_color="#FEE2E2")

            cur.execute("SELECT id, monto FROM tickets WHERE dni_cliente = ? AND usado = 0", (dni,))
            cupones = cur.fetchall()
            for cup in cupones:
                tree.insert("", "end", values=(f"TK-{cup[0]:04d}", f"S/ {cup[1]:.2f}"))
            
            if not cupones:
                lbl_estado.configure(text="SIN CUPONES", text_color="#64748B", fg_color="#F1F5F9")
        else:
            messagebox.showinfo("No encontrado", "El DNI no figura en nuestra base de datos.")
            mostrar_consulta_dni(panel_derecho, db_path, colores) # Reset visual

        conn.close()

    # Botón Buscar (Color Coral del Boceto)
    btn_search = ctk.CTkButton(search_container, text="Consultar", command=ejecutar_busqueda, 
                               fg_color="#F87171", hover_color="#EF4444", text_color="white", 
                               height=45, width=100, corner_radius=15, font=("Outfit", 13, "bold"))
    btn_search.pack(side="right")

    # Botón Limpiar Pantalla (Inferior)
    ctk.CTkButton(panel_derecho, text="🔄 Limpiar Pantalla", 
                  command=lambda: mostrar_consulta_dni(panel_derecho, db_path, colores),
                  fg_color="#F1F5F9", text_color="#64748B", width=220, height=45, corner_radius=15, 
                  font=("Outfit", 12, "bold")).pack(pady=(10, 30))