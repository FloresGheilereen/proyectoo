import tkinter as tk
from tkinter import messagebox, simpledialog
from tkinter import ttk
import tkinter.font as tkfont
import os
import sqlite3
import hashlib
from datetime import datetime, timedelta
from collections import Counter

# --- Configuración de Base de Datos ---
BASE = os.path.dirname(__file__)
DB_PATH = os.path.join(BASE, "readhub.db")
DATE_FORMAT_DISPLAY = "%Y-%m-%d %H:%M"

# ----------------- Funciones de Base de Datos -----------------
def get_conn():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS usuarios (
        usuario TEXT PRIMARY KEY,
        nombre TEXT NOT NULL,
        hash TEXT NOT NULL
    )""")
    c.execute("""
    CREATE TABLE IF NOT EXISTS reservas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario TEXT NOT NULL,
        lugar TEXT NOT NULL,
        inicio TEXT NOT NULL,
        duracion INTEGER NOT NULL,
        FOREIGN KEY(usuario) REFERENCES usuarios(usuario)
    )""")
    c.execute("""
    CREATE TABLE IF NOT EXISTS eventos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        titulo TEXT NOT NULL,
        descripcion TEXT,
        inicio TEXT NOT NULL
    )""")
    c.execute("""
    CREATE TABLE IF NOT EXISTS historial_reservas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario TEXT NOT NULL,
        lugar TEXT NOT NULL,
        inicio TEXT NOT NULL,
        fin TEXT NOT NULL,
        duracion INTEGER NOT NULL,
        fecha_completado TEXT NOT NULL,
        FOREIGN KEY(usuario) REFERENCES usuarios(usuario)
    )""")
    conn.commit()
    conn.close()

def obtener_usuarios():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT usuario, nombre, hash FROM usuarios")
    filas = c.fetchall()
    conn.close()
    return {u: {"nombre": n, "hash": h} for u, n, h in filas}

def guardar_usuario(usuario, nombre, hash_val):
    conn = get_conn()
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO usuarios (usuario, nombre, hash) VALUES (?, ?, ?)",
              (usuario, nombre, hash_val))
    conn.commit()
    conn.close()

def actualizar_usuario(usuario, nombre=None, hash_val=None):
    conn = get_conn()
    c = conn.cursor()
    if nombre and hash_val:
        c.execute("UPDATE usuarios SET nombre = ?, hash = ? WHERE usuario = ?",
                  (nombre, hash_val, usuario))
    elif nombre:
        c.execute("UPDATE usuarios SET nombre = ? WHERE usuario = ?",
                  (nombre, usuario))
    elif hash_val:
        c.execute("UPDATE usuarios SET hash = ? WHERE usuario = ?",
                  (hash_val, usuario))
    conn.commit()
    conn.close()

def obtener_reservas():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT id, usuario, lugar, inicio, duracion FROM reservas")
    filas = c.fetchall()
    conn.close()
    return [{"id": fid, "usuario": u, "lugar": l, "inicio": i, "duracion": d} for fid, u, l, i, d in filas]

def agregar_reserva(usuario, lugar, inicio_iso, duracion):
    conn = get_conn()
    c = conn.cursor()
    c.execute("INSERT INTO reservas (usuario, lugar, inicio, duracion) VALUES (?, ?, ?, ?)",
              (usuario, lugar, inicio_iso, int(duracion)))
    conn.commit()
    conn.close()

def eliminar_reserva_por_id(res_id):
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM reservas WHERE id = ?", (res_id,))
    conn.commit()
    conn.close()

def agregar_al_historial(usuario, lugar, inicio, fin, duracion):
    conn = get_conn()
    c = conn.cursor()
    fecha_completado = datetime.now().isoformat()
    c.execute("INSERT INTO historial_reservas (usuario, lugar, inicio, fin, duracion, fecha_completado) VALUES (?, ?, ?, ?, ?, ?)",
              (usuario, lugar, inicio, fin, duracion, fecha_completado))
    conn.commit()
    conn.close()

def obtener_historial_usuario(usuario):
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        SELECT lugar, inicio, fin, duracion, fecha_completado 
        FROM historial_reservas 
        WHERE usuario = ? 
        ORDER BY fecha_completado DESC
        LIMIT 50
    """, (usuario,))
    filas = c.fetchall()
    conn.close()
    return [{"lugar": l, "inicio": i, "fin": f, "duracion": d, "fecha_completado": fc} for l, i, f, d, fc in filas]

def actualizar_duracion_por_id(res_id, nueva_duracion):
    conn = get_conn()
    c = conn.cursor()
    c.execute("UPDATE reservas SET duracion = ? WHERE id = ?", (int(nueva_duracion), res_id))
    conn.commit()
    conn.close()

def obtener_eventos():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT id, titulo, descripcion, inicio FROM eventos ORDER BY inicio")
    filas = c.fetchall()
    conn.close()
    return [{"id": fid, "titulo": t, "descripcion": d, "inicio": i} for fid, t, d, i in filas]

def agregar_evento(titulo, descripcion, inicio_iso):
    conn = get_conn()
    c = conn.cursor()
    c.execute("INSERT INTO eventos (titulo, descripcion, inicio) VALUES (?, ?, ?)",
              (titulo, descripcion, inicio_iso))
    conn.commit()
    conn.close()

def eliminar_evento_por_id(evento_id):
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM eventos WHERE id = ?", (evento_id,))
    conn.commit()
    conn.close()

def limpiar_reservas_expiradas_lista(reservas):
    ahora = datetime.now()
    vigentes = []
    cambiaron = False
    for r in reservas:
        try:
            inicio = datetime.fromisoformat(r.get("inicio"))
            duracion = int(r.get("duracion", 0))
            fin = inicio + timedelta(minutes=duracion)
            if fin > ahora:
                vigentes.append(r)
            else:
                agregar_al_historial(r["usuario"], r["lugar"], r["inicio"], fin.isoformat(), duracion)
                eliminar_reserva_por_id(r["id"])
                cambiaron = True
        except Exception:
            try:
                inicio = datetime.strptime(r.get("inicio"), DATE_FORMAT_DISPLAY)
                duracion = int(r.get("duracion", 0))
                fin = inicio + timedelta(minutes=duracion)
                if fin > ahora:
                    vigentes.append(r)
                else:
                    agregar_al_historial(r["usuario"], r["lugar"], r["inicio"], fin.isoformat(), duracion)
                    eliminar_reserva_por_id(r["id"])
                    cambiaron = True
            except Exception:
                if str(r.get("duracion", "")).strip() in ("", "0"):
                    try:
                        eliminar_reserva_por_id(r["id"])
                    except Exception:
                        pass
                    cambiaron = True
                else:
                    vigentes.append(r)
    return vigentes, cambiaron

def hash_contrasena(p):
    return hashlib.sha256(p.encode("utf-8")).hexdigest()

# ----------------- Clase para Fondo con Degradado -----------------
class GradientFrame(tk.Canvas):
    def __init__(self, parent, color1="#2C3E50", color2="#3498DB", **kwargs):
        tk.Canvas.__init__(self, parent, **kwargs)
        self.color1 = color1
        self.color2 = color2
        self.bind("<Configure>", self._draw_gradient)

    def _draw_gradient(self, event=None):
        self.delete("gradient")
        width = self.winfo_width()
        height = self.winfo_height()
        r1, g1, b1 = self._hex_to_rgb(self.color1)
        r2, g2, b2 = self._hex_to_rgb(self.color2)
        for y in range(height):
            ratio = y / height
            r = int(r1 + (r2 - r1) * ratio)
            g = int(g1 + (g2 - g1) * ratio)
            b = int(b1 + (b2 - b1) * ratio)
            color = f"#{r:02x}{g:02x}{b:02x}"
            self.create_line(0, y, width, y, tags=("gradient",), fill=color)
        self.lower("gradient")

    def _hex_to_rgb(self, hex_color):
        hex_color = hex_color.lstrip('#')
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

# ----------------- Diálogo de Mensaje Personalizado -----------------
class DialogoMensaje(tk.Toplevel):
    def __init__(self, parent, title, message, msg_type="info", app_parent=None):
        super().__init__(parent)
        self.transient(parent)
        self.title(f"BIBLIOTECA CBTIS03 - {title}")
        
        if app_parent:
            self.fuente_titulo = app_parent.fuente_titulo
            self.fuente_normal = app_parent.fuente_normal
            self.fuente_boton = app_parent.fuente_boton
            self.color_card = app_parent.COLOR_CARD
            if msg_type == "exito":
                color_accent = app_parent.COLOR_EXITO
                icon_text = "✅"
            elif msg_type == "error":
                color_accent = app_parent.COLOR_TERCIARIO
                icon_text = "❌"
            elif msg_type == "aviso":
                color_accent = app_parent.COLOR_AVISO
                icon_text = "⚠️"
            else: # "info"
                color_accent = app_parent.COLOR_SECUNDARIO
                icon_text = "ℹ️"
        else:
            self.fuente_titulo = tkfont.Font(family="Arial", size=16, weight="bold")
            self.fuente_normal = tkfont.Font(family="Arial", size=11)
            self.fuente_boton = tkfont.Font(family="Arial", size=10, weight="bold")
            self.color_card = "#FFFFFF"
            color_accent = "#3498DB"
            icon_text = "ℹ️"

        self.geometry("450x350")
        self.resizable(False, False)
        self.configure(bg=self.color_card)
        self.protocol("WM_DELETE_WINDOW", self._cerrar_dialogo)
        self._crear_widgets(title, message, icon_text, color_accent)
        
        self.update_idletasks()
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
            self.geometry(f'+{x}+{y}')
        except Exception:
            pass
            
        self.grab_set()
        self.focus_set()
        self.wait_window(self)

    def _crear_widgets(self, title, message, icon_text, color_accent):
        header_frame = tk.Frame(self, bg=color_accent, height=70)
        header_frame.pack(fill="x")
        icon_label = tk.Label(header_frame, text=icon_text, font=("Segoe UI Emoji", 28), 
                              bg=color_accent, fg="white")
        icon_label.pack(pady=15)
        main_frame = tk.Frame(self, bg=self.cget('bg'), padx=25, pady=20)
        main_frame.pack(fill="both", expand=True)
        lbl_title = tk.Label(main_frame, text=title.upper(), font=self.fuente_titulo, 
                             bg=self.cget('bg'), fg=color_accent, anchor="center")
        lbl_title.pack(fill="x", pady=(0, 10))
        lbl_message = tk.Label(main_frame, text=message, font=self.fuente_normal, 
                               bg=self.cget('bg'), fg="#333", anchor="center", 
                               justify="center", wraplength=400)
        lbl_message.pack(fill="x", expand=True, pady=5)
        btn_frame = tk.Frame(main_frame, bg=self.cget('bg'))
        btn_frame.pack(fill="x", pady=(20, 0))
        btn_ok = tk.Button(btn_frame, text="ENTENDIDO", command=self._cerrar_dialogo, 
                           bg=color_accent, fg="white", font=self.fuente_boton, 
                           bd=0, padx=20, pady=10, relief="flat")
        btn_ok.pack(anchor="center")
        btn_ok.focus_set()
        self.bind("<Return>", lambda e: self._cerrar_dialogo())
        self.bind("<Escape>", lambda e: self._cerrar_dialogo())

    def _cerrar_dialogo(self):
        self.destroy()

