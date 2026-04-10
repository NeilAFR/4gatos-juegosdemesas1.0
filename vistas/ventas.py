import customtkinter as ctk
import sqlite3
from tkinter import messagebox, ttk
from datetime import datetime
import threading
from database import CloudManager, procesar_sincronizacion

# --- Clase de Autocompletado (Mantenida intacta) ---
class CTkAutocompleteEntry(ctk.CTkEntry):
    def __init__(self, master, lista, **kwargs):
        super().__init__(master, **kwargs)
        self.lista = sorted(lista)
        self._variable = ctk.StringVar()
        self.configure(textvariable=self._variable)
        self._variable.trace_add('write', self._on_change)
        self.listbox = None
        self.listbox_open = False
    
    def _on_change(self, *args):
        val = self._variable.get()
        if not val: self._close_listbox()
        else:
            matches = [w for w in self.lista if val.lower() in w.lower()]
            if matches: self._show_listbox(matches)
            else: self._close_listbox()

    def _show_listbox(self, matches):
        if not self.listbox_open:
            self.listbox = ttk.Treeview(self.master, columns=("nombre"), show="", height=5)
            self.listbox.column("#0", width=0, stretch="no")
            self.listbox.bind("<<TreeviewSelect>>", self._on_select)
            self.listbox.place(x=self.winfo_x(), y=self.winfo_y() + self.winfo_height())
            self.listbox_open = True
        self.listbox.delete(*self.listbox.get_children())
        for m in matches: self.listbox.insert("", "end", values=(m,))

    def _on_select(self, event):
        sel = self.listbox.selection()
        if sel:
            item = self.listbox.item(sel[0])['values'][0]
            self._variable.set(item)
            self._close_listbox()
            self.event_generate("<<AutocompleteSelected>>")

    def _close_listbox(self):
        if self.listbox_open:
            self.listbox.destroy()
            self.listbox_open = False

