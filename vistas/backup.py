import customtkinter as ctk
import shutil
from tkinter import messagebox
import os
import sys
import datetime

def mostrar_seccion_backup(panel_derecho, db_path, colores):
    for widget in panel_derecho.winfo_children():
        widget.destroy()

    # --- HEADER ---
    header = ctk.CTkFrame(panel_derecho, fg_color="transparent")
    header.pack(fill="x", padx=40, pady=(30, 20))
    ctk.CTkLabel(header, text="Seguridad de Datos", font=("Outfit", 28, "bold"), 
                 text_color=colores['texto_oscuro']).pack(side="left")

    # --- TARJETA BENTO CENTRAL ---
    container = ctk.CTkFrame(panel_derecho, fg_color="#FFFFFF", corner_radius=30, 
                             border_width=1, border_color=colores['borde'])
    container.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.7, relheight=0.6)

    # Icono de seguridad grande
    ctk.CTkLabel(container, text="🛡️", font=("Segoe UI", 100)).pack(pady=(60, 20))
    
    ctk.CTkLabel(container, text="RESPALDO DE BASE DE DATOS", 
                 font=("Outfit", 22, "bold"), text_color=colores['texto_oscuro']).pack()
    
    ctk.CTkLabel(container, text="Esta acción creará una copia exacta de toda su información local\nen la carpeta 'Backup'. Recomendado al finalizar el día.", 
                 font=("Outfit", 14), text_color="#94A3B8", justify="center").pack(pady=20)

    def ejecutar_proceso():
        # Validación de Seguridad Admin mantenida
        pwd = ctk.CTkInputDialog(text="Seguridad Admin: Ingrese clave 'Torahiko':", title="Validación").get_input()
        if pwd != "Torahiko":
            messagebox.showerror("Error", "Acceso denegado")
            return

        try:
            # 📁 Determinar ruta base profesional
            if getattr(sys, 'frozen', False):
                base_path = os.path.dirname(sys.executable)
            else:
                # Estamos en 'vistas/', retrocedemos un nivel para la raíz del proyecto
                base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

            # Crear carpeta Backup en la raíz
            backup_folder = os.path.join(base_path, "Backup")
            os.makedirs(backup_folder, exist_ok=True)

            # Formato de nombre solicitado: backup_YYYY-MM-DD_HH-MM-SS.db
            fecha_str = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            ruta_backup = os.path.join(backup_folder, f"backup_{fecha_str}.db")

            # Copia física del archivo SQLite (Lógica de negocio intacta)
            shutil.copy2(db_path, ruta_backup)
            messagebox.showinfo("Éxito", f"Respaldo generado correctamente en:\n{ruta_backup}")

        except Exception as e:
            messagebox.showerror("Error", f"Fallo técnico al respaldar: {e}")

    # Botón de Acción Principal (Skin Lavanda)
    ctk.CTkButton(container, text="🚀 INICIAR COPIA DE SEGURIDAD", 
                  width=380, height=60, font=("Outfit", 15, "bold"),
                  fg_color=colores['primario'], hover_color="#3D2B24", # Café oscuro
                  corner_radius=15,
                  command=ejecutar_proceso).pack(pady=40)