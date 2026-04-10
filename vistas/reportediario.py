import customtkinter as ctk
from fpdf import FPDF
from datetime import datetime
import sqlite3
import os
import webbrowser
from tkinter import messagebox
import sys

def mostrar_reporte_diario(panel_derecho, db_path, colores):
    for widget in panel_derecho.winfo_children():
        widget.destroy()

    # --- HEADER ---
    header = ctk.CTkFrame(panel_derecho, fg_color="transparent")
    header.pack(fill="x", padx=40, pady=(30, 20))

    ctk.CTkLabel(header, text="Reporte de Ventas Diario", 
                 font=("Outfit", 28, "bold"), text_color=colores['texto_oscuro']).pack(side="left")

    # --- TARJETA CENTRAL (ARMONÍA BENTO) ---
    # Usamos el color de fondo blanco y bordes redondeados para que coincida con el Dashboard
    main_container = ctk.CTkFrame(panel_derecho, fg_color="#FFFFFF", corner_radius=30, border_width=1, border_color=colores['borde'])
    main_container.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.7, relheight=0.6)

    ctk.CTkLabel(main_container, text="📊", font=("Segoe UI", 80)).pack(pady=(60, 10))
    
    ctk.CTkLabel(main_container, text="Generar Resumen del Día", 
                 font=("Outfit", 22, "bold"), text_color=colores['texto_oscuro']).pack()
    
    ctk.CTkLabel(main_container, text="Se generará un archivo PDF con el desglose de ventas,\ncomparativa de precios y cupones aplicados hoy.", 
                 font=("Outfit", 14), text_color="#94A3B8", justify="center").pack(pady=20)

    # Botón de Acción Principal (Estilo Lavanda/Café según tu paleta)
    btn_generar = ctk.CTkButton(main_container, text="🚀 GENERAR Y ABRIR REPORTE", 
                                 width=380, height=60, font=("Outfit", 15, "bold"),
                                 fg_color=colores['primario'], hover_color="#3D2B24", # Café más oscuro para el hover
                                 corner_radius=15,
                                 command=lambda: ejecutar_generacion_pdf(db_path))
    btn_generar.pack(pady=40)

