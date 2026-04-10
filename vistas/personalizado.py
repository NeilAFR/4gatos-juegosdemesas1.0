import customtkinter as ctk
import sqlite3
from tkinter import messagebox
from fpdf import FPDF
from datetime import datetime
import os
import sys
import webbrowser

def mostrar_reporte_personalizado(panel_derecho, db_path, colores):
    for widget in panel_derecho.winfo_children():
        widget.destroy()

    # --- HEADER ---
    header = ctk.CTkFrame(panel_derecho, fg_color="transparent")
    header.pack(fill="x", padx=40, pady=(30, 20))
    ctk.CTkLabel(header, text="Consultas Históricas Detalladas", font=("Outfit", 28, "bold"), 
                 text_color=colores['texto_oscuro']).pack(side="left")

    # --- CONTENEDOR BENTO ---
    container = ctk.CTkFrame(panel_derecho, fg_color="#FFFFFF", corner_radius=30, border_width=1, border_color=colores['borde'])
    container.pack(fill="both", expand=True, padx=40, pady=20)

    center_f = ctk.CTkFrame(container, fg_color="transparent")
    center_f.place(relx=0.5, rely=0.5, anchor="center")

    ctk.CTkLabel(center_f, text="📅 RANGO DE FECHAS", font=("Outfit", 18, "bold"), text_color=colores['texto_oscuro']).pack(pady=(0, 30))
    
    grid_fechas = ctk.CTkFrame(center_f, fg_color="transparent")
    grid_fechas.pack(fill="x")

    def crear_input_fecha(master, label, default):
        f = ctk.CTkFrame(master, fg_color="transparent")
        f.pack(side="left", padx=15)
        ctk.CTkLabel(f, text=label, font=("Outfit", 11, "bold"), text_color="#94A3B8").pack(anchor="w")
        e = ctk.CTkEntry(f, width=180, height=45, corner_radius=12, fg_color="#F8FAFC", placeholder_text="AAAA-MM-DD")
        e.insert(0, default)
        e.pack(pady=5)
        return e

    ent_inicio = crear_input_fecha(grid_fechas, "FECHA INICIAL", "2026-01-01")
    ent_fin = crear_input_fecha(grid_fechas, "FECHA FINAL", datetime.now().strftime("%Y-%m-%d"))

    # --- LÓGICA DE PDF ANALÍTICO ---
    def ejecutar_reporte_pdf(ventas, nombre_reporte):
        try:
            pdf = FPDF()
            pdf.set_auto_page_break(auto=True, margin=15)
            pdf.add_page()

            # Gestión de Rutas Profesional
            if getattr(sys, 'frozen', False):
                base_path = os.path.dirname(sys.executable)
                ruta_logo = os.path.join(base_path, "assets", "cafe.jpg")
            else:
                base_path = os.path.dirname(os.path.abspath(__file__))
                ruta_logo = os.path.join(base_path, "cafe.jpg")

            if os.path.exists(ruta_logo): pdf.image(ruta_logo, x=160, y=10, w=35)

            pdf.set_font("Arial", "B", 20); pdf.set_text_color(78, 52, 46) 
            pdf.cell(120, 15, "4 GATOS - REPORTE ADMINISTRATIVO", ln=1)
            pdf.set_font("Arial", "B", 12); pdf.set_text_color(100, 100, 100)
            pdf.cell(0, 10, f"{nombre_reporte.upper()}", ln=1); pdf.ln(10)

            conn = sqlite3.connect(db_path); cursor = conn.cursor()
            total_recaudado_periodo = 0

            for v in ventas:
                v_id, dni, total_v, fecha, t_usados_str, nom_c = v
                
                cursor.execute("""
                    SELECT 
                        COALESCE(d.nombre_manual, p.nombre, 'PRODUCTO DESCONOCIDO') as nom,
                        COALESCE(p.precio, d.precio_unitario) as p_orig,
                        d.precio_unitario as p_u,
                        d.cantidad, 
                        d.precio_total,
                        p.en_preventa
                    FROM detalle_venta d
                    LEFT JOIN productos p ON d.producto_id = p.id
                    WHERE d.venta_id = ?""", (v_id,))
                detalles = cursor.fetchall()

                if pdf.get_y() > 230: pdf.add_page()

                pdf.set_font("Arial", "B", 11); pdf.set_fill_color(245, 245, 245)
                pdf.cell(0, 8, f" VENTA #{v_id} | FECHA: {fecha}", ln=True, fill=True)
                
                pdf.set_font("Arial", "", 10); pdf.set_text_color(0, 0, 0)
                pdf.cell(0, 7, f" Cliente: {nom_c if nom_c else 'Cliente Genérico'} ({dni})", ln=True)

                if t_usados_str:
                    t_ids = [t.strip() for t in t_usados_str.split(',') if t.strip().isdigit()]
                    placeholders = ",".join("?" for _ in t_ids)
                    cursor.execute(f"SELECT SUM(monto) FROM tickets WHERE id IN ({placeholders})", t_ids)
                    res_monto = cursor.fetchone()[0]
                    pdf.set_text_color(200, 0, 0)
                    pdf.cell(0, 7, f" Cupones usados: {len(t_ids)} (Ahorro: S/ {res_monto if res_monto else 0:.2f})", ln=True)
                    pdf.set_text_color(0, 0, 0)
                else:
                    pdf.cell(0, 7, " Cupones usados: Ninguno", ln=True)

                # Tabla Formato Auditoría
                pdf.ln(1); pdf.set_font("Arial", "B", 9); pdf.set_fill_color(230, 230, 230)
                pdf.cell(75, 7, " Producto", 1, 0, 'L', True)
                pdf.cell(28, 7, " P. Orig", 1, 0, 'C', True)
                pdf.cell(28, 7, " P. Usado", 1, 0, 'C', True)
                pdf.cell(20, 7, " Cant", 1, 0, 'C', True)
                pdf.cell(35, 7, " Subtotal", 1, 1, 'C', True)

                pdf.set_font("Arial", "", 9)
                subtotal_items_venta = 0
                pdf.set_font("Arial", "", 9)
                subtotal_items_venta = 0
                for d in detalles:
                    # d[0]=nombre_manual, d[1]=p_orig, d[2]=p_u, d[3]=cant, d[4]=p_total, d[5]=en_preventa
                    nom_final = d[0]
                    
                    # Lógica de etiquetas
                    if d[5] == 1:
                        nom_final += " (PREVENTA)"
                    elif d[2] < d[1] and d[5] != 1:
                        nom_final += " (PROMO)"

                    # --- DIBUJO DE LA FILA COMPLETA ---
                    # El '0' al final de la celda de nombre indica que NO salte de línea aún
                    pdf.cell(75, 7, f" {nom_final[:38]}", 1, 0, 'L') 
                    pdf.cell(28, 7, f"S/ {d[1]:.2f}", 1, 0, 'C')
                    pdf.cell(28, 7, f"S/ {d[2]:.2f}", 1, 0, 'C')
                    pdf.cell(20, 7, str(d[3]), 1, 0, 'C')
                    # El '1' aquí indica que esta es la última celda y ahora sí salte de línea
                    pdf.cell(35, 7, f"S/ {d[4]:.2f}", 1, 1, 'C') 
                    
                    subtotal_items_venta += d[4]
                pdf.set_font("Arial", "B", 9); pdf.cell(151, 7, " Subtotal items", 1, 0, 'R')
                pdf.cell(35, 7, f"S/ {subtotal_items_venta:.2f}", 1, 1, 'C')
                
                pdf.set_font("Arial", "B", 10)
                pdf.cell(0, 6, f" TOTAL COBRADO (Con descuentos): S/ {total_v:.2f}", ln=True, align="R")
                pdf.ln(4); pdf.cell(190, 0, "", border="T", ln=True); pdf.ln(4)
                
                total_recaudado_periodo += total_v

            pdf.ln(10); pdf.set_font("Arial", "B", 14); pdf.set_fill_color(78, 52, 46); pdf.set_text_color(255, 255, 255)
            pdf.cell(151, 12, f" TOTAL RECAUDADO EN EL PERIODO ", 0, 0, "R", True)
            pdf.set_fill_color(129, 212, 250); pdf.set_text_color(0, 0, 0)
            pdf.cell(35, 12, f"S/ {total_recaudado_periodo:.2f} ", 0, 1, "C", True)

            carpeta_out = os.path.join(os.path.dirname(os.path.dirname(base_path)) if not getattr(sys, 'frozen', False) else os.path.dirname(sys.executable), "Reportes")
            os.makedirs(carpeta_out, exist_ok=True)
            nombre_f = f"historico_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.pdf"
            ruta_pdf = os.path.join(carpeta_out, nombre_f)
            
            pdf.output(ruta_pdf); conn.close(); webbrowser.open_new(ruta_pdf)
            messagebox.showinfo("Reporte Generado", f"Archivo: {nombre_f}")
        except Exception as e:
            messagebox.showerror("Error", f"Fallo al generar reporte histórico: {e}")

    def validar_y_generar(tipo):
        pwd = ctk.CTkInputDialog(text="Seguridad Admin: Ingrese clave 'Torahiko':", title="Validación").get_input()
        if pwd != "Torahiko":
            messagebox.showerror("Error", "Acceso denegado"); return

        conn = sqlite3.connect(db_path); cur = conn.cursor()
        if tipo == "rango":
            ini, fin = ent_inicio.get(), ent_fin.get()
            try:
                datetime.strptime(ini, "%Y-%m-%d"); datetime.strptime(fin, "%Y-%m-%d")
                cur.execute("""
                    SELECT v.id, v.dni_cliente, v.total, v.fecha_hora, v.tickets_usados, c.nombre
                    FROM ventas v LEFT JOIN clientes c ON v.dni_cliente = c.dni
                    WHERE DATE(v.fecha_hora) BETWEEN ? AND ?""", (ini, fin))
                titulo = f"Reporte del {ini} al {fin}"
            except: messagebox.showerror("Error", "Formato fecha: YYYY-MM-DD"); return
        else:
            cur.execute("""
                SELECT v.id, v.dni_cliente, v.total, v.fecha_hora, v.tickets_usados, c.nombre
                FROM ventas v LEFT JOIN clientes c ON v.dni_cliente = c.dni""")
            titulo = "Reporte Histórico Total"

        ventas = cur.fetchall(); conn.close()
        if not ventas: messagebox.showinfo("Info", "No hay ventas en este periodo.")
        else: ejecutar_reporte_pdf(ventas, titulo)

    # Botones de Acción
    ctk.CTkButton(center_f, text="GENERAR REPORTE POR RANGO", fg_color=colores['primario'], 
                  font=("Outfit", 14, "bold"), height=55, width=400, corner_radius=15, hover_color="#3D2B24",
                  command=lambda: validar_y_generar("rango")).pack(pady=(0, 15))

    ctk.CTkButton(center_f, text="EXPORTAR TODA LA HISTORIA", fg_color="#F1F5F9", 
                  text_color="#64748B", font=("Outfit", 13, "bold"), height=50, width=400, corner_radius=15, hover_color="#FFEDD5",
                  command=lambda: validar_y_generar("total")).pack()