# ----------------- Diálogo de Registro -----------------
class DialogoRegistro(tk.Toplevel):
    def __init__(self, parent, app_parent):
        super().__init__(parent)
        self.transient(parent)
        self.title("Nuevo Registro - BIBLIOTECA CBTIS03")
        self.app_parent = app_parent
        self.resultado = None
        self.parent = parent
        
        self.fuente_titulo = app_parent.fuente_titulo
        self.fuente_normal = app_parent.fuente_normal
        self.fuente_boton = app_parent.fuente_boton
        self.color_primario = app_parent.COLOR_PRIMARIO
        self.color_exito = app_parent.COLOR_EXITO
        self.color_terciario = app_parent.COLOR_TERCIARIO
        self.color_fondo = app_parent.COLOR_FONDO
        self.color_card = app_parent.COLOR_CARD
        self.color_texto = app_parent.COLOR_TEXTO

        self.geometry("550x550")
        self.resizable(False, False)
        self.configure(bg=self.color_fondo)
        self.protocol("WM_DELETE_WINDOW", self.cancelar)
        self._crear_widgets()
        self.update_idletasks()
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
            self.geometry(f'+{x}+{y}')
        except Exception:
            pass
        self.grab_set()
        self.focus_set()
        self.wait_window(self)

    def _crear_widgets(self):
        header_frame = tk.Frame(self, bg=self.color_primario, height=70)
        header_frame.pack(fill="x")
        tk.Label(header_frame, text="NUEVO REGISTRO", 
                 font=self.fuente_titulo, bg=self.color_primario, 
                 fg="white", pady=15).pack(expand=True)
        main_frame = tk.Frame(self, bg=self.color_card, padx=30, pady=30)
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        main_frame.columnconfigure(1, weight=1)
        tk.Label(main_frame, text="Usuario:", font=self.fuente_normal, 
                 bg=self.color_card, fg=self.color_texto).grid(row=0, column=0, sticky="w", pady=5, padx=(0, 10))
        self.usuario_entry = ttk.Entry(main_frame, font=self.fuente_normal, width=40)
        self.usuario_entry.grid(row=0, column=1, sticky="ew", pady=5)
        tk.Label(main_frame, text="No debe contener espacios.", font=("Segoe UI", 9), 
                 bg=self.color_card, fg=self.app_parent.COLOR_TEXTO_CLARO).grid(row=1, column=1, sticky="w", pady=(0, 10))
        tk.Label(main_frame, text="Nombre:", font=self.fuente_normal, 
                 bg=self.color_card, fg=self.color_texto).grid(row=2, column=0, sticky="w", pady=5, padx=(0, 10))
        self.nombre_entry = ttk.Entry(main_frame, font=self.fuente_normal, width=40)
        self.nombre_entry.grid(row=2, column=1, sticky="ew", pady=5)
        tk.Label(main_frame, text="Contraseña:", font=self.fuente_normal, 
                 bg=self.color_card, fg=self.color_texto).grid(row=3, column=0, sticky="w", pady=10, padx=(0, 10))
        self.pass1_entry = ttk.Entry(main_frame, font=self.fuente_normal, width=40, show="*")
        self.pass1_entry.grid(row=3, column=1, sticky="ew", pady=10)
        tk.Label(main_frame, text="Confirmar:", font=self.fuente_normal, 
                 bg=self.color_card, fg=self.color_texto).grid(row=4, column=0, sticky="w", pady=5, padx=(0, 10))
        self.pass2_entry = ttk.Entry(main_frame, font=self.fuente_normal, width=40, show="*")
        self.pass2_entry.grid(row=4, column=1, sticky="ew", pady=5)
        btn_frame = tk.Frame(main_frame, bg=self.color_card)
        btn_frame.grid(row=5, column=0, columnspan=2, sticky="e", pady=(30, 0))
        tk.Button(btn_frame, text="Registrar", 
                  font=self.fuente_boton, bg=self.color_exito, fg="white", 
                  relief="flat", padx=15, pady=8,
                  command=self.aplicar).pack(side="left", padx=(0, 10))
        tk.Button(btn_frame, text="Cancelar", 
                  font=self.fuente_boton, bg=self.color_terciario, fg="white", 
                  relief="flat", padx=15, pady=8,
                  command=self.cancelar).pack(side="left")

    def _cerrar_y_mostrar_padre(self):
        self.destroy()

    def aplicar(self):
        u = self.usuario_entry.get().strip()
        nombre = self.nombre_entry.get().strip()
        pass1 = self.pass1_entry.get()
        pass2 = self.pass2_entry.get()
        if not u:
            self.app_parent.mostrar_mensaje("Error", "El campo 'Usuario' es obligatorio.", msg_type="error", parent=self)
            return
        if " " in u:
            self.app_parent.mostrar_mensaje("Error", "El nombre de usuario no puede contener espacios.", msg_type="error", parent=self)
            return
        if not nombre:
            self.app_parent.mostrar_mensaje("Error", "El campo 'Nombre' es obligatorio.", msg_type="error", parent=self)
            return
        if not pass1:
            self.app_parent.mostrar_mensaje("Error", "El campo 'Contraseña' es obligatorio.", msg_type="error", parent=self)
            return
        if pass1 != pass2:
            self.app_parent.mostrar_mensaje("Error", "Las contraseñas no coinciden.", msg_type="error", parent=self)
            return
        self.resultado = (u, nombre, pass1)
        self._cerrar_y_mostrar_padre()

    def cancelar(self):
        self.resultado = None
        self._cerrar_y_mostrar_padre()

# ----------------- Diálogo de Agregar Evento -----------------
class DialogoAgregarEvento(tk.Toplevel):
    def __init__(self, parent, app_parent):
        super().__init__(parent)
        self.transient(parent)
        self.title("Nuevo Evento - BIBLIOTECA CBTIS03")
        self.app_parent = app_parent
        self.resultado = None
        self.parent = parent
        
        self.fuente_titulo = app_parent.fuente_titulo
        self.fuente_normal = app_parent.fuente_normal
        self.fuente_boton = app_parent.fuente_boton
        self.color_primario = app_parent.COLOR_PRIMARIO
        self.color_exito = app_parent.COLOR_EXITO
        self.color_terciario = app_parent.COLOR_TERCIARIO
        self.color_fondo = app_parent.COLOR_FONDO
        self.color_card = app_parent.COLOR_CARD
        self.color_texto = app_parent.COLOR_TEXTO

        self.geometry("550x500")
        self.resizable(False, False)
        self.configure(bg=self.color_fondo)
        self.protocol("WM_DELETE_WINDOW", self.cancelar)
        self._crear_widgets()
        self.update_idletasks()
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
            self.geometry(f'+{x}+{y}')
        except Exception:
            pass
        self.grab_set()
        self.focus_set()
        self.wait_window(self)

    def _crear_widgets(self):
        header_frame = tk.Frame(self, bg=self.color_primario, height=70)
        header_frame.pack(fill="x")
        tk.Label(header_frame, text="AGREGAR EVENTO", 
                 font=self.fuente_titulo, bg=self.color_primario, 
                 fg="white", pady=15).pack(expand=True)
        main_frame = tk.Frame(self, bg=self.color_card, padx=30, pady=30)
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        main_frame.columnconfigure(1, weight=1)
        tk.Label(main_frame, text="Título:", font=self.fuente_normal, 
                 bg=self.color_card, fg=self.color_texto).grid(row=0, column=0, sticky="w", pady=5, padx=(0, 10))
        self.titulo_entry = ttk.Entry(main_frame, font=self.fuente_normal, width=40)
        self.titulo_entry.grid(row=0, column=1, sticky="ew", pady=5)
        tk.Label(main_frame, text="Descripción:", font=self.fuente_normal, 
                 bg=self.color_card, fg=self.color_texto).grid(row=1, column=0, sticky="nw", pady=(10, 5), padx=(0, 10))
        desc_frame = tk.Frame(main_frame, bd=1, relief="solid")
        desc_frame.grid(row=1, column=1, sticky="nsew", pady=5)
        main_frame.rowconfigure(1, weight=1)
        desc_scroll = ttk.Scrollbar(desc_frame)
        desc_scroll.pack(side="right", fill="y")
        self.desc_text = tk.Text(desc_frame, font=self.fuente_normal, height=8, width=40, 
                                 yscrollcommand=desc_scroll.set, wrap="word",
                                 bd=0, highlightthickness=0)
        self.desc_text.pack(side="left", fill="both", expand=True)
        desc_scroll.config(command=self.desc_text.yview)
        tk.Label(main_frame, text="Fecha (YYYY-MM-DD HH:MM):", font=self.fuente_normal, 
                 bg=self.color_card, fg=self.color_texto).grid(row=2, column=0, sticky="w", pady=(10, 5), padx=(0, 10))
        self.fecha_entry = ttk.Entry(main_frame, font=self.fuente_normal, width=40)
        self.fecha_entry.grid(row=2, column=1, sticky="ew", pady=5)
        btn_frame = tk.Frame(main_frame, bg=self.color_card)
        btn_frame.grid(row=3, column=0, columnspan=2, sticky="e", pady=(20, 0))
        tk.Button(btn_frame, text="Guardar Evento", 
                  font=self.fuente_boton, bg=self.color_exito, fg="white", 
                  relief="flat", padx=15, pady=8,
                  command=self.aplicar).pack(side="left", padx=(0, 10))
        tk.Button(btn_frame, text="Cancelar", 
                  font=self.fuente_boton, bg=self.color_terciario, fg="white", 
                  relief="flat", padx=15, pady=8,
                  command=self.cancelar).pack(side="left")

    def _cerrar_y_mostrar_padre(self):
        self.destroy()

    def aplicar(self):
        titulo = self.titulo_entry.get().strip()
        descripcion = self.desc_text.get("1.0", "end-1c").strip()
        fecha_str = self.fecha_entry.get().strip()
        if not titulo:
            self.app_parent.mostrar_mensaje("Error", "El título es obligatorio.", msg_type="error", parent=self)
            return
        if not fecha_str:
            self.app_parent.mostrar_mensaje("Error", "La fecha es obligatoria.", msg_type="error", parent=self)
            return
        try:
            inicio_dt = datetime.strptime(fecha_str, "%Y-%m-%d %H:%M")
            self.resultado = (titulo, descripcion, inicio_dt.isoformat())
            self._cerrar_y_mostrar_padre()
        except ValueError:
            self.app_parent.mostrar_mensaje("Error de Formato", 
                                            "Formato de fecha inválido. Usa: YYYY-MM-DD HH:MM", 
                                            msg_type="error", parent=self)
            return

    def cancelar(self):
        self.resultado = None
        self._cerrar_y_mostrar_padre()