def ejecutar_generacion_pdf(DB_PATH):
        try:
            hoy_f = datetime.now().strftime("%Y-%m-%d")
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            # 1. Consulta con LEFT JOIN
            cursor.execute("""
                SELECT v.id, v.dni_cliente, v.total, v.fecha_hora, v.tickets_usados, c.nombre
                FROM ventas v
                LEFT JOIN clientes c ON v.dni_cliente = c.dni
                WHERE DATE(v.fecha_hora) = ?
            """, (hoy_f,))
            ventas = cursor.fetchall()

            if not ventas:
                messagebox.showinfo("Reporte", "No hay ventas registradas hoy.")
                conn.close()
                return

            # 📁 Configuración de Rutas y Nombres (Respetando el formato solicitado)
            if getattr(sys, 'frozen', False):
                base_path = os.path.dirname(sys.executable)
                ruta_logo = os.path.join(base_path, "assets", "cafe.jpg")
            else:
                base_path = os.path.dirname(os.path.abspath(__file__))
                ruta_logo = os.path.join(base_path, "cafe.jpg")

            # Carpeta Reportes un nivel arriba del código
            carpeta_reportes = os.path.join(os.path.dirname(base_path) if not getattr(sys, 'frozen', False) else base_path, "Reportes")
            os.makedirs(carpeta_reportes, exist_ok=True)

            # Nombre exacto solicitado: reporte_YYYY-MM-DD_HH-MM-SS
            nombre_archivo = f"reporte_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.pdf"
            ruta_pdf = os.path.join(carpeta_reportes, nombre_archivo)

            pdf = FPDF()
            pdf.set_auto_page_break(auto=True, margin=15)
            pdf.add_page()
            
            # --- PDF HEADER (Estilo de la imagen adjunta) ---
            if os.path.exists(ruta_logo):
                pdf.image(ruta_logo, x=160, y=10, w=35)
            
            pdf.set_font("Arial", "B", 20)
            pdf.set_text_color(78, 52, 46) # Café 4 Gatos
            pdf.cell(120, 15, "4 GATOS - REPORTE DIARIO DE VENTAS", ln=1)
            
            pdf.set_font("Arial", "B", 12)
            pdf.set_text_color(100, 100, 100)
            pdf.cell(0, 10, f"FECHA DEL REPORTE: {hoy_f}", ln=1)
            pdf.ln(10)

            total_general_dia = 0

            for venta in ventas:
                venta_id, dni, total_v, fecha, t_usados_str, nombre_c = venta
                
                # Desglose detallado solicitado en la imagen
                cursor.execute("""
                    SELECT 
                        COALESCE(dv.nombre_manual, p.nombre, 'PRODUCTO DESCONOCIDO') as nombre_p,
                        COALESCE(p.precio, dv.precio_unitario) as precio_orig,
                        dv.precio_unitario as precio_u,
                        dv.cantidad,
                        dv.precio_total,
                        p.en_preventa -- Traemos este valor para la etiqueta
                    FROM detalle_venta dv
                    LEFT JOIN productos p ON dv.producto_id = p.id
                    WHERE dv.venta_id = ?
                """, (venta_id,))
                detalles = cursor.fetchall()

                if pdf.get_y() > 230: pdf.add_page()

                pdf.set_font("Arial", "B", 12)
                pdf.set_text_color(0, 0, 0)
                pdf.cell(0, 10, f"VENTA #{venta_id} | FECHA: {fecha}", ln=True)
                
                pdf.set_font("Arial", "", 11)
                nombre_cliente = nombre_c if nombre_c else "Cliente Genérico"
                pdf.cell(0, 8, f"Cliente: {nombre_cliente} ({dni})", ln=True)

                if t_usados_str:
                    ids = [t.strip() for t in t_usados_str.split(',') if t.strip().isdigit()]
                    placeholders = ",".join("?" for _ in ids)
                    cursor.execute(f"SELECT SUM(monto) FROM tickets WHERE id IN ({placeholders})", ids)
                    res_monto = cursor.fetchone()[0]
                    pdf.set_text_color(200, 0, 0) # Rojo para ahorro
                    pdf.cell(0, 8, f"Cupones usados: {len(ids)} (Ahorro: S/ {res_monto if res_monto else 0:.2f})", ln=True)
                    pdf.set_text_color(0, 0, 0)
                else:
                    pdf.cell(0, 8, "Cupones usados: Ninguno", ln=True)

                # Tabla con P. Orig y P. Usado
                pdf.ln(2)
                pdf.set_font("Arial", "B", 10); pdf.set_fill_color(240, 240, 240)
                pdf.cell(75, 8, " Producto", 1, 0, 'L', True)
                pdf.cell(30, 8, " P. Orig", 1, 0, 'C', True)
                pdf.cell(30, 8, " P. Usado", 1, 0, 'C', True)
                pdf.cell(20, 8, " Cant", 1, 0, 'C', True)
                pdf.cell(35, 8, " Subtotal", 1, 1, 'C', True)

                pdf.set_font("Arial", "", 10)
                sub_items_venta = 0
                
                for det in detalles:
                    nombre_prod = det[0]
                    # Si en_preventa es 1, añadimos la etiqueta (PREVENTA)
                    if det[5] == 1:
                        nombre_prod += " (PREVENTA)"
                    # Si el precio unitario es menor al original (y no es preventa), es PROMO
                    elif det[2] < det[1] and det[5] != 1:
                        nombre_prod += " (PROMO)"

                    pdf.cell(75, 8, f" {nombre_prod[:35]}", 1)
                    pdf.cell(30, 8, f"S/ {det[1]:.2f}", 1, 0, 'C')
                    pdf.cell(30, 8, f"S/ {det[2]:.2f}", 1, 0, 'C')
                    pdf.cell(20, 8, str(det[3]), 1, 0, 'C')
                    pdf.cell(35, 8, f"S/ {det[4]:.2f}", 1, 1, 'C')
                    sub_items_venta += det[4]

                pdf.set_font("Arial", "B", 10)
                pdf.cell(155, 8, " Subtotal items", 1, 0, 'R')
                pdf.cell(35, 8, f"S/ {sub_items_venta:.2f}", 1, 1, 'C')

                pdf.set_font("Arial", "B", 11)
                pdf.cell(0, 10, f"TOTAL COBRADO (Con descuentos): S/ {total_v:.2f}", ln=True, align="R")
                pdf.ln(2); pdf.cell(190, 0, "", "T", 1); pdf.ln(5)
                
                total_general_dia += total_v

            # Footer
            pdf.ln(10); pdf.set_font("Arial", "B", 14); pdf.set_fill_color(78, 52, 46); pdf.set_text_color(255)
            pdf.cell(155, 12, " RECAUDACIÓN TOTAL DEL DÍA ", 0, 0, 'R', True)
            pdf.set_fill_color(16, 185, 129); pdf.cell(35, 12, f"S/ {total_general_dia:.2f} ", 0, 1, 'C', True)

            pdf.output(ruta_pdf); conn.close(); webbrowser.open_new(ruta_pdf)
            messagebox.showinfo("Éxito", f"Reporte generado exitosamente.")

        except Exception as e:
            messagebox.showerror("Error", f"Error crítico: {e}")