# --- Módulo Principal de Ventas ---
def mostrar_ventas(panel_derecho, db_path, colores):
    def validar_dni_8(p):
        return (p.isdigit() and len(p) <= 8) or p == ""
    v_dni = (panel_derecho.register(validar_dni_8), '%P')
    
    cliente_actual = {"dni": None, "nombre": None}
    carrito = [] 
    tickets_disponibles = []
    tickets_seleccionados_ids = []
    descuento_seleccionado = 0.0
    
    for widget in panel_derecho.winfo_children(): widget.destroy()

    def redondear_centimos(valor):
        parte_entera = int(valor)
        decimales = round(valor - parte_entera, 2)
        residuo = round(decimales % 0.10, 2)
        if 0.01 <= residuo <= 0.04: centimos = decimales - residuo
        elif 0.05 <= residuo <= 0.09: centimos = decimales + (0.10 - residuo)
        else: centimos = decimales
        return round(parte_entera + centimos, 2)

    # Banner superior de identificación
    banner_cli = ctk.CTkFrame(panel_derecho, fg_color="#FFFFFF", corner_radius=20, border_width=1, border_color=colores['borde'])
    banner_cli.pack(fill="x", padx=20, pady=10)

    main_body = ctk.CTkFrame(panel_derecho, fg_color="transparent")
    main_body.pack(fill="both", expand=True, padx=20)

    p_izq = ctk.CTkFrame(main_body, fg_color="#FFFFFF", corner_radius=25, border_width=1, border_color=colores['borde'])
    p_der = ctk.CTkFrame(main_body, fg_color="#FDF2E9", corner_radius=25, border_width=1, border_color=colores['borde'], width=440)

    def confirmar_cliente():
            dni = ent_dni.get().strip()
            if dni != "00000000" and len(dni) != 8:
                messagebox.showwarning("DNI Inválido", "El DNI debe tener exactamente 8 dígitos.")
                return

            if not dni: dni = "00000000"
            conn = sqlite3.connect(db_path); cur = conn.cursor()
            
            # Modificamos la consulta para traer también el 'estado'
            cur.execute("SELECT nombre, estado FROM clientes WHERE dni=?", (dni,))
            res = cur.fetchone()
            
            # VALIDACIÓN DE CLIENTE ACTIVO
            if res:
                nombre_db, estado_db = res
                if estado_db == 0:
                    messagebox.showerror("Acceso Denegado", 
                                        f"El cliente {nombre_db} se encuentra INACTIVO.\n"
                                        "No puede realizar compras hasta que sea habilitado.")
                    conn.close()
                    return # Detenemos el flujo aquí
            
            # Si llega aquí, es porque es activo o es el cliente genérico
            cur.execute("SELECT id, monto FROM tickets WHERE dni_cliente=? AND usado=0", (dni,))
            tickets_disponibles.clear(); tickets_disponibles.extend(cur.fetchall())
            conn.close() 

            cliente_actual["dni"] = dni
            cliente_actual["nombre"] = res[0] if res else ("CLIENTE GENÉRICO" if dni == "00000000" else "NO REGISTRADO")
            
            lbl_step1.configure(text=f"👤 Cliente: {cliente_actual['nombre']} | DNI: {dni}", 
                                text_color="#2E7D32", font=("Outfit", 16, "bold"))
            search_box.pack_forget()
            p_izq.pack(side="left", fill="both", expand=True, padx=(0, 10), pady=10)
            p_der.pack(side="right", fill="both", pady=10)
            p_der.pack_propagate(False)
            render_catalog()
        
    lbl_step1 = ctk.CTkLabel(banner_cli, text="PASO 1: IDENTIFICAR CLIENTE (OBLIGATORIO)", font=("Outfit", 12, "bold"), text_color="#64748B")
    lbl_step1.pack(pady=(15, 5))
    search_box = ctk.CTkFrame(banner_cli, fg_color="transparent")
    search_box.pack(pady=(0, 15))
    ent_dni = ctk.CTkEntry(search_box, placeholder_text="Ingrese DNI...", width=300, height=45, corner_radius=12, fg_color="#F8FAFC", font=("Outfit", 14),validate="key", validatecommand=v_dni)
    ent_dni.pack(side="left", padx=10)
    ctk.CTkButton(search_box, text="Confirmar Cliente", command=confirmar_cliente, fg_color="#84A586", font=("Outfit", 13, "bold"), height=45, corner_radius=12).pack(side="left")

    def render_catalog():
        for w in p_izq.winfo_children(): w.destroy()
        
        # FIX: Eliminamos 'font' del constructor de CTkTabview
        tabs = ctk.CTkTabview(p_izq, segmented_button_selected_color=colores['primario'])
        tabs.pack(fill="both", expand=True, padx=15, pady=10)
        t_db = tabs.add("Catálogo DB"); t_lib = tabs.add("Venta Libre")

        # --- SECCIÓN CATÁLOGO DB ---
        lista_prods = []
        conn = sqlite3.connect(db_path); cur = conn.cursor()
        cur.execute("SELECT nombre FROM productos"); lista_prods = [row[0] for row in cur.fetchall()]; conn.close()

        ctk.CTkLabel(t_db, text="Buscar Producto:", font=("Outfit", 14, "bold")).pack(pady=(10, 5), anchor="w", padx=30)
        ent_prod = CTkAutocompleteEntry(t_db, lista=lista_prods, width=450, height=45, corner_radius=12, placeholder_text="Escriba el nombre...")
        ent_prod.pack(pady=5, padx=30)
        
        ctk.CTkLabel(t_db, text="Cantidad:", font=("Outfit", 14, "bold")).pack(pady=(10, 5), anchor="w", padx=30)
        ent_cant = ctk.CTkEntry(t_db, width=120, height=45, justify="center", font=("Outfit", 16, "bold"), corner_radius=12); ent_cant.insert(0, "1"); ent_cant.pack(pady=5, anchor="w", padx=30)

        var_promo = ctk.BooleanVar(value=False)
        def toggle_promo():
            ent_pre_promo.configure(state="normal" if var_promo.get() else "disabled")
            if not var_promo.get(): ent_pre_promo.delete(0, "end")

        ctk.CTkCheckBox(t_db, text="¿Usar Precio Promocional? (Deshabilitará los cupones)", variable=var_promo, font=("Outfit", 13), command=toggle_promo).pack(pady=15, anchor="w", padx=30)
        ent_pre_promo = ctk.CTkEntry(t_db, width=220, height=45, placeholder_text="Monto Promo S/.", state="disabled", corner_radius=12)
        ent_pre_promo.pack(pady=5, anchor="w", padx=30)

        def add_item_db():
            nombre = ent_prod.get()
            try:
                cantidad = int(ent_cant.get())
                if cantidad < 1: raise ValueError
            except: 
                messagebox.showerror("Error", "Cantidad inválida")
                return
            
            conn = sqlite3.connect(db_path)
            cur = conn.cursor()
                    # 1. Traemos todos los datos necesarios (incluyendo preventa)
            cur.execute("SELECT precio, stock, en_preventa, precio_preventa FROM productos WHERE nombre=?", (nombre,))
            res = cur.fetchone()
            conn.close()

            if res:
                precio_reg, stock, es_preventa, precio_prev = res
                if stock < cantidad: 
                    messagebox.showwarning("Stock Insuficiente", f"Solo hay {stock} unidades.")
                    return
                        
                if var_promo.get():
                    precio_final = float(ent_pre_promo.get())
                    es_en_preventa_para_ticket = "Promo" # <--- CAMBIAR DE "No" A "Promo"
                elif es_preventa == 1:
                    precio_final = precio_prev
                    es_en_preventa_para_ticket = "Sí" # Preventa oficial
                else:
                    precio_final = precio_reg
                    es_en_preventa_para_ticket = "No"

                carrito.append([nombre, cantidad, precio_final, precio_final * cantidad, es_en_preventa_para_ticket, "No"])
                render_cart()
                ent_prod.delete(0, 'end')
                ent_cant.delete(0, 'end')
                ent_cant.insert(0, '1')
            else:
                    messagebox.showerror("Error", "Producto no encontrado")

        ctk.CTkButton(t_db, text="➕ Añadir al Pedido", command=add_item_db, fg_color=colores['primario'], font=("Outfit", 14, "bold"), height=55, corner_radius=15).pack(pady=30, padx=30, fill="x")

        # --- SECCIÓN VENTA LIBRE ---
        ctk.CTkLabel(t_lib, text="Descripción del Servicio:", font=("Outfit", 14, "bold")).pack(pady=(20, 5), anchor="w", padx=30)
        ent_l_nom = ctk.CTkEntry(t_lib, width=450, height=45, corner_radius=12, placeholder_text="Ej: Alquiler Mesa 3 - 2 Horas"); ent_l_nom.pack(padx=30, pady=5)
        ctk.CTkLabel(t_lib, text="Precio S/.:", font=("Outfit", 14, "bold")).pack(pady=(15, 5), anchor="w", padx=30)
        ent_l_pre = ctk.CTkEntry(t_lib, width=180, height=45, corner_radius=12, placeholder_text="0.00"); ent_l_pre.pack(padx=30, pady=5, anchor="w")

        def add_item_manual():
            try:
        # Agregamos el prefijo para que se vea así en el carrito y reporte
                nombre_servicio = f"V. LIBRE / {ent_l_nom.get().strip()}"
                pre = float(ent_l_pre.get())
                
                # Posición 4: Usamos "Manual" como bandera especial
                # Posición 5: "Sí" indica que es venta libre (no resta stock)
                carrito.append([nombre_servicio, 1, pre, pre, "Manual", "Sí"]) 
                render_cart()
                ent_l_nom.delete(0, "end"); ent_l_pre.delete(0, "end")
            except: 
                messagebox.showerror("Error", "Datos inválidos")
        
        ctk.CTkButton(t_lib, text="➕ Añadir como Venta Libre", command=add_item_manual, fg_color="#4E342E", font=("Outfit", 14, "bold"), height=55, corner_radius=15).pack(pady=30, padx=30, fill="x")
        render_cart()

    def render_cart():
        nonlocal descuento_seleccionado, tickets_seleccionados_ids
        for w in p_der.winfo_children(): w.destroy()
        items_permiten_cupon = [i for i in carrito if i[4] != "Promo"]
        
        # 2. Bloqueo de botón: Solo si hay puras promos
        solo_hay_promos = len(carrito) > 0 and len(items_permiten_cupon) == 0
        
        if solo_hay_promos and tickets_seleccionados_ids:
            tickets_seleccionados_ids = []
            descuento_seleccionado = 0.0
            messagebox.showinfo("Tickets Deshabilitados", "Los cupones no son aplicables si el carrito incluye productos con precio promocional manual.")
            
        ctk.CTkLabel(p_der, text="📝 RESUMEN DEL PEDIDO", font=("Outfit", 18, "bold"), text_color=colores['texto_oscuro']).pack(pady=20)
        
        items_frame = ctk.CTkFrame(p_der, fg_color="white", corner_radius=15, border_width=1, border_color="#E2E8F0")
        items_frame.pack(fill="both", expand=True, padx=20, pady=5)

        tree = ttk.Treeview(items_frame, columns=("Item", "Cant", "Total"), show="headings", height=8)
        tree.heading("Item", text="Producto"); tree.column("Item", width=180)
        tree.heading("Cant", text="Cant"); tree.column("Cant", width=50, anchor="center")
        tree.heading("Total", text="S/."); tree.column("Total", width=80, anchor="e")
        tree.pack(fill="both", expand=True, padx=5, pady=5)

        total_bruto = 0.0
        total_aplicable_tk = 0.0 
        for i in carrito:
            tree.insert("", "end", values=(i[0], i[1], f"{i[3]:.2f}"))
            total_bruto += i[3]
            if i[4] == "No": total_aplicable_tk += i[3]

        tickets_card = ctk.CTkFrame(p_der, fg_color="transparent")
        tickets_card.pack(fill="x", padx=20, pady=10)
        ctk.CTkLabel(tickets_card, text="Tickets Disponibles (Máx. 2):", font=("Outfit", 12, "bold"), text_color="#64748B").pack(anchor="w")
        
        lb_tk = ttk.Treeview(tickets_card, columns=("id", "monto"), show="headings", height=3)
        lb_tk.heading("id", text="ID"); lb_tk.column("id", width=50)
        lb_tk.heading("monto", text="Dscto S/."); lb_tk.column("monto", width=100)
        lb_tk.pack(fill="x", pady=5)

        for t in tickets_disponibles:
            tid = lb_tk.insert("", "end", values=(t[0], f"S/ {t[1]:.2f}"))
            if t[0] in tickets_seleccionados_ids: lb_tk.selection_add(tid)

        def aplicar_tk():
            nonlocal descuento_seleccionado, tickets_seleccionados_ids
            sel = lb_tk.selection()
            if len(sel) > 2: messagebox.showwarning("Límite", "Máximo 2 tickets."); return
            tickets_seleccionados_ids = [lb_tk.item(s)['values'][0] for s in sel]
            descuento_seleccionado = sum([float(str(lb_tk.item(s)['values'][1]).replace('S/ ', '')) for s in sel])
            render_cart()

        btn_aplicar = ctk.CTkButton(p_der, text="Aplicar Cupones", command=aplicar_tk, 
                                     state="normal" if not solo_hay_promos else "disabled",
                                     fg_color="#D1E2FF" if not solo_hay_promos else "#E2E8F0",
                                     text_color="#0056D2" if not solo_hay_promos else "#94A3B8")
        btn_aplicar.pack()

        total_final = redondear_centimos(max(total_bruto - descuento_seleccionado, 0))
        f_totales = ctk.CTkFrame(p_der, fg_color="white", corner_radius=15, border_width=1, border_color="#E2E8F0")
        f_totales.pack(fill="x", padx=20, pady=15)

        ctk.CTkLabel(f_totales, text=f"Subtotal: S/ {total_bruto:.2f}", font=("Outfit", 13), text_color="#64748B").pack(anchor="e", padx=20, pady=(10, 0))
        ctk.CTkLabel(f_totales, text=f"Descuento: - S/ {descuento_seleccionado:.2f}", font=("Outfit", 13, "bold"), text_color="#E74C3C").pack(anchor="e", padx=20)
        ctk.CTkLabel(f_totales, text=f"TOTAL: S/ {total_final:.2f}", font=("Outfit", 30, "bold"), text_color=colores['primario']).pack(anchor="e", padx=20, pady=(0, 10))

        def finalizar_transaccion():
            if not carrito: return
            if not messagebox.askyesno("Confirmar", f"¿Cobrar S/ {total_final:.2f}?"): return
            try:
                conn = sqlite3.connect(db_path); cursor = conn.cursor()
                fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                t_str = ",".join(map(str, tickets_seleccionados_ids)) if tickets_seleccionados_ids else None
                
                # 1. Registrar la Venta Madre
                cursor.execute("INSERT INTO ventas (dni_cliente, total, fecha_hora, tickets_usados, sincronizado) VALUES (?,?,?,?,0)", 
                               (cliente_actual["dni"], total_final, fecha, t_str))
                id_v = cursor.lastrowid
                
                for item in carrito:
                    nom, can, p_u, p_t, esp, lib = item
                    if lib == "No":
                        # 2. Obtener ID y Stock actual
                        cursor.execute("SELECT id, stock FROM productos WHERE nombre=?", (nom,))
                        pid, stock_actual = cursor.fetchone()
                        nuevo_stock = stock_actual - can
                        
                        # 3. Registrar Detalle
                        cursor.execute("INSERT INTO detalle_venta (venta_id, producto_id, precio_unitario, cantidad, precio_total) VALUES (?,?,?,?,?)", 
                                       (id_v, pid, p_u, can, p_t))
                        
                        # 4. ACTUALIZACIÓN CRÍTICA: Restar stock local y marcar para sincronizar a la nube
                        cursor.execute("UPDATE productos SET stock=?, sincronizado=0 WHERE id=?", (nuevo_stock, pid))
                    else:
        # VENTA LIBRE: Ahora guardamos el nombre en la nueva columna
                        cursor.execute("""INSERT INTO detalle_venta 
                            (venta_id, producto_id, precio_unitario, cantidad, precio_total, nombre_manual) 
                            VALUES (?, NULL, ?, ?, ?, ?)""", (id_v, p_u, can, p_t, nom))
                
                # 5. Actualizar Tickets usados
                for tid in tickets_seleccionados_ids:
                    cursor.execute("UPDATE tickets SET usado=1, venta_origen_id=?, sincronizado=0 WHERE id=?", (id_v, tid))
                
                # 6. Generar nuevo ticket de fidelidad
                total_fijo_3_porc = 0.0  
                total_variable = 0.0     
                
                for i in carrito:
                    tipo_item = i[4]
                    subtotal_item = i[3]
                    
                    if tipo_item in ["Sí", "Manual"]:
                        total_fijo_3_porc += subtotal_item
                    elif tipo_item == "No":
                        total_variable += subtotal_item

                porc_variable = 0.03 if descuento_seleccionado > 0 else 0.05
                
                monto_tk = redondear_centimos((total_fijo_3_porc * 0.03) + (total_variable * porc_variable))
                
                if monto_tk > 0:
                    cursor.execute("INSERT INTO tickets (dni_cliente, monto, usado, venta_origen_id, fecha_gen, sincronizado) VALUES (?,?,0,?,?,0)", 
                                   (cliente_actual["dni"], monto_tk, id_v, fecha))
                
                conn.commit()
                conn.close()
                
                # 7. Disparar sincronización inmediata a Supabase
                threading.Thread(target=procesar_sincronizacion, daemon=True).start()
                
                messagebox.showinfo("Éxito", f"Venta exitosa. Stock actualizado.\nNuevo Ticket: S/ {monto_tk:.2f}")
                mostrar_ventas(panel_derecho, db_path, colores)
                
            except Exception as e: 
                messagebox.showerror("Error", f"Fallo en la transacción: {e}")

        ctk.CTkButton(p_der, text="✔ FINALIZAR VENTA", height=60, fg_color="#2E7D32", hover_color="#1B5E20", font=("Outfit", 18, "bold"), corner_radius=18, command=finalizar_transaccion).pack(fill="x", padx=20, pady=(0, 20))

    banner_cli.pack(fill="x", padx=20, pady=10)