# ----------------- Diálogo de Reserva MEJORADO -----------------
class DialogoReservar(tk.Toplevel):
    def __init__(self, parent, disponibles, duracion_max, fuente_titulo, fuente_normal, fuente_boton, app_parent, lugar_preseleccionado=None):
        super().__init__(parent)
        self.transient(parent)
        self.title("Reservar Lugar - BIBLIOTECA CBTIS03")
        self.parent = parent
        self.resultado = None
        self.disponibles = disponibles
        self.duracion_max = duracion_max
        self.fuente_titulo = fuente_titulo
        self.fuente_normal = fuente_normal
        self.fuente_boton = fuente_boton
        self.app_parent = app_parent
        
        self.protocol("WM_DELETE_WINDOW", self.cancelar)
        self.resizable(False, False)
        self.geometry("800x450") 
        self.configure(bg='#ECF0F1')
        self.update_idletasks()
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
            self.geometry(f'+{x}+{y}')
        except Exception:
            pass
        self.grab_set()
        self.lugar_preseleccionado = lugar_preseleccionado
        self._crear_widgets_horizontal()
        self.wait_window(self)

    def _crear_widgets_horizontal(self):
        main_frame = tk.Frame(self, bg='#ECF0F1')
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        header_frame = tk.Frame(main_frame, bg='#2C3E50')
        header_frame.pack(fill="x", side="top", pady=(0, 15)) 
        tk.Label(header_frame, text="NUEVA RESERVA", 
                 font=self.fuente_titulo, bg='#2C3E50', 
                 fg="white", pady=15).pack(expand=True)

        btn_frame = tk.Frame(main_frame, bg='#ECF0F1')
        btn_frame.pack(fill="x", side="bottom", pady=(15, 0))
        
        tk.Button(btn_frame, text="🚀 RESERVAR AHORA", 
                  font=self.fuente_boton, bg='#27AE60', fg="white", relief="flat",
                  padx=20, pady=12,
                  command=self.aplicar).pack(side="left", padx=(10, 10))
                  
        tk.Button(btn_frame, text="❌ CANCELAR", 
                  font=self.fuente_boton, bg='#E74C3C', fg="white", relief="flat",
                  padx=20, pady=12,
                  command=self.cancelar).pack(side="right", padx=(10, 10))

        tk.Label(main_frame, text=f"💡 Máximo permitido: {self.duracion_max} minutos", 
                 font=("Segoe UI", 9), bg='#ECF0F1',
                 fg='#7F8C8D').pack(side="bottom", pady=(5, 0))

        content_frame = tk.Frame(main_frame, bg='#FFFFFF', relief="solid", bd=1)
        content_frame.pack(fill="both", expand=True, padx=10, pady=0)
        content_frame.grid_columnconfigure(0, weight=1, uniform="group1")
        content_frame.grid_columnconfigure(1, weight=1, uniform="group1")
        content_frame.grid_rowconfigure(0, weight=1)

        left_frame = tk.Frame(content_frame, bg='#FFFFFF', padx=20, pady=20)
        left_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        tk.Label(left_frame, text="1. SELECCIONA EL LUGAR:", 
                 font=self.fuente_boton, bg='#FFFFFF',
                 fg='#2C3E50', anchor="w").pack(anchor="w", pady=(0, 15))
        self.lugar_var = tk.StringVar()
        if self.lugar_preseleccionado and self.lugar_preseleccionado in self.disponibles:
            self.lugar_var.set(self.lugar_preseleccionado)
        else:
            self.lugar_var.set(self.disponibles[0] if self.disponibles else "")
        botones_lugar_frame = tk.Frame(left_frame, bg='#FFFFFF')
        botones_lugar_frame.pack(fill="x", expand=True)
        self.botones_lugares = []
        max_cols = 2
        for i, lugar in enumerate(self.disponibles):
            btn = tk.Button(botones_lugar_frame, text=lugar.upper(), 
                            font=self.fuente_normal, 
                            bg='#F8F9FA', fg='#2C3E50', relief="solid", bd=1,
                            padx=20, pady=15, width=10,
                            command=lambda l=lugar: self.seleccionar_lugar(l))
            btn.grid(row=i//max_cols, column=i%max_cols, padx=5, pady=5, sticky="ew")
            self.botones_lugares.append(btn)
            if lugar == self.lugar_var.get():
                btn.configure(bg='#3498DB', fg="white")
        for i in range(max_cols):
            botones_lugar_frame.columnconfigure(i, weight=1)
        right_frame = tk.Frame(content_frame, bg='#FFFFFF', padx=20, pady=20)
        right_frame.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        tk.Label(right_frame, text="2. SELECCIONA LA DURACIÓN:", 
                 font=self.fuente_boton, bg='#FFFFFF',
                 fg='#2C3E50', anchor="w").pack(anchor="w", pady=(0, 10))
        self.tiempo_display = tk.Label(right_frame, text="60 MINUTOS", 
                                      font=("Segoe UI", 24, "bold"), 
                                      bg='#FFFFFF',
                                      fg='#3498DB')
        self.tiempo_display.pack(anchor="center", pady=(0, 15))
        slider_frame = tk.Frame(right_frame, bg='#FFFFFF')
        slider_frame.pack(fill="x", pady=(0, 10))
        self.duracion_var = tk.IntVar(value=60)
        labels_frame = tk.Frame(slider_frame, bg='#FFFFFF')
        labels_frame.pack(fill="x")
        tk.Label(labels_frame, text="15 min", font=self.fuente_normal, 
                 bg='#FFFFFF', fg='#7F8C8D').pack(side="left")
        tk.Label(labels_frame, text="2 horas", font=self.fuente_normal, 
                 bg='#FFFFFF', fg='#7F8C8D').pack(side="right")
        self.slider = tk.Scale(slider_frame, from_=15, to=120, 
                               variable=self.duracion_var, orient="horizontal",
                               length=350, showvalue=False, 
                               sliderrelief="raised", 
                               troughcolor="#E9ECEF",
                               command=self.actualizar_tiempo_display)
        self.slider.pack(fill="x", pady=5)
        opciones_frame = tk.Frame(right_frame, bg='#FFFFFF')
        opciones_frame.pack(fill="x", pady=(10, 20))
        opciones = [15, 30, 60, 90, 120]
        for minutos in opciones:
            btn = tk.Button(opciones_frame, text=f"{minutos} min", 
                            font=self.fuente_normal, 
                            bg='#F8F9FA', fg='#2C3E50', relief="solid", bd=1,
                            padx=10, pady=8,
                            command=lambda m=minutos: self.seleccionar_duracion_rapida(m))
            btn.pack(side="left", padx=3, expand=True, fill="x")
            if minutos == 60:
                btn.configure(bg='#3498DB', fg="white")

    def _crear_widgets_mejorados(self):
        pass 

    def seleccionar_lugar(self, lugar):
        self.lugar_var.set(lugar)
        for btn in self.botones_lugares:
            if btn['text'].lower() == lugar.lower():
                btn.configure(bg='#3498DB', fg="white")
            else:
                btn.configure(bg='#F8F9FA', fg='#2C3E50')
                
    def seleccionar_duracion_rapida(self, minutos):
        self.duracion_var.set(minutos)
        self.actualizar_tiempo_display(minutos)
        self.slider.set(minutos)
        
    def actualizar_tiempo_display(self, valor):
        minutos = int(valor)
        if minutos == 60:
            texto = "1 HORA"
        elif minutos == 120:
            texto = "2 HORAS"
        else:
            texto = f"{minutos} MINUTOS"
        self.tiempo_display.config(text=texto)

    def _cerrar_y_mostrar_padre(self):
        self.destroy()

    def aplicar(self):
        lugar = self.lugar_var.get().strip().lower()
        duracion = self.duracion_var.get()
        if not lugar or lugar not in self.disponibles:
            self.app_parent.mostrar_mensaje("Error de Selección", "Debes seleccionar un lugar válido.", msg_type="error", parent=self)
            return
        if duracion <= 0 or duracion > self.duracion_max:
            self.app_parent.mostrar_mensaje("Error de Duración", f"La duración debe ser entre 1 y {self.duracion_max} minutos.", msg_type="error", parent=self)
            return
        self.resultado = (lugar, duracion)
        self._cerrar_y_mostrar_padre()

    def cancelar(self):
        self.resultado = None
        self._cerrar_y_mostrar_padre()

# ----------------- Diálogo de Extensión de Tiempo (MODIFICADO) -----------------
class DialogoExtenderTiempo(tk.Toplevel):
    def __init__(self, parent, reservas_usuario, duracion_max, fuente_titulo, fuente_normal, fuente_boton, app_parent):
        super().__init__(parent)
        self.transient(parent)
        self.title("Extender Tiempo - BIBLIOTECA CBTIS03")
        self.parent = parent
        self.resultado = None
        self.reservas_usuario = reservas_usuario
        self.duracion_max = duracion_max
        self.fuente_titulo = fuente_titulo
        self.fuente_normal = fuente_normal
        self.fuente_boton = fuente_boton
        self.app_parent = app_parent
        
        self.protocol("WM_DELETE_WINDOW", self.cancelar)
        self.resizable(False, False)
        self.geometry("850x450") 
        self.configure(bg='#ECF0F1')
        self.update_idletasks()
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
            self.geometry(f'+{x}+{y}')
        except Exception:
            pass
        self.grab_set()
        self._crear_widgets_horizontal()
        self.wait_window(self)

    def _crear_widgets_horizontal(self):
        main_frame = tk.Frame(self, bg='#ECF0F1')
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        header_frame = tk.Frame(main_frame, bg='#2C3E50')
        header_frame.pack(fill="x", side="top", pady=(0, 15)) 
        tk.Label(header_frame, text="EXTENDER TIEMPO", 
                 font=self.fuente_titulo, bg='#2C3E50', 
                 fg="white", pady=15).pack(expand=True)

        btn_frame = tk.Frame(main_frame, bg='#ECF0F1')
        btn_frame.pack(fill="x", side="bottom", pady=(15, 0)) 
        
        tk.Button(btn_frame, text="✅ AGREGAR TIEMPO", 
                  font=self.fuente_boton, bg='#27AE60', fg="white", relief="flat",
                  padx=20, pady=12,
                  command=self.aplicar).pack(side="left", padx=(10, 10))
                  
        tk.Button(btn_frame, text="❌ CANCELAR", 
                  font=self.fuente_boton, bg='#E74C3C', fg="white", relief="flat",
                  padx=20, pady=12,
                  command=self.cancelar).pack(side="right", padx=(10, 10))

        tk.Label(main_frame, text="💡 El tiempo adicional se suma a tu reserva actual", 
                 font=("Segoe UI", 9), bg='#ECF0F1',
                 fg='#7F8C8D').pack(side="bottom", pady=(5, 0))

        content_frame = tk.Frame(main_frame, bg='#FFFFFF', relief="solid", bd=1)
        content_frame.pack(fill="both", expand=True, padx=10, pady=0) 
        content_frame.grid_columnconfigure(0, weight=1, uniform="group1")
        content_frame.grid_columnconfigure(1, weight=1, uniform="group1")
        content_frame.grid_rowconfigure(0, weight=1)

        left_frame = tk.Frame(content_frame, bg='#FFFFFF', padx=20, pady=20)
        left_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        tk.Label(left_frame, text="1. SELECCIONA LA RESERVA:", 
                 font=self.fuente_boton, bg='#FFFFFF',
                 fg='#2C3E50', anchor="w").pack(anchor="w", pady=(0, 15))
        self.reserva_var = tk.StringVar()
        self.reserva_seleccionada = None
        self.botones_reservas = []
        botones_reserva_frame = tk.Frame(left_frame, bg='#FFFFFF')
        botones_reserva_frame.pack(fill="x", expand=True, anchor="n")
        for i, reserva in enumerate(self.reservas_usuario):
            try:
                inicio = datetime.fromisoformat(reserva["inicio"])
                duracion_actual = int(reserva.get("duracion", 0))
                fin_actual = inicio + timedelta(minutes=duracion_actual)
                tiempo_restante = fin_actual - datetime.now()
                minutos_restantes = max(0, int(tiempo_restante.total_seconds() // 60))
                max_adicional = self.duracion_max - duracion_actual
                
                texto = (f"{reserva['lugar'].upper()}\n"
                         f"Actual: {duracion_actual} min · Restante: {minutos_restantes} min\n"
                         f"Máx adicional: {max_adicional} min")
                         
                btn = tk.Button(botones_reserva_frame, text=texto, 
                                font=self.fuente_normal, 
                                bg='#F8F9FA', fg='#2C3E50', relief="solid", bd=1,
                                padx=15, pady=12, width=35, justify="left",
                                command=lambda r=reserva, ma=max_adicional: self.seleccionar_reserva(r, ma))
                btn.pack(fill="x", padx=5, pady=5)
                self.botones_reservas.append(btn)
                
                if i == 0: 
                    self.reserva_seleccionada = reserva
                    self.max_adicional = max_adicional
                    btn.configure(bg='#3498DB', fg="white")
            except Exception as e:
                continue
        
        right_frame = tk.Frame(content_frame, bg='#FFFFFF', padx=30, pady=20) 
        right_frame.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        
        tk.Label(right_frame, text="2. TIEMPO ADICIONAL:", 
                 font=self.fuente_boton, bg='#FFFFFF',
                 fg='#2C3E50', anchor="w").pack(anchor="w", pady=(0, 10))
        
        self.tiempo_display = tk.Label(right_frame, text="0 MINUTOS", 
                                      font=("Segoe UI", 24, "bold"), 
                                      bg='#FFFFFF',
                                      fg='#3498DB')
        self.tiempo_display.pack(anchor="center", pady=(0, 10))
        
        self.info_max = tk.Label(right_frame, text="Máximo adicional permitido: 0 minutos", 
                                 font=self.fuente_normal, bg='#FFFFFF',
                                 fg='#7F8C8D')
        self.info_max.pack(anchor="center", pady=(0, 10))
        if hasattr(self, 'max_adicional'):
            self.info_max.config(text=f"Máximo adicional permitido: {self.max_adicional} minutos")
        
        slider_frame = tk.Frame(right_frame, bg='#FFFFFF')
        slider_frame.pack(fill="x", pady=(5, 1))
        
        self.tiempo_adicional_var = tk.IntVar(value=0)
        labels_frame = tk.Frame(slider_frame, bg='#FFFFFF')
        labels_frame.pack(fill="x")
        tk.Label(labels_frame, text="0 min", font=self.fuente_normal, 
                 bg='#FFFFFF', fg='#7F8C8D').pack(side="left")
        tk.Label(labels_frame, text="+60 min", font=self.fuente_normal, 
                 bg='#FFFFFF', fg='#7F8C8D').pack(side="right")
                 
        self.slider = tk.Scale(slider_frame, from_=0, to=60, 
                               variable=self.tiempo_adicional_var, orient="horizontal",
                               showvalue=False, 
                               sliderrelief="raised", 
                               troughcolor="#E9ECEF",
                               command=self.actualizar_tiempo_display)
        self.slider.pack(fill="x", pady=5) 
        
        opciones_frame = tk.Frame(right_frame, bg='#FFFFFF')
        opciones_frame.pack(fill="x", pady=(10, 20))
        opciones = [15, 30, 45, 60]
        for minutos in opciones:
            btn = tk.Button(opciones_frame, text=f"+{minutos} min", 
                            font=self.fuente_normal, 
                            bg='#F8F9FA', fg='#2C3E50', relief="solid", bd=1,
                            padx=10, pady=8,
                            command=lambda m=minutos: self.seleccionar_tiempo_rapida(m))
            btn.pack(side="left", padx=3, expand=True, fill="x")

    def _crear_widgets_mejorados(self):
        pass

    def seleccionar_reserva(self, reserva, max_adicional):
        self.reserva_seleccionada = reserva
        self.max_adicional = max_adicional
        self.info_max.config(text=f"Máximo adicional permitido: {self.max_adicional} minutos")
        current_slider_max = min(60, self.max_adicional if self.max_adicional > 0 else 60)
        self.slider.config(to=current_slider_max)
        if self.tiempo_adicional_var.get() > self.max_adicional:
            self.tiempo_adicional_var.set(0)
            self.actualizar_tiempo_display(0)
            
        for btn in self.botones_reservas:
            btn_text = btn['text'].split('\n')[0]
            if btn_text == reserva['lugar'].upper():
                btn.configure(bg='#3498DB', fg="white")
            else:
                btn.configure(bg='#F8F9FA', fg='#2C3E50')
                
    def seleccionar_tiempo_rapida(self, minutos):
        if self.reserva_seleccionada is None:
             self.app_parent.mostrar_mensaje("Error", "Primero selecciona una reserva.", msg_type="error", parent=self)
             return
             
        if minutos <= self.max_adicional:
            self.tiempo_adicional_var.set(minutos)
            self.actualizar_tiempo_display(minutos)
            self.slider.set(minutos)
        else:
            self.app_parent.mostrar_mensaje("Límite Excedido",
                                            f"No puedes agregar {minutos} minutos. El máximo adicional permitido es {self.max_adicional} minutos.",
                                            msg_type="aviso", parent=self)
                                            
    def actualizar_tiempo_display(self, valor):
        minutos = int(valor)
        texto = f"+{minutos} MINUTOS"
        self.tiempo_display.config(text=texto)

    def _cerrar_y_mostrar_padre(self):
        self.destroy()

    def aplicar(self):
        if not self.reserva_seleccionada:
            self.app_parent.mostrar_mensaje("Error", "Selecciona una reserva válida.", msg_type="error", parent=self)
            return
        tiempo_adicional = self.tiempo_adicional_var.get()
        if tiempo_adicional <= 0:
            self.app_parent.mostrar_mensaje("Tiempo Inválido", "Debes seleccionar un tiempo adicional mayor a 0.", msg_type="aviso", parent=self)
            return
        if tiempo_adicional > self.max_adicional:
            self.app_parent.mostrar_mensaje("Error", f"El tiempo adicional no puede exceder {self.max_adicional} minutos.", msg_type="error", parent=self)
            return
        self.resultado = (self.reserva_seleccionada["id"], tiempo_adicional)
        self._cerrar_y_mostrar_padre()

    def cancelar(self):
        self.resultado = None
        self._cerrar_y_mostrar_padre()

# ----------------- Diálogo de Finalizar Reserva (NUEVO) -----------------
class DialogoFinalizarReserva(tk.Toplevel):
    def __init__(self, parent, reservas_usuario, fuente_titulo, fuente_normal, fuente_boton, app_parent):
        super().__init__(parent)
        self.transient(parent)
        self.title("Finalizar Reserva - BIBLIOTECA CBTIS03")
        self.parent = parent
        self.resultado = None  # Almacenará el objeto reserva completo
        self.reservas_usuario = reservas_usuario
        self.fuente_titulo = fuente_titulo
        self.fuente_normal = fuente_normal
        self.fuente_boton = fuente_boton
        self.app_parent = app_parent

        # Copiando atributos de estilo
        self.COLOR_PRIMARIO = app_parent.COLOR_PRIMARIO
        self.COLOR_TERCIARIO = app_parent.COLOR_TERCIARIO
        self.COLOR_EXITO = app_parent.COLOR_EXITO
        self.COLOR_FONDO = app_parent.COLOR_FONDO
        self.COLOR_CARD = app_parent.COLOR_CARD
        self.COLOR_TEXTO = app_parent.COLOR_TEXTO
        self.COLOR_SECUNDARIO = app_parent.COLOR_SECUNDARIO
        
        self.protocol("WM_DELETE_WINDOW", self.cancelar)
        self.resizable(False, False)
        self.geometry("500x550")
        self.configure(bg=self.COLOR_FONDO)

        self._crear_widgets()
        
        # Centrar el diálogo
        self.update_idletasks()
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
            self.geometry(f'+{x}+{y}')
        except Exception:
            pass
        
        self.grab_set()
        self.reserva_seleccionada_id = None
        self.botones_reservas = [] # Almacenará tuplas (id, widget_boton)
        
        # Pre-seleccionar la primera reserva si existe
        if self.reservas_usuario:
            self.seleccionar_reserva(self.reservas_usuario[0]["id"])
            
        self.wait_window(self)

    def _crear_widgets(self):
        main_frame = tk.Frame(self, bg=self.COLOR_FONDO)
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        header_frame = tk.Frame(main_frame, bg=self.COLOR_PRIMARIO)
        header_frame.pack(fill="x", side="top", pady=(0, 15)) 
        tk.Label(header_frame, text="FINALIZAR RESERVA", 
                 font=self.fuente_titulo, bg=self.COLOR_PRIMARIO, 
                 fg="white", pady=15).pack(expand=True)

        tk.Label(main_frame, text="Selecciona la reserva que deseas finalizar:",
                 font=self.fuente_boton, bg=self.COLOR_FONDO,
                 fg=self.COLOR_PRIMARIO, anchor="w").pack(anchor="w", pady=(0, 15))

        # Frame para la lista de botones
        content_frame = tk.Frame(main_frame, bg=self.COLOR_CARD, relief="solid", bd=1)
        content_frame.pack(fill="both", expand=True, padx=10, pady=0)
        
        # --- Área con scroll para las reservas ---
        canvas = tk.Canvas(content_frame, bg=self.COLOR_CARD, highlightthickness=0)
        scrollbar = ttk.Scrollbar(content_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg=self.COLOR_CARD, padx=15, pady=15)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        # --- Fin Área con scroll ---

        self.botones_reservas = [] # Lista de tuplas (id, boton)
        
        for i, reserva in enumerate(self.reservas_usuario):
            try:
                inicio = datetime.fromisoformat(reserva["inicio"])
                duracion_actual = int(reserva.get("duracion", 0))
                fin_actual = inicio + timedelta(minutes=duracion_actual)
                
                texto = (f"{reserva['lugar'].upper()}\n"
                         f"Inició: {inicio.strftime(DATE_FORMAT_DISPLAY)}\n"
                         f"Finaliza: {fin_actual.strftime(DATE_FORMAT_DISPLAY)}")
                         
                btn = tk.Button(scrollable_frame, text=texto, 
                                font=self.fuente_normal, 
                                bg='#F8F9FA', fg='#2C3E50', relief="solid", bd=1,
                                padx=15, pady=12, width=40, justify="left",
                                command=lambda r_id=reserva["id"]: self.seleccionar_reserva(r_id))
                btn.pack(fill="x", padx=5, pady=5)
                self.botones_reservas.append((reserva["id"], btn)) # Guardar tupla
                
            except Exception:
                continue
        
        if not self.reservas_usuario:
             tk.Label(scrollable_frame, text="No se encontraron reservas activas.",
                 font=self.fuente_normal, bg=self.COLOR_CARD,
                 fg=self.COLOR_TEXTO, anchor="center").pack(anchor="center", pady=20)


        # Botones inferiores
        btn_frame = tk.Frame(main_frame, bg=self.COLOR_FONDO)
        btn_frame.pack(fill="x", side="bottom", pady=(15, 0)) 
        
        tk.Button(btn_frame, text="✅ FINALIZAR SELECCIONADA", 
                  font=self.fuente_boton, bg=self.COLOR_EXITO, fg="white", relief="flat",
                  padx=20, pady=12,
                  command=self.aplicar).pack(side="left", padx=(10, 10))
                  
        tk.Button(btn_frame, text="❌ CANCELAR", 
                  font=self.fuente_boton, bg=self.COLOR_TERCIARIO, fg="white", relief="flat",
                  padx=20, pady=12,
                  command=self.cancelar).pack(side="right", padx=(10, 10))

    def seleccionar_reserva(self, res_id):
        self.reserva_seleccionada_id = res_id
        # Actualizar estilos de botones
        for (b_id, btn) in self.botones_reservas:
            if b_id == res_id:
                btn.configure(bg=self.app_parent.COLOR_SECUNDARIO, fg="white")
            else:
                btn.configure(bg='#F8F9FA', fg='#2C3E50')

    def _cerrar_y_mostrar_padre(self):
        self.destroy()

    def aplicar(self):
        if not self.reserva_seleccionada_id:
            self.app_parent.mostrar_mensaje("Error", "No has seleccionado ninguna reserva.", msg_type="error", parent=self)
            return
        
        # Buscar el objeto reserva completo basado en el ID seleccionado
        self.resultado = next((r for r in self.reservas_usuario if r["id"] == self.reserva_seleccionada_id), None)
        
        if not self.resultado:
             self.app_parent.mostrar_mensaje("Error", "La reserva seleccionada no es válida.", msg_type="error", parent=self)
             return
             
        self._cerrar_y_mostrar_padre()

    def cancelar(self):
        self.resultado = None
        self._cerrar_y_mostrar_padre()

# ----------------- Interfaz (tkinter) -----------------
class AplicacionGUI(tk.Tk):
    LUGARES = ["mesa1", "mesa2", "cub1", "cub2", "cub3", "cub4"]
    DURACION_MAX_MINUTOS = 120
    
    def __init__(self):
        super().__init__()
        self.title("BIBLIOTECA CBTIS03 - Login")
        self.geometry("450x700")
        self.resizable(False, False)
        init_db()
        
        self.COLOR_PRIMARIO = "#2C3E50"
        self.COLOR_SECUNDARIO = "#3498DB"
        self.COLOR_TERCIARIO = "#E74C3C"
        self.COLOR_EXITO = "#27AE60"
        self.COLOR_AVISO = "#F39C12"
        self.COLOR_FONDO = "#ECF0F1"
        self.COLOR_CARD = "#FFFFFF"
        self.COLOR_TEXTO = "#2C3E50"
        self.COLOR_TEXTO_CLARO = "#7F8C8D"
        
        try:
            self.fuente_titulo_principal = tkfont.Font(family="Segoe UI", size=28, weight="bold")
            self.fuente_titulo = tkfont.Font(family="Segoe UI", size=18, weight="bold")
            self.fuente_subtitulo = tkfont.Font(family="Segoe UI", size=14, weight="normal")
            self.fuente_normal = tkfont.Font(family="Segoe UI", size=11)
            self.fuente_cursiva = tkfont.Font(family="Segoe UI", size=12, slant="italic")
            self.fuente_boton = tkfont.Font(family="Segoe UI", size=12, weight="bold")
        except:
            self.fuente_titulo_principal = tkfont.Font(family="Arial", size=28, weight="bold")
            self.fuente_titulo = tkfont.Font(family="Arial", size=18, weight="bold")
            self.fuente_subtitulo = tkfont.Font(family="Arial", size=14)
            self.fuente_normal = tkfont.Font(family="Arial", size=11)
            self.fuente_cursiva = tkfont.Font(family="Arial", size=12, slant="italic")
            self.fuente_boton = tkfont.Font(family="Arial", size=12, weight="bold")
            
        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except Exception:
            pass
            
        self.style.configure("Primary.TButton", 
                             font=self.fuente_boton, 
                             foreground="white", 
                             background=self.COLOR_SECUNDARIO,
                             borderwidth=0,
                             focuscolor="none")
        self.style.map("Primary.TButton",
                       background=[('active', self.COLOR_PRIMARIO),
                                   ('pressed', self.COLOR_PRIMARIO)])
        self.style.configure("Ghost.TButton", 
                             font=self.fuente_boton,
                             foreground=self.COLOR_SECUNDARIO,
                             background=self.COLOR_FONDO,
                             borderwidth=1,
                             relief="solid")
        self.style.map("Ghost.TButton",
                       background=[('active', self.COLOR_SECUNDARIO),
                                   ('pressed', self.COLOR_SECUNDARIO)],
                       foreground=[('active', 'white'),
                                   ('pressed', 'white')])
        
        self.usuario_actual = None
        self.usuarios = obtener_usuarios()
        if "admin" not in self.usuarios:
            guardar_usuario("admin", "Administrador", hash_contrasena("admin123"))
            self.usuarios = obtener_usuarios()
            
        self.reservas = obtener_reservas()
        self.reservas, cambiado = limpiar_reservas_expiradas_lista(self.reservas)
        if cambiado:
            self.reservas = obtener_reservas()
            
        self.menu_ventana = None
        self._crear_widgets_login()
        self.center_window()

    def mostrar_mensaje(self, title, message, msg_type="info", parent=None):
        if parent:
            ventana_padre = parent
        elif self.menu_ventana and self.menu_ventana.winfo_exists():
            ventana_padre = self.menu_ventana
        else:
            ventana_padre = self
        DialogoMensaje(ventana_padre, title, message, msg_type, app_parent=self)

    def _gestionar_ventana_hija(self, child_window):
        child_window.grab_set()
        child_window.transient(self.menu_ventana)
        def on_child_close():
            try:
                child_window.destroy()
            except tk.TclError:
                pass
        child_window.protocol("WM_DELETE_WINDOW", on_child_close)
        return on_child_close

    def _crear_widgets_login(self):
        self.gradient_frame = GradientFrame(self, self.COLOR_PRIMARIO, self.COLOR_SECUNDARIO)
        self.gradient_frame.pack(fill="both", expand=True)
        
        container = tk.Frame(self.gradient_frame, bg=self.COLOR_CARD, bd=0, relief="flat", 
                             padx=40, pady=40, highlightbackground=self.COLOR_SECUNDARIO, 
                             highlightthickness=2)
        container.place(relx=0.5, rely=0.5, anchor="center", width=380, height=520)
        
        lbl_title = tk.Label(container, text="📒BIBLIOTECA", 
                             font=self.fuente_titulo_principal, 
                             bg=self.COLOR_CARD, fg=self.COLOR_PRIMARIO)
        lbl_title.pack(pady=(10, 5))
        
        lbl_subtitle = tk.Label(container, text="👨🏻📚CBTIS 03", 
                                font=self.fuente_cursiva, 
                                bg=self.COLOR_CARD, fg=self.COLOR_TEXTO_CLARO)
        lbl_subtitle.pack(pady=(0, 40))
        
        form_frame = tk.Frame(container, bg=self.COLOR_CARD)
        form_frame.pack(fill="x", pady=10)
        
        tk.Label(form_frame, text="Usuario:", font=self.fuente_subtitulo, 
                 bg=self.COLOR_CARD, fg=self.COLOR_TEXTO, anchor="w").grid(row=0, column=0, sticky="w", pady=(0, 8))
        self.entrada_usuario = ttk.Entry(form_frame, font=self.fuente_normal, width=25)
        self.entrada_usuario.grid(row=1, column=0, sticky="ew", pady=(0, 20))
        
        tk.Label(form_frame, text="Contraseña:", font=self.fuente_subtitulo, 
                 bg=self.COLOR_CARD, fg=self.COLOR_TEXTO, anchor="w").grid(row=2, column=0, sticky="w", pady=(0, 8))
        self.entrada_contrasena = ttk.Entry(form_frame, show="*", font=self.fuente_normal, width=25)
        self.entrada_contrasena.grid(row=3, column=0, sticky="ew", pady=(0, 30))
        
        btn_frame = tk.Frame(form_frame, bg=self.COLOR_CARD)
        btn_frame.grid(row=4, column=0, sticky="ew", pady=(0, 20))
        
        ttk.Button(btn_frame, text="Iniciar sesión", style="Primary.TButton", 
                   command=self.iniciar_sesion).pack(fill="x", pady=8)
        ttk.Button(btn_frame, text="Registrarse", style="Ghost.TButton", 
                   command=self.mostrar_registro).pack(fill="x", pady=8)
        
        nota = tk.Label(container, 
                        text="💚 Verde: disponible · ❤️ Rojo: ocupado · 💛 Ámbar: por expirar",
                        font=self.fuente_cursiva, 
                        foreground=self.COLOR_TEXTO_CLARO, 
                        bg=self.COLOR_CARD)
        nota.pack(pady=(10, 0))
        
        form_frame.columnconfigure(0, weight=1)

    def center_window(self):
        self.update_idletasks()
        width = self.winfo_width()
        height = self.winfo_height()
        x = (self.winfo_screenwidth() // 2) - (width // 2)
        y = (self.winfo_screenheight() // 2) - (height // 2)
        self.geometry(f'{width}x{height}+{x}+{y}')
        
    def _actualizar_interfaz_suave(self):
        if self.menu_ventana and self.menu_ventana.winfo_exists():
            for widget in self.menu_ventana.winfo_children():
                widget.destroy()
            self._crear_contenido_menu_principal()
        else:
            self.abrir_menu_principal()
            
    def _crear_contenido_menu_principal(self):
        header = tk.Frame(self.menu_ventana, bg=self.COLOR_PRIMARIO, height=100)
        header.pack(fill="x", side="top")
        
        nombre = self.usuarios.get(self.usuario_actual, {}).get("nombre", self.usuario_actual or "")
        lbl_welcome = tk.Label(header, text=f"BIENVENIDO AL SISTEMA  DEL 03, {nombre.upper()}", 
                               font=self.fuente_titulo, bg=self.COLOR_PRIMARIO, fg="white")
        lbl_welcome.pack(expand=True, pady=20)
        
        btn_logout = tk.Button(header, text="Cerrar sesión", command=self.menu_cerrar, 
                               bg=self.COLOR_TERCIARIO, fg="white", bd=0, 
                               font=self.fuente_boton, padx=15, pady=5)
        btn_logout.place(relx=0.98, rely=0.5, anchor="e")
        
        content = tk.Frame(self.menu_ventana, bg=self.COLOR_FONDO, padx=20, pady=15)
        content.pack(fill="both", expand=True)
        
        left = tk.Frame(content, bg=self.COLOR_FONDO)
        left.pack(side="left", fill="both", expand=True, padx=(0,10))
        
        summary_card = tk.Frame(left, bg=self.COLOR_CARD, bd=0, relief="flat", 
                                padx=15, pady=15, highlightbackground="#DDD", 
                                highlightthickness=1)
        summary_card.pack(fill="x", pady=(0,12))
        
        tk.Label(summary_card, text="Resumen de Reservas", 
                 font=self.fuente_boton, bg=self.COLOR_CARD, fg=self.COLOR_PRIMARIO).pack(anchor="w")
        
        reservas_activas = len([r for r in obtener_reservas() if r["usuario"] == self.usuario_actual])
        tk.Label(summary_card, text=f"👤 Usuario: {nombre}", 
                 font=self.fuente_normal, bg=self.COLOR_CARD, fg=self.COLOR_TEXTO_CLARO).pack(anchor="w", pady=(8,2))
        tk.Label(summary_card, text=f"📊 Tus reservas activas: {reservas_activas}", 
                 font=self.fuente_normal, bg=self.COLOR_CARD, fg=self.COLOR_TEXTO_CLARO).pack(anchor="w", pady=2)
        tk.Label(summary_card, text=f"🏢 Total reservas activas: {len(obtener_reservas())}", 
                 font=self.fuente_normal, bg=self.COLOR_CARD, fg=self.COLOR_TEXTO_CLARO).pack(anchor="w", pady=2)
        
        estado_frame = tk.Frame(left, bg=self.COLOR_FONDO)
        estado_frame.pack(fill="both", expand=True, pady=(10, 0))
        
        reservas = obtener_reservas()
        reservas, _ = limpiar_reservas_expiradas_lista(reservas)
        
        grid_frame = tk.Frame(estado_frame, bg=self.COLOR_FONDO)
        grid_frame.pack(fill="both", expand=True)
        
        columnas = 2
        for i, lugar in enumerate(self.LUGARES):
            color_fondo = self.COLOR_CARD
            color_borde = "#E0E0E0"
            
            card = tk.Frame(grid_frame, bg=color_fondo, bd=1, relief="solid", 
                            padx=12, pady=10, highlightbackground=color_borde, 
                            highlightthickness=1)
            card.grid(row=i//columnas, column=i%columnas, padx=5, pady=5, sticky="nsew")
            
            tk.Label(card, text=lugar.upper(), font=self.fuente_boton, 
                     bg=color_fondo, fg=self.COLOR_PRIMARIO).pack(anchor="w")
            
            reserva_info = next((r for r in reservas if r["lugar"] == lugar), None)
            acciones = tk.Frame(card, bg=color_fondo)
            acciones.pack(fill="x", pady=(8, 0))
            
            if not reserva_info:
                tk.Label(card, text="🟢 DISPONIBLE", bg=color_fondo, 
                         fg=self.COLOR_EXITO, font=self.fuente_normal).pack(anchor="w", pady=(6,0))
                tk.Button(acciones, text="📚 Reservar", bg=self.COLOR_SECUNDARIO, fg="white", 
                          bd=0, font=self.fuente_normal, padx=10, pady=3,
                          command=lambda l=lugar: self._reservar_y_actualizar(l)).pack(side="right", padx=2)
            else:
                try:
                    inicio = datetime.fromisoformat(reserva_info["inicio"])
                    fin = inicio + timedelta(minutes=int(reserva_info.get("duracion", 0)))
                    minutos_restantes = int((fin - datetime.now()).total_seconds() // 60)
                    
                    if 0 < minutos_restantes <= 10:
                        estado_text = f"🟡 POR EXPIRAR ({minutos_restantes} min)"
                        color_estado = self.COLOR_AVISO
                    else:
                        estado_text = "🔴 OCUPADO"
                        color_estado = self.COLOR_TERCIARIO
                        
                    tk.Label(card, text=estado_text, bg=color_fondo, 
                             fg=color_estado, font=self.fuente_normal).pack(anchor="w", pady=(6,0))
                    
                    nombre_usuario = reserva_info['usuario']
                    if nombre_usuario == self.usuario_actual:
                        nombre_usuario = "TÚ"
                        
                    tk.Label(card, text=f"👤 {nombre_usuario} · ⏰ {fin.strftime(DATE_FORMAT_DISPLAY)}", 
                             bg=color_fondo, fg=self.COLOR_TEXTO_CLARO, font=self.fuente_normal).pack(anchor="w", pady=(4,0))
                    
                    if reserva_info["usuario"] == self.usuario_actual:
                        tk.Button(acciones, text="✅ Ya acabé", bg=self.COLOR_EXITO, fg="white", 
                                  bd=0, font=self.fuente_normal, padx=10, pady=3,
                                  command=lambda r_id=reserva_info["id"]: self._finalizar_y_actualizar(r_id)).pack(side="right", padx=2)
                except Exception:
                    tk.Label(card, text="🔴 OCUPADO", bg=color_fondo, 
                             fg=self.COLOR_TERCIARIO, font=self.fuente_normal).pack(anchor="w", pady=(6,0))
            
            grid_frame.columnconfigure(i % columnas, weight=1)
            grid_frame.rowconfigure(i // columnas, weight=1)
            
        right = tk.Frame(content, bg=self.COLOR_FONDO, width=300)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)
        
        actions_card = tk.Frame(right, bg=self.COLOR_CARD, bd=0, relief="flat", 
                                padx=15, pady=15, highlightbackground="#DDD", 
                                highlightthickness=1)
        actions_card.pack(fill="both", pady=(0,12))
        
        tk.Label(actions_card, text="📋 Acciones Rápidas", 
                 font=self.fuente_boton, bg=self.COLOR_CARD, fg=self.COLOR_PRIMARIO).pack(anchor="w", pady=(0,10))
        
        botones = [
            ("📚 Reservar mi lugar", self.dialogo_reservar),
            ("✅ Ya terminé la reserva", self.marcar_ya_acabe),
            ("⏱️ Necesito más tiempo", self.solicitar_mas_tiempo),
            ("📊 Mis reservas activas", self.mostrar_mis_reservas_bonito),
            ("📖 Historial de Reservas", self.mostrar_historial),
            ("👤 Mis Datos", self.mostrar_datos_usuario),
            ("📅 Ver Eventos", self.mostrar_eventos_ventana),
        ]
        
        for text, cmd in botones:
            btn = tk.Button(actions_card, text=text, command=cmd, 
                            bg="#F8F9FA", fg=self.COLOR_PRIMARIO, font=self.fuente_normal, 
                            bd=1, relief="solid", padx=15, pady=8, anchor="w")
            btn.pack(fill="x", pady=4)
            btn.bind("<Enter>", lambda e, b=btn: b.configure(bg=self.COLOR_SECUNDARIO, fg="white"))
            btn.bind("<Leave>", lambda e, b=btn: b.configure(bg="#F8F9FA", fg=self.COLOR_PRIMARIO))
            
    def abrir_menu_principal(self):
        if self.menu_ventana and tk.Toplevel.winfo_exists(self.menu_ventana):
            self.menu_ventana.deiconify()
            return
            
        self.menu_ventana = tk.Toplevel(self)
        self.menu_ventana.title(f"📚BIBLIOTECA CBTIS03 - Menú ({self.usuario_actual})")
        self.menu_ventana.geometry("1100x750")
        self.menu_ventana.configure(bg=self.COLOR_FONDO)
        self.menu_ventana.resizable(True, True)
        self.menu_ventana.protocol("WM_DELETE_WINDOW", self.menu_cerrar)
        self._crear_contenido_menu_principal()
        self.center_menu_window()
        
    def center_menu_window(self):
        if self.menu_ventana:
            self.menu_ventana.update_idletasks()
            width = self.menu_ventana.winfo_width()
            height = self.menu_ventana.winfo_height()
            x = (self.menu_ventana.winfo_screenwidth() // 2) - (width // 2)
            y = (self.menu_ventana.winfo_screenheight() // 2) - (height // 2)
            self.menu_ventana.geometry(f'{width}x{height}+{x}+{y}')
            
    def _reservar_y_actualizar(self, lugar=None):
        if not self.usuario_actual:
            self.mostrar_mensaje("Acceso Denegado", "Debes iniciar sesión para reservar.", msg_type="aviso", parent=self.menu_ventana)
            return
            
        reservas = obtener_reservas()
        reservas, cambiado = limpiar_reservas_expiradas_lista(reservas)
        if cambiado:
            reservas = obtener_reservas()
            
        ocupados = {r["lugar"] for r in reservas}
        disponibles = [p for p in self.LUGARES if p not in ocupados]
        
        if not disponibles:
            self.mostrar_mensaje("Sin Lugares", "Lo sentimos, no hay lugares disponibles en este momento.", msg_type="info", parent=self.menu_ventana)
            return
            
        if lugar and lugar not in disponibles:
            self.mostrar_mensaje("Lugar Ocupado", "El lugar que seleccionaste acaba de ser ocupado. Por favor, elige otro.", msg_type="error", parent=self.menu_ventana)
            return
            
        dialogo = DialogoReservar(self.menu_ventana, disponibles, self.DURACION_MAX_MINUTOS, 
                                  self.fuente_titulo, self.fuente_normal, self.fuente_boton,
                                  app_parent=self,
                                  lugar_preseleccionado=lugar)
        resultado = dialogo.resultado
        
        if resultado:
            lugar_reserva, duracion = resultado
            inicio_iso = datetime.now().isoformat()
            agregar_reserva(self.usuario_actual, lugar_reserva, inicio_iso, duracion)
            fin = datetime.fromisoformat(inicio_iso) + timedelta(minutes=duracion)
            
            self.mostrar_mensaje("¡Reservado!",
                                 f"🎉 ¡Lugar {lugar_reserva.upper()} reservado exitosamente!\n\n"
                                 f"⏰ Hasta: {fin.strftime(DATE_FORMAT_DISPLAY)}\n"
                                 f"⏱️ Duración: {duracion} minutos",
                                 msg_type="exito", parent=self.menu_ventana)
            self._actualizar_interfaz_suave()
            
    def _finalizar_y_actualizar(self, res_id):
        reserva = next((r for r in self.reservas if r["id"] == res_id), None)
        if reserva:
            try:
                inicio = datetime.fromisoformat(reserva["inicio"])
                fin = inicio + timedelta(minutes=int(reserva.get("duracion", 0)))
                agregar_al_historial(reserva["usuario"], reserva["lugar"], reserva["inicio"], fin.isoformat(), reserva["duracion"])
            except Exception:
                pass
        eliminar_reserva_por_id(res_id)
        self.mostrar_mensaje("Finalizado", "Reserva finalizada correctamente. ¡El lugar ha sido liberado!", msg_type="exito", parent=self.menu_ventana)
        self._actualizar_interfaz_suave()
        
    def menu_cerrar(self):
        if self.menu_ventana:
            try:
                self.menu_ventana.destroy()
            except Exception:
                pass
            self.menu_ventana = None
            
        self.deiconify()
        try:
            self.entrada_contrasena.delete(0, tk.END)
        except Exception:
            pass
            
    def iniciar_sesion(self):
        usuario = self.entrada_usuario.get().strip()
        contr = self.entrada_contrasena.get()
        
        if usuario == "" or contr == "":
            self.mostrar_mensaje("Datos incompletos", "Por favor, completa usuario y contraseña.", msg_type="aviso")
            return
            
        self.usuarios = obtener_usuarios()
        if usuario not in self.usuarios or self.usuarios[usuario]["hash"] != hash_contrasena(contr):
            self.mostrar_mensaje("Error de acceso", "Usuario o contraseña incorrectos.", msg_type="error")
            return
            
        self.reservas = obtener_reservas()
        self.reservas, cambiado = limpiar_reservas_expiradas_lista(self.reservas)
        if cambiado:
            self.reservas = obtener_reservas()
            
        self.usuario_actual = usuario
        self.withdraw()
        
        try:
            self.entrada_contrasena.delete(0, tk.END)
        except Exception:
            pass
            
        self.abrir_menu_principal()

    def mostrar_registro(self):
        dialogo = DialogoRegistro(self, app_parent=self)
        resultado = dialogo.resultado
        
        if not resultado:
            return 
            
        u, nombre, pwd = resultado
        usuarios = obtener_usuarios()
        
        if u in usuarios:
            self.mostrar_mensaje("Error de Registro", 
                                 "Ese nombre de usuario ya existe. Por favor, elige otro.", 
                                 msg_type="error", parent=self)
            return
            
        guardar_usuario(u, nombre, hash_contrasena(pwd))
        self.mostrar_mensaje("Registro Exitoso", 
                             f"¡Bienvenido, {nombre}!\nTu usuario '{u}' ha sido creado. Ya puedes iniciar sesión.", 
                             msg_type="exito", parent=self)
        
        try:
            self.entrada_usuario.delete(0, tk.END)
            self.entrada_contrasena.delete(0, tk.END)
            self.entrada_usuario.insert(0, u) 
        except Exception:
            pass

    def mostrar_mis_reservas_bonito(self):
        if not self.usuario_actual:
            self.mostrar_mensaje("Acceso Denegado", "Debes iniciar sesión para ver tus reservas.", msg_type="aviso", parent=self.menu_ventana)
            return
            
        reservas = obtener_reservas()
        reservas, _ = limpiar_reservas_expiradas_lista(reservas)
        propias = [r for r in reservas if r["usuario"] == self.usuario_actual]
        
        win = tk.Toplevel(self.menu_ventana)
        win.title("Mis Reservas Activas - BIBLIOTECA CBTIS03")
        win.geometry("750x500")
        win.configure(bg=self.COLOR_FONDO)
        on_close = self._gestionar_ventana_hija(win) 
        
        header = tk.Frame(win, bg=self.COLOR_PRIMARIO, height=70)
        header.pack(fill="x")
        tk.Label(header, text="MIS RESERVAS ACTIVAS", font=self.fuente_titulo, 
                 bg=self.COLOR_PRIMARIO, fg="white").pack(expand=True, pady=15)
        
        content = tk.Frame(win, bg=self.COLOR_FONDO, padx=20, pady=20)
        content.pack(fill="both", expand=True)
        
        if not propias:
            tk.Label(content, text="No tienes reservas activas en este momento.", 
                     font=self.fuente_normal, bg=self.COLOR_FONDO, fg="#666666").pack(expand=True)
        else:
            frame_container = tk.Frame(content, bg=self.COLOR_FONDO)
            frame_container.pack(fill="both", expand=True)
            
            canvas = tk.Canvas(frame_container, bg=self.COLOR_FONDO, highlightthickness=0)
            scrollbar = ttk.Scrollbar(frame_container, orient="vertical", command=canvas.yview)
            scrollable_frame = tk.Frame(canvas, bg=self.COLOR_FONDO)
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            for i, reserva in enumerate(propias):
                color_card = self.COLOR_CARD
                card = tk.Frame(scrollable_frame, bg=color_card, bd=1, relief="raised", padx=20, pady=15)
                card.pack(fill="x", pady=8, padx=5)
                
                try:
                    inicio = datetime.fromisoformat(reserva["inicio"])
                    fin = inicio + timedelta(minutes=int(reserva.get("duracion", 0)))
                    tiempo_restante = fin - datetime.now()
                    minutos_restantes = max(0, int(tiempo_restante.total_seconds() // 60))
                    horas_restantes = minutos_restantes // 60
                    mins_restantes = minutos_restantes % 60
                    
                    header_frame = tk.Frame(card, bg=color_card)
                    header_frame.pack(fill="x", pady=(0, 10))
                    
                    tk.Label(header_frame, text=reserva['lugar'].upper(), 
                             font=self.fuente_boton, bg=color_card, fg=self.COLOR_PRIMARIO).pack(side="left")
                    
                    estado_color = self.COLOR_AVISO if minutos_restantes <= 30 else self.COLOR_EXITO
                    tk.Label(header_frame, text=f"{horas_restantes}h {mins_restantes}m restantes", 
                             font=self.fuente_normal, bg=color_card, fg=estado_color).pack(side="right")
                    
                    detalles_frame = tk.Frame(card, bg=color_card)
                    detalles_frame.pack(fill="x", pady=5)
                    
                    tk.Label(detalles_frame, text=f"● Inicio: {inicio.strftime(DATE_FORMAT_DISPLAY)}", 
                             bg=color_card, fg=self.COLOR_TEXTO_CLARO, font=self.fuente_normal).pack(anchor="w")
                    tk.Label(detalles_frame, text=f"● Fin: {fin.strftime(DATE_FORMAT_DISPLAY)}", 
                             bg=color_card, fg=self.COLOR_TEXTO_CLARO, font=self.fuente_normal).pack(anchor="w")
                    tk.Label(detalles_frame, text=f"● Duración: {reserva['duracion']} minutos", 
                             bg=color_card, fg=self.COLOR_TEXTO_CLARO, font=self.fuente_normal).pack(anchor="w")
                    
                    btn_frame = tk.Frame(card, bg=color_card)
                    btn_frame.pack(fill="x", pady=(10, 0))
                    
                    tk.Button(btn_frame, text="🗑️ Finalizar", bg=self.COLOR_TERCIARIO, fg="white",
                              command=lambda r_id=reserva["id"]: self._finalizar_reserva_bonito(r_id, win),
                              font=self.fuente_normal, bd=0, padx=15, pady=5).pack(side="left", padx=5)
                    
                    tk.Button(btn_frame, text="⏱️ Extender", bg=self.COLOR_AVISO, fg="white",
                              command=lambda r=reserva: self._abrir_dialogo_extender_desde_mis_reservas(r, win),
                              font=self.fuente_normal, bd=0, padx=15, pady=5).pack(side="left", padx=5)
                    
                except Exception as e:
                    tk.Label(card, text=f"Error mostrando reserva", 
                             bg=color_card, fg=self.COLOR_TERCIARIO).pack(anchor="w")
                    
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            
        btn_cerrar = tk.Button(win, text="Cerrar", command=on_close, 
                               bg=self.COLOR_TERCIARIO, fg="white", font=self.fuente_normal,
                               bd=0, padx=20, pady=8)
        btn_cerrar.pack(pady=10)

    def _abrir_dialogo_extender_desde_mis_reservas(self, reserva, parent_win):
        lista_reservas = [reserva]
        dialogo = DialogoExtenderTiempo(parent_win, lista_reservas, self.DURACION_MAX_MINUTOS, 
                                        self.fuente_titulo, self.fuente_normal, self.fuente_boton,
                                        app_parent=self)
        resultado = dialogo.resultado
        
        if resultado:
            res_id, tiempo_adicional = resultado
            try:
                reserva_actual = next((r for r in lista_reservas if r["id"] == res_id), None)
                if not reserva_actual:
                    self.mostrar_mensaje("Error", "No se encontró la reserva seleccionada.", msg_type="error", parent=parent_win)
                    return
                    
                inicio = datetime.fromisoformat(reserva_actual["inicio"])
                duracion_actual = int(reserva_actual.get("duracion", 0))
                nueva_duracion = duracion_actual + tiempo_adicional
                
                actualizar_duracion_por_id(res_id, nueva_duracion)
                nuevo_fin = inicio + timedelta(minutes=nueva_duracion)
                
                self.mostrar_mensaje("¡Extendido!",
                                     f"✅ Reserva extendida exitosamente!\n\n"
                                     f"🏠 Lugar: {reserva_actual['lugar'].upper()}\n"
                                     f"⏰ Nuevo fin: {nuevo_fin.strftime(DATE_FORMAT_DISPLAY)}\n"
                                     f"⏱️ Tiempo adicional: +{tiempo_adicional} minutos",
                                     msg_type="exito", parent=parent_win)
                parent_win.destroy()
                self._actualizar_interfaz_suave()
                
            except Exception as e:
                self.mostrar_mensaje("Error", f"No se pudo extender la reserva: {str(e)}", msg_type="error", parent=parent_win)
                
    def _finalizar_reserva_bonito(self, res_id, parent_win):
        try:
            reserva = next((r for r in self.reservas if r["id"] == res_id), None)
            if reserva:
                try:
                    inicio = datetime.fromisoformat(reserva["inicio"])
                    fin = inicio + timedelta(minutes=int(reserva.get("duracion", 0)))
                    agregar_al_historial(reserva["usuario"], reserva["lugar"], reserva["inicio"], fin.isoformat(), reserva["duracion"])
                except Exception:
                    pass
                    
            eliminar_reserva_por_id(res_id)
            self.mostrar_mensaje("Finalizado", "Reserva finalizada correctamente.", msg_type="exito", parent=parent_win)
            parent_win.destroy()
            self._actualizar_interfaz_suave()
            
        except Exception as e:
            self.mostrar_mensaje("Error", f"No se pudo finalizar la reserva: {str(e)}", msg_type="error", parent=parent_win)

    def mostrar_historial(self):
        if not self.usuario_actual:
            self.mostrar_mensaje("Acceso Denegado", "Debes iniciar sesión para ver tu historial.", msg_type="aviso", parent=self.menu_ventana)
            return
            
        historial = obtener_historial_usuario(self.usuario_actual)
        
        win = tk.Toplevel(self.menu_ventana)
        win.title("Historial de Reservas - BIBLIOTECA CBTIS03")
        win.geometry("800x500")
        win.configure(bg=self.COLOR_FONDO)
        on_close = self._gestionar_ventana_hija(win) 
        
        header = tk.Frame(win, bg=self.COLOR_PRIMARIO, height=70)
        header.pack(fill="x")
        tk.Label(header, text="HISTORIAL DE RESERVAS", font=self.fuente_titulo, 
                 bg=self.COLOR_PRIMARIO, fg="white").pack(expand=True, pady=15)
        
        content = tk.Frame(win, bg=self.COLOR_FONDO, padx=20, pady=20)
        content.pack(fill="both", expand=True)
        
        if not historial:
            tk.Label(content, text="No hay historial de reservas.", 
                     font=self.fuente_normal, bg=self.COLOR_FONDO, fg="#666666").pack(expand=True)
        else:
            frame = tk.Frame(content, bg=self.COLOR_FONDO)
            frame.pack(fill="both", expand=True)
            
            scrollbar = ttk.Scrollbar(frame)
            scrollbar.pack(side="right", fill="y")
            
            tree = ttk.Treeview(frame, columns=("Lugar", "Inicio", "Fin", "Duración", "Completado"), 
                                show="headings", yscrollcommand=scrollbar.set)
            
            tree.heading("Lugar", text="Lugar")
            tree.heading("Inicio", text="Inicio")
            tree.heading("Fin", text="Fin")
            tree.heading("Duración", text="Duración (min)")
            tree.heading("Completado", text="Completado")
            
            tree.column("Lugar", width=100)
            tree.column("Inicio", width=150)
            tree.column("Fin", width=150)
            tree.column("Duración", width=100)
            tree.column("Completado", width=150)
            
            for h in historial:
                try:
                    inicio = datetime.fromisoformat(h["inicio"])
                    fin = datetime.fromisoformat(h["fin"])
                    completado = datetime.fromisoformat(h["fecha_completado"])
                    
                    tree.insert("", "end", values=(
                        h["lugar"].upper(),
                        inicio.strftime(DATE_FORMAT_DISPLAY),
                        fin.strftime(DATE_FORMAT_DISPLAY),
                        h["duracion"],
                        completado.strftime(DATE_FORMAT_DISPLAY)
                    ))
                except Exception:
                    tree.insert("", "end", values=(
                        h["lugar"].upper(), "Fecha inválida", "Fecha inválida",
                        h["duracion"], "Fecha inválida"
                    ))
                    
            tree.pack(side="left", fill="both", expand=True)
            scrollbar.config(command=tree.yview)
            
        tk.Button(content, text="Cerrar", command=on_close, 
                  bg=self.COLOR_TERCIARIO, fg="white", font=self.fuente_normal,
                  bd=0, padx=20, pady=8).pack(pady=10)

    def mostrar_datos_usuario(self):
        if not self.usuario_actual:
            self.mostrar_mensaje("Acceso Denegado", "Debes iniciar sesión para ver tus datos.", msg_type="aviso", parent=self.menu_ventana)
            return
            
        usuario_info = self.usuarios.get(self.usuario_actual, {})
        
        win = tk.Toplevel(self.menu_ventana)
        win.title("Mis Datos - BIBLIOTECA CBTIS03")
        win.geometry("550x450")
        win.configure(bg=self.COLOR_FONDO)
        win.resizable(False, False)
        on_close = self._gestionar_ventana_hija(win) 
        
        header = tk.Frame(win, bg=self.COLOR_PRIMARIO, height=70)
        header.pack(fill="x")
        tk.Label(header, text="MIS DATOS", font=self.fuente_titulo, 
                 bg=self.COLOR_PRIMARIO, fg="white").pack(expand=True, pady=15)
        
        content = tk.Frame(win, bg=self.COLOR_FONDO, padx=30, pady=20)
        content.pack(fill="both", expand=True)
        
        info_frame = tk.Frame(content, bg=self.COLOR_CARD, bd=1, relief="groove", padx=15, pady=15)
        info_frame.pack(fill="x", pady=(0, 20))
        
        tk.Label(info_frame, text="Información Actual", font=self.fuente_boton, 
                 bg=self.COLOR_CARD, fg=self.COLOR_PRIMARIO).pack(anchor="w", pady=(0, 10))
        
        tk.Label(info_frame, text=f"Usuario: {self.usuario_actual}", 
                 bg=self.COLOR_CARD, fg=self.COLOR_TEXTO_CLARO, font=self.fuente_normal).pack(anchor="w", pady=2)
        tk.Label(info_frame, text=f"Nombre: {usuario_info.get('nombre', '')}", 
                 bg=self.COLOR_CARD, fg=self.COLOR_TEXTO_CLARO, font=self.fuente_normal).pack(anchor="w", pady=2)
        
        btn_frame = tk.Frame(content, bg=self.COLOR_FONDO)
        btn_frame.pack(fill="x")
        
        tk.Button(btn_frame, text="✏️ Cambiar Nombre", bg=self.COLOR_SECUNDARIO, fg="white",
                  command=lambda: self._cambiar_nombre(win), font=self.fuente_normal, 
                  bd=0, padx=20, pady=10, width=20).pack(pady=8)
                  
        tk.Button(btn_frame, text="🔒 Cambiar Contraseña", bg=self.COLOR_AVISO, fg="white",
                  command=lambda: self._cambiar_contrasena(win), font=self.fuente_normal, 
                  bd=0, padx=20, pady=10, width=20).pack(pady=8)
                  
        tk.Button(btn_frame, text="📊 Estadísticas", bg=self.COLOR_EXITO, fg="white",
                  command=lambda: self._mostrar_estadisticas(win), font=self.fuente_normal, 
                  bd=0, padx=20, pady=10, width=20).pack(pady=8)
        
        tk.Button(content, text="Cerrar", command=on_close, 
                  bg=self.COLOR_TERCIARIO, fg="white", font=self.fuente_normal,
                  bd=0, padx=20, pady=8).pack(pady=(15,0))

    def _cambiar_nombre(self, parent_win):
        nuevo_nombre = simpledialog.askstring("Cambiar Nombre", "Nuevo nombre:", 
                                              parent=parent_win, 
                                              initialvalue=self.usuarios[self.usuario_actual]["nombre"])
        if nuevo_nombre and nuevo_nombre.strip():
            actualizar_usuario(self.usuario_actual, nombre=nuevo_nombre.strip())
            self.usuarios = obtener_usuarios()
            self.mostrar_mensaje("Éxito", "Tu nombre ha sido actualizado correctamente.", msg_type="exito", parent=parent_win)
            parent_win.destroy()
            self._actualizar_interfaz_suave()
            
    def _cambiar_contrasena(self, parent_win):
        contrasena_actual = simpledialog.askstring("Cambiar Contraseña", "Contraseña actual:", 
                                                   parent=parent_win, show="*")
        if not contrasena_actual: return
        
        if self.usuarios[self.usuario_actual]["hash"] != hash_contrasena(contrasena_actual):
            self.mostrar_mensaje("Error", "La contraseña actual es incorrecta.", msg_type="error", parent=parent_win)
            return
            
        nueva_contrasena = simpledialog.askstring("Cambiar Contraseña", "Nueva contraseña:", 
                                                  parent=parent_win, show="*")
        if not nueva_contrasena: return
        
        confirmar_contrasena = simpledialog.askstring("Cambiar Contraseña", "Confirmar nueva contraseña:", 
                                                      parent=parent_win, show="*")
        if not confirmar_contrasena: return
        
        if nueva_contrasena != confirmar_contrasena:
            self.mostrar_mensaje("Error", "Las nuevas contraseñas no coinciden.", msg_type="error", parent=parent_win)
            return
            
        actualizar_usuario(self.usuario_actual, hash_val=hash_contrasena(nueva_contrasena))
        self.usuarios = obtener_usuarios()
        self.mostrar_mensaje("Éxito", "Tu contraseña ha sido actualizada correctamente.", msg_type="exito", parent=parent_win)
        parent_win.destroy()
        
    # -----------------------------------------------------------------
    # --- FUNCIÓN MODIFICADA (REEMPLAZADA) ---
    # -----------------------------------------------------------------
    def _mostrar_estadisticas(self, parent_win):
        historial = obtener_historial_usuario(self.usuario_actual)
        reservas_activas = len([r for r in obtener_reservas() if r["usuario"] == self.usuario_actual])
        
        win = tk.Toplevel(parent_win)
        win.title("Estadísticas - BIBLIOTECA CBTIS03")
        win.geometry("700x790") # Un poco más alta para los gráficos
        win.configure(bg=self.COLOR_FONDO)
        win.resizable(False, False)
        on_close = self._gestionar_ventana_hija(win) 
        
        header = tk.Frame(win, bg=self.COLOR_PRIMARIO, height=60)
        header.pack(fill="x")
        tk.Label(header, text="ESTADÍSTICAS", font=self.fuente_titulo, 
                 bg=self.COLOR_PRIMARIO, fg="white").pack(expand=True)
        
        content = tk.Frame(win, bg=self.COLOR_FONDO, padx=20, pady=20)
        content.pack(fill="both", expand=True)

        # --- 1. Frame para Tarjetas de Estadísticas (Stat Cards) ---
        cards_frame = tk.Frame(content, bg=self.COLOR_FONDO)
        cards_frame.pack(fill="x", pady=(0, 20))
        cards_frame.columnconfigure(0, weight=1)
        cards_frame.columnconfigure(1, weight=1)
        cards_frame.columnconfigure(2, weight=1)

        # Función de ayuda para crear las tarjetas
        def _crear_stat_card(parent, titulo, valor_str, icono, color_bg, col):
            card = tk.Frame(parent, bg=color_bg, bd=1, relief="solid", 
                            highlightbackground="#CCC", highlightthickness=1)
            card.grid(row=0, column=col, sticky="nsew", padx=5, pady=5)
            
            tk.Label(card, text=icono, font=("Segoe UI Emoji", 24), bg=color_bg, fg="white").pack(pady=(15, 5))
            tk.Label(card, text=valor_str, font=self.fuente_titulo, bg=color_bg, fg="white").pack(pady=(0, 5))
            tk.Label(card, text=titulo, font=self.fuente_normal, bg=color_bg, fg="white").pack(pady=(0, 15))

        # Crear las 3 tarjetas
        _crear_stat_card(cards_frame, "Activas", str(reservas_activas), "📊", self.COLOR_SECUNDARIO, 0)
        _crear_stat_card(cards_frame, "Completadas", str(len(historial)), "✅", self.COLOR_EXITO, 1)
        
        total_minutos = 0
        if historial:
            total_minutos = sum(h["duracion"] for h in historial)
        _crear_stat_card(cards_frame, "Minutos Totales", str(total_minutos), "⏰", self.COLOR_AVISO, 2)


        # --- 2. Frame para Gráfico de Barras (Lugares Más Usados) ---
        chart_frame = tk.Frame(content, bg=self.COLOR_CARD, bd=1, relief="solid", padx=20, pady=20,
                               highlightbackground="#CCC", highlightthickness=1)
        chart_frame.pack(fill="both", expand=True)

        tk.Label(chart_frame, text="Lugares Más Utilizados", 
                 bg=self.COLOR_CARD, fg=self.COLOR_PRIMARIO, font=self.fuente_boton).pack(anchor="w", pady=(0, 15))

        if not historial:
            tk.Label(chart_frame, text="No hay datos de historial aún.", 
                     bg=self.COLOR_CARD, fg=self.COLOR_TEXTO_CLARO, font=self.fuente_normal).pack(anchor="w", pady=8)
        else:
            lugares_counter = Counter(h["lugar"] for h in historial)
            if not lugares_counter:
                tk.Label(chart_frame, text="No hay datos de lugares aún.", 
                         bg=self.COLOR_CARD, fg=self.COLOR_TEXTO_CLARO, font=self.fuente_normal).pack(anchor="w", pady=8)
            else:
                top_5_lugares = lugares_counter.most_common(5)
                max_value = top_5_lugares[0][1] if top_5_lugares else 0

                # Estilo para la barra de progreso
                s = ttk.Style()
                s.configure("Estadisticas.Horizontal.TProgressbar", 
                            troughcolor=self.COLOR_FONDO, 
                            background=self.COLOR_SECUNDARIO)

                for lugar, count in top_5_lugares:
                    bar_frame = tk.Frame(chart_frame, bg=self.COLOR_CARD)
                    bar_frame.pack(fill="x", pady=(8, 0))
                    
                    label_text = f"{lugar.upper()} ({count} veces)"
                    tk.Label(bar_frame, text=label_text, 
                             bg=self.COLOR_CARD, fg=self.COLOR_TEXTO, font=self.fuente_normal).pack(anchor="w")
                    
                    # Usamos Progressbar como un gráfico de barras
                    bar = ttk.Progressbar(bar_frame, orient="horizontal", 
                                          length=100, # El tamaño se ajusta con fill="x"
                                          mode="determinate", 
                                          maximum=max_value, 
                                          value=count,
                                          style="Estadisticas.Horizontal.TProgressbar")
                    bar.pack(fill="x", pady=(2,0))

        # --- Botón de Cerrar ---
        tk.Button(content, text="Cerrar", command=on_close, 
                  bg=self.COLOR_TERCIARIO, fg="white", font=self.fuente_normal,
                  bd=0, padx=20, pady=8).pack(pady=(20,0))
    # -----------------------------------------------------------------
    # --- FIN DE LA FUNCIÓN MODIFICADA ---
    # -----------------------------------------------------------------

    def dialogo_reservar(self):
        self._reservar_y_actualizar()
        
    def solicitar_mas_tiempo(self):
        if not self.usuario_actual:
            self.mostrar_mensaje("Acceso Denegado", "Debes iniciar sesión para extender tu tiempo.", msg_type="aviso", parent=self.menu_ventana)
            return
            
        reservas = obtener_reservas()
        reservas, cambiado = limpiar_reservas_expiradas_lista(reservas)
        if cambiado:
            reservas = obtener_reservas()
            
        propias = [r for r in reservas if r["usuario"] == self.usuario_actual]
        
        if not propias:
            self.mostrar_mensaje("Sin Reservas", "No tienes reservas activas para extender.", msg_type="info", parent=self.menu_ventana)
            return
            
        dialogo = DialogoExtenderTiempo(self.menu_ventana, propias, self.DURACION_MAX_MINUTOS, 
                                        self.fuente_titulo, self.fuente_normal, self.fuente_boton,
                                        app_parent=self)
        resultado = dialogo.resultado
        
        if resultado:
            res_id, tiempo_adicional = resultado
            try:
                reserva = next((r for r in propias if r["id"] == res_id), None)
                if not reserva:
                    self.mostrar_mensaje("Error", "No se encontró la reserva seleccionada.", msg_type="error", parent=self.menu_ventana)
                    return
                    
                inicio = datetime.fromisoformat(reserva["inicio"])
                duracion_actual = int(reserva.get("duracion", 0))
                nueva_duracion = duracion_actual + tiempo_adicional
                
                actualizar_duracion_por_id(res_id, nueva_duracion)
                nuevo_fin = inicio + timedelta(minutes=nueva_duracion)
                
                self.mostrar_mensaje("¡Extendido!",
                                     f"✅ Reserva extendida exitosamente!\n\n"
                                     f"🏠 Lugar: {reserva['lugar'].upper()}\n"
                                     f"⏰ Nuevo fin: {nuevo_fin.strftime(DATE_FORMAT_DISPLAY)}\n"
                                     f"⏱️ Tiempo adicional: +{tiempo_adicional} minutos",
                                     msg_type="exito", parent=self.menu_ventana)
                self._actualizar_interfaz_suave()
                
            except Exception as e:
                self.mostrar_mensaje("Error", f"No se pudo extender la reserva: {str(e)}", msg_type="error", parent=self.menu_ventana)
                
    def marcar_ya_acabe(self):
        if not self.usuario_actual:
            self.mostrar_mensaje("Acceso Denegado", "Debes iniciar sesión.", msg_type="aviso", parent=self.menu_ventana)
            return
        
        reservas = obtener_reservas()
        reservas, cambiado = limpiar_reservas_expiradas_lista(reservas)
        if cambiado:
            reservas = obtener_reservas()
            
        propias = [r for r in reservas if r["usuario"] == self.usuario_actual]
        
        if not propias:
            self.mostrar_mensaje("Sin Reservas", "No tienes reservas activas para finalizar.", msg_type="info", parent=self.menu_ventana)
            return

        dialogo = DialogoFinalizarReserva(self.menu_ventana, propias,
                                          self.fuente_titulo, self.fuente_normal, self.fuente_boton,
                                          app_parent=self)
        
        elegida = dialogo.resultado 
        
        if not elegida:
            return 

        try:
            inicio = datetime.fromisoformat(elegida["inicio"])
            fin = inicio + timedelta(minutes=int(elegida.get("duracion", 0)))
            agregar_al_historial(elegida["usuario"], elegida["lugar"], elegida["inicio"], fin.isoformat(), elegida["duracion"])
        except Exception:
            pass 
            
        eliminar_reserva_por_id(elegida["id"])
        self.mostrar_mensaje("¡Lugar Liberado!", f"Reserva de {elegida['lugar'].upper()} finalizada. ¡Gracias!", msg_type="exito", parent=self.menu_ventana)
        self._actualizar_interfaz_suave()

    def mostrar_eventos_ventana(self):
        eventos = obtener_eventos()
        
        win = tk.Toplevel(self.menu_ventana)
        win.title("Eventos - BIBLIOTECA CBTIS03")
        win.geometry("650x450")
        win.configure(bg=self.COLOR_FONDO)
        on_close = self._gestionar_ventana_hija(win)
        
        header = tk.Frame(win, bg=self.COLOR_PRIMARIO, height=70)
        header.pack(fill="x")
        tk.Label(header, text="EVENTOS", font=self.fuente_titulo, 
                 bg=self.COLOR_PRIMARIO, fg="white").pack(expand=True, pady=15)
        
        content = tk.Frame(win, bg=self.COLOR_FONDO, padx=20, pady=20)
        content.pack(fill="both", expand=True)
        
        if not eventos:
            tk.Label(content, text="No hay eventos programados.", 
                     font=self.fuente_normal, bg=self.COLOR_FONDO, fg="#666666").pack(expand=True)
        else:
            frame_container = tk.Frame(content, bg=self.COLOR_FONDO)
            frame_container.pack(fill="both", expand=True)
            
            canvas = tk.Canvas(frame_container, bg=self.COLOR_FONDO, highlightthickness=0)
            scrollbar = ttk.Scrollbar(frame_container, orient="vertical", command=canvas.yview)
            eventos_frame = tk.Frame(canvas, bg=self.COLOR_FONDO)
            
            eventos_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas.create_window((0, 0), window=eventos_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            for i, ev in enumerate(eventos):
                color_card = self.COLOR_CARD
                card = tk.Frame(eventos_frame, bg=color_card, bd=1, relief="raised", padx=15, pady=12)
                card.pack(fill="x", pady=6, padx=5)
                
                try:
                    inicio = datetime.fromisoformat(ev["inicio"])
                    texto_titulo = f"📅 {inicio.strftime(DATE_FORMAT_DISPLAY)} — {ev['titulo']}"
                    texto_desc = f"  {ev.get('descripcion', '')}"
                except Exception:
                    texto_titulo = f"📅 {ev['inicio']} — {ev['titulo']}"
                    texto_desc = f"  {ev.get('descripcion', '')}"
                    
                title_frame = tk.Frame(card, bg=color_card)
                title_frame.pack(fill="x", pady=(0, 5))
                
                tk.Label(title_frame, text=texto_titulo, anchor="w", justify="left",
                         font=self.fuente_boton, bg=color_card, fg=self.COLOR_PRIMARIO).pack(side="left", fill="x", expand=True)
                         
                if texto_desc.strip():
                    tk.Label(card, text=texto_desc, anchor="w", justify="left", wraplength=500,
                             font=self.fuente_normal, bg=color_card, fg=self.COLOR_TEXTO_CLARO).pack(fill="x", anchor="w", pady=(0, 5))
                             
                if self.usuario_actual == "admin":
                    tk.Button(card, text="🗑️ Borrar Evento", bg=self.COLOR_TERCIARIO, fg="white",
                              command=lambda e_id=ev["id"]: self._borrar_evento(e_id, win),
                              font=self.fuente_normal, bd=0, padx=10, pady=4).pack(anchor="center", pady=(5,0))
                              
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            
        botones = tk.Frame(content, bg=self.COLOR_FONDO)
        botones.pack(fill="x", pady=(15, 0))
        
        tk.Button(botones, text="🔄 Refrescar", command=lambda: [on_close(), self.mostrar_eventos_ventana()], 
                  bg=self.COLOR_SECUNDARIO, fg="white", bd=0, font=self.fuente_normal).pack(side="left", padx=6)
                  
        if self.usuario_actual == "admin":
            tk.Button(botones, text="➕ Agregar evento", command=lambda: self.agregar_evento_dialog(win), 
                      bg=self.COLOR_EXITO, fg="white", bd=0, font=self.fuente_normal).pack(side="left", padx=6)
                      
        tk.Button(botones, text="❌ Cerrar", command=on_close, 
                  bg=self.COLOR_TERCIARIO, fg="white", bd=0, font=self.fuente_normal).pack(side="right", padx=6)

    def _borrar_evento(self, evento_id, parent_win):
        if self.usuario_actual != "admin":
            self.mostrar_mensaje("Permiso Denegado", "Solo los administradores pueden borrar eventos.", msg_type="aviso", parent=parent_win)
            return
            
        confirmar = messagebox.askyesno("Confirmar borrado", 
                                        "¿Estás seguro de que quieres borrar este evento? Esta acción no se puede deshacer.",
                                        parent=parent_win)
        if confirmar:
            try:
                eliminar_evento_por_id(evento_id)
                self.mostrar_mensaje("Evento Borrado", "El evento ha sido borrado exitosamente.", msg_type="exito", parent=parent_win)
                parent_win.destroy()
                self.mostrar_eventos_ventana()
            except Exception as e:
                self.mostrar_mensaje("Error", f"No se pudo borrar el evento: {str(e)}", msg_type="error", parent=parent_win)
                
    def agregar_evento_dialog(self, parent):
        dialogo = DialogoAgregarEvento(parent, app_parent=self)
        resultado = dialogo.resultado
        
        if resultado:
            try:
                titulo, descripcion, inicio_iso = resultado
                agregar_evento(titulo, descripcion, inicio_iso)
                self.mostrar_mensaje("Evento Creado", "El evento ha sido agregado exitosamente.", msg_type="exito", parent=parent)
                parent.destroy()
                self.mostrar_eventos_ventana()
            except Exception as e:
                self.mostrar_mensaje("Error", f"No se pudo guardar el evento: {str(e)}", msg_type="error", parent=parent)

if __name__ == "__main__":
    app = AplicacionGUI()
    app.mainloop()