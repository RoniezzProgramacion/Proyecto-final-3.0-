import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
import os
import sys
import traceback

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.lib.units import cm
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_RIGHT, TA_CENTER
    from reportlab.platypus import (
        SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
    )
except ImportError:
    tk.Tk().withdraw()
    messagebox.showerror(
        "Falta una librería",
        "No se encontró la librería 'reportlab', necesaria para generar "
        "las facturas en PDF.\n\n"
        "Ábre una terminal y ejecuta:\n\n"
        "    pip install reportlab\n\n"
        "y vuelve a abrir el programa."
    )
    sys.exit(1)


# ============================================================
# CONFIGURACION
# ============================================================

IVA = 0.19

# Carpeta donde se guardan las facturas.
# Se usa la carpeta de documentos del usuario en vez de la carpeta
# del script, porque esa carpeta casi siempre tiene permisos de
# escritura (la carpeta del .py puede estar protegida, sincronizada
# con OneDrive, o de solo lectura si el programa fue instalado).
CARPETA_FACTURAS = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "Facturas"
)
# Nombre del negocio y logo que aparecen en el encabezado de la factura.
# Si LOGO_PATH no existe, la factura se genera igual mostrando solo el
# nombre del negocio (no lanza error).
NOMBRE_NEGOCIO = "Sistema de Inventario y Ventas"
LOGO_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "logo.png"
)

COLORES = {
    "fondo":        "#eef1f5",
    "tarjeta":      "#ffffff",
    "primario":     "#1e3a5f",
    "primario_2":   "#274b73",
    "acento":       "#2563eb",
    "acento_hover": "#1d4ed8",
    "exito":        "#16a34a",
    "exito_hover":  "#15803d",
    "peligro":      "#dc2626",
    "peligro_hover":"#b91c1c",
    "texto":        "#1f2937",
    "texto_suave":  "#6b7280",
    "borde":        "#d9dee5",
}

FUENTE_BASE = ("Segoe UI", 10)
FUENTE_TITULO = ("Segoe UI", 20, "bold")
FUENTE_SUBTITULO = ("Segoe UI", 12, "bold")
FUENTE_TOTAL = ("Segoe UI", 16, "bold")

inventario = [
    {"id": 1, "nombre": "Camiseta", "precio": 30000, "cantidad": 10},
    {"id": 2, "nombre": "Pantalon", "precio": 60000, "cantidad": 8},
    {"id": 3, "nombre": "Zapatos", "precio": 120000, "cantidad": 5},
]

carrito = []
numero_factura = 1


# ============================================================
# UTILIDADES
# ============================================================

def formato_dinero(numero):
    return "{:,.0f}".format(numero).replace(",", ".")


def formatear_numero_factura(numero):
    """Convierte 1 -> '0001', 23 -> '0023', etc."""
    return "{:04d}".format(numero)


def inicializar_numero_factura():
    """
    Usa la librería os para revisar la carpeta de facturas y calcular
    el siguiente consecutivo a partir de los PDF ya generados
    (Factura_0001.pdf, Factura_0002.pdf, ...). Así el consecutivo no
    se reinicia en 1 cada vez que se vuelve a abrir el programa.
    """
    os.makedirs(CARPETA_FACTURAS, exist_ok=True)

    numeros_existentes = []
    for nombre_archivo in os.listdir(CARPETA_FACTURAS):
        if nombre_archivo.startswith("Factura_") and nombre_archivo.endswith(".pdf"):
            parte_numero = nombre_archivo.replace("Factura_", "").replace(".pdf", "")
            if parte_numero.isdigit():
                numeros_existentes.append(int(parte_numero))

    return max(numeros_existentes) + 1 if numeros_existentes else 1


def boton_estilizado(padre, texto, comando, color, color_hover, ancho=None, alto_pad=10):
    """Crea un botón con esquinas planas pero look moderno (hover incluido)."""
    btn = tk.Button(
        padre,
        text=texto,
        command=comando,
        bg=color,
        fg="white",
        activebackground=color_hover,
        activeforeground="white",
        font=("Segoe UI", 10, "bold"),
        relief="flat",
        bd=0,
        cursor="hand2",
        padx=14,
        pady=alto_pad,
    )
    if ancho:
        btn.config(width=ancho)

    def on_enter(_e):
        btn.config(bg=color_hover)

    def on_leave(_e):
        btn.config(bg=color)

    btn.bind("<Enter>", on_enter)
    btn.bind("<Leave>", on_leave)
    return btn


def tarjeta(padre, **kwargs):
    marco = tk.Frame(padre, bg=COLORES["tarjeta"], highlightbackground=COLORES["borde"],
                      highlightthickness=1, **kwargs)
    return marco


# ============================================================
# INVENTARIO: MOSTRAR
# ============================================================

def mostrar_inventario():
    for fila in tabla_inventario.get_children():
        tabla_inventario.delete(fila)

    for producto in inventario:
        tabla_inventario.insert(
            "", tk.END,
            values=(
                producto["id"],
                producto["nombre"],
                "$" + formato_dinero(producto["precio"]),
                producto["cantidad"],
            )
        )


def al_seleccionar_inventario(_evento=None):
    seleccion = tabla_inventario.selection()
    if not seleccion:
        return
    valores = tabla_inventario.item(seleccion[0], "values")
    entrada_id_modificar.delete(0, tk.END)
    entrada_id_modificar.insert(0, valores[0])
    entrada_id_eliminar.delete(0, tk.END)
    entrada_id_eliminar.insert(0, valores[0])
    entrada_id_venta.delete(0, tk.END)
    entrada_id_venta.insert(0, valores[0])


# ============================================================
# AGREGAR PRODUCTO
# ============================================================

def agregar_producto():
    nombre = entrada_nombre.get().strip()
    precio = entrada_precio.get().strip()
    cantidad = entrada_cantidad.get().strip()

    if nombre == "" or precio == "" or cantidad == "":
        messagebox.showwarning("Advertencia", "Complete todos los campos.")
        return

    try:
        precio = float(precio)
        cantidad = int(cantidad)
    except ValueError:
        messagebox.showerror("Error", "El precio debe ser un número y la cantidad un entero.")
        return

    if precio <= 0 or cantidad <= 0:
        messagebox.showwarning("Advertencia", "El precio y la cantidad deben ser mayores que cero.")
        return

    nuevo_id = 1 if len(inventario) == 0 else max(p["id"] for p in inventario) + 1

    inventario.append({
        "id": nuevo_id,
        "nombre": nombre,
        "precio": precio,
        "cantidad": cantidad,
    })

    entrada_nombre.delete(0, tk.END)
    entrada_precio.delete(0, tk.END)
    entrada_cantidad.delete(0, tk.END)

    mostrar_inventario()
    messagebox.showinfo("Correcto", "Producto agregado correctamente.")


# ============================================================
# MODIFICAR PRODUCTO
# ============================================================

def modificar_producto():
    id_texto = entrada_id_modificar.get().strip()

    if id_texto == "":
        messagebox.showwarning("Advertencia", "Ingrese el ID del producto (o selecciónelo en la tabla).")
        return

    try:
        id_producto = int(id_texto)
    except ValueError:
        messagebox.showerror("Error", "El ID debe ser un número.")
        return

    producto_encontrado = next((p for p in inventario if p["id"] == id_producto), None)

    if producto_encontrado is None:
        messagebox.showwarning("Aviso", "No existe un producto con ese ID.")
        return

    ventana_modificar = tk.Toplevel(ventana)
    ventana_modificar.title("Modificar producto")
    ventana_modificar.geometry("380x420")
    ventana_modificar.configure(bg=COLORES["fondo"])
    ventana_modificar.resizable(False, False)

    tk.Label(
        ventana_modificar, text="MODIFICAR PRODUCTO", font=FUENTE_SUBTITULO,
        bg=COLORES["fondo"], fg=COLORES["primario"]
    ).pack(pady=(20, 15))

    contenedor = tarjeta(ventana_modificar, padx=20, pady=20)
    contenedor.pack(padx=20, fill="both", expand=True)

    def campo(etiqueta, valor_inicial):
        tk.Label(contenedor, text=etiqueta, font=FUENTE_BASE, bg=COLORES["tarjeta"],
                  fg=COLORES["texto_suave"]).pack(anchor="w", pady=(10, 2))
        entrada = tk.Entry(contenedor, font=FUENTE_BASE, relief="flat",
                            highlightthickness=1, highlightbackground=COLORES["borde"],
                            highlightcolor=COLORES["acento"])
        entrada.pack(fill="x", ipady=6)
        entrada.insert(0, valor_inicial)
        return entrada

    nombre_modificar = campo("Nombre", producto_encontrado["nombre"])
    precio_modificar = campo("Precio", str(producto_encontrado["precio"]))
    cantidad_modificar = campo("Cantidad", str(producto_encontrado["cantidad"]))

    def guardar_cambios():
        nuevo_nombre = nombre_modificar.get().strip()
        nuevo_precio = precio_modificar.get().strip()
        nueva_cantidad = cantidad_modificar.get().strip()

        if nuevo_nombre == "" or nuevo_precio == "" or nueva_cantidad == "":
            messagebox.showwarning("Advertencia", "Complete todos los campos.")
            return

        try:
            nuevo_precio = float(nuevo_precio)
            nueva_cantidad = int(nueva_cantidad)
        except ValueError:
            messagebox.showerror("Error", "Precio y cantidad deben ser números.")
            return

        if nuevo_precio <= 0:
            messagebox.showwarning("Advertencia", "El precio debe ser mayor que cero.")
            return

        if nueva_cantidad < 0:
            messagebox.showwarning("Advertencia", "La cantidad no puede ser negativa.")
            return

        producto_encontrado["nombre"] = nuevo_nombre
        producto_encontrado["precio"] = nuevo_precio
        producto_encontrado["cantidad"] = nueva_cantidad

        mostrar_inventario()
        entrada_id_modificar.delete(0, tk.END)
        ventana_modificar.destroy()
        messagebox.showinfo("Correcto", "Producto modificado correctamente.")

    boton_estilizado(
        contenedor, "GUARDAR CAMBIOS", guardar_cambios,
        COLORES["exito"], COLORES["exito_hover"]
    ).pack(pady=25, fill="x")


# ============================================================
# ELIMINAR PRODUCTO
# ============================================================

def eliminar_producto():
    id_texto = entrada_id_eliminar.get().strip()

    if id_texto == "":
        messagebox.showwarning("Advertencia", "Ingrese el ID del producto.")
        return

    try:
        id_producto = int(id_texto)
    except ValueError:
        messagebox.showerror("Error", "El ID debe ser un número.")
        return

    for producto in inventario:
        if producto["id"] == id_producto:
            confirmar = messagebox.askyesno(
                "Confirmar eliminación",
                "¿Está seguro de eliminar " + producto["nombre"] + "?"
            )
            if confirmar:
                inventario.remove(producto)

                for producto_carrito in carrito[:]:
                    if producto_carrito["id"] == id_producto:
                        carrito.remove(producto_carrito)

                mostrar_inventario()
                mostrar_carrito()
                entrada_id_eliminar.delete(0, tk.END)
                messagebox.showinfo("Correcto", "Producto eliminado correctamente.")
            return

    messagebox.showwarning("Aviso", "No existe un producto con ese ID.")


# ============================================================
# AGREGAR AL CARRITO
# ============================================================

def agregar_al_carrito():
    id_texto = entrada_id_venta.get().strip()
    cantidad_texto = entrada_cantidad_venta.get().strip()

    if id_texto == "" or cantidad_texto == "":
        messagebox.showwarning("Advertencia", "Ingrese el ID y la cantidad.")
        return

    try:
        id_producto = int(id_texto)
        cantidad = int(cantidad_texto)
    except ValueError:
        messagebox.showerror("Error", "El ID y la cantidad deben ser números.")
        return

    if cantidad <= 0:
        messagebox.showwarning("Advertencia", "La cantidad debe ser mayor que cero.")
        return

    producto_encontrado = next((p for p in inventario if p["id"] == id_producto), None)

    if producto_encontrado is None:
        messagebox.showwarning("Aviso", "No existe un producto con ese ID.")
        return

    cantidad_en_carrito = sum(p["cantidad"] for p in carrito if p["id"] == id_producto)

    if cantidad_en_carrito + cantidad > producto_encontrado["cantidad"]:
        messagebox.showwarning("Inventario insuficiente", "No hay suficiente cantidad disponible.")
        return

    carrito.append({
        "id": producto_encontrado["id"],
        "nombre": producto_encontrado["nombre"],
        "precio": producto_encontrado["precio"],
        "cantidad": cantidad,
    })

    entrada_id_venta.delete(0, tk.END)
    entrada_cantidad_venta.delete(0, tk.END)

    mostrar_carrito()


# ============================================================
# MOSTRAR CARRITO
# ============================================================

def mostrar_carrito():
    for fila in tabla_carrito.get_children():
        tabla_carrito.delete(fila)

    for producto in carrito:
        subtotal_producto = producto["precio"] * producto["cantidad"]
        tabla_carrito.insert(
            "", tk.END,
            values=(
                producto["id"],
                producto["nombre"],
                producto["cantidad"],
                "$" + formato_dinero(producto["precio"]),
                "$" + formato_dinero(subtotal_producto),
            )
        )

    calcular_totales()


def al_seleccionar_carrito(_evento=None):
    seleccion = tabla_carrito.selection()
    if not seleccion:
        return
    valores = tabla_carrito.item(seleccion[0], "values")
    entrada_id_quitar.delete(0, tk.END)
    entrada_id_quitar.insert(0, valores[0])


# ============================================================
# QUITAR DEL CARRITO
# ============================================================

def quitar_del_carrito():
    id_texto = entrada_id_quitar.get().strip()

    if id_texto == "":
        messagebox.showwarning("Advertencia", "Ingrese el ID del producto.")
        return

    try:
        id_producto = int(id_texto)
    except ValueError:
        messagebox.showerror("Error", "El ID debe ser un número.")
        return

    for producto in carrito:
        if producto["id"] == id_producto:
            carrito.remove(producto)
            entrada_id_quitar.delete(0, tk.END)
            mostrar_carrito()
            return

    messagebox.showwarning("Aviso", "Ese producto no esta en el carrito.")


# ============================================================
# CALCULAR DESCUENTO E IVA
# ============================================================

def calcular_totales():
    subtotal = sum(p["precio"] * p["cantidad"] for p in carrito)

    try:
        porcentaje_descuento = float(entrada_descuento.get())
    except ValueError:
        porcentaje_descuento = 0

    porcentaje_descuento = max(0, min(100, porcentaje_descuento))

    descuento = subtotal * porcentaje_descuento / 100
    subtotal_con_descuento = subtotal - descuento
    iva = subtotal_con_descuento * IVA
    total = subtotal_con_descuento + iva

    etiqueta_subtotal.config(text="Subtotal: $" + formato_dinero(subtotal))
    etiqueta_descuento.config(text="Descuento: $" + formato_dinero(descuento))
    etiqueta_iva.config(text="IVA 19%: $" + formato_dinero(iva))
    etiqueta_total.config(text="TOTAL A PAGAR: $" + formato_dinero(total))


# ============================================================
# GENERAR FACTURA PDF
# ============================================================

def generar_factura_pdf(numero, subtotal, descuento, porcentaje_descuento, iva, total):
    """
    Genera la factura de la venta actual en PDF con ReportLab
    (nombre del negocio, logo, número consecutivo, fecha y hora,
    productos, cantidades, precios unitarios, subtotal, descuento,
    IVA y total) y la guarda en CARPETA_FACTURAS como Factura_0001.pdf,
    Factura_0002.pdf, etc. Se crea la carpeta con os si no existe.
    """
    os.makedirs(CARPETA_FACTURAS, exist_ok=True)

    numero_formateado = formatear_numero_factura(numero)
    nombre_archivo = "Factura_" + numero_formateado + ".pdf"
    ruta = os.path.join(CARPETA_FACTURAS, nombre_archivo)

    doc = SimpleDocTemplate(
        ruta, pagesize=letter,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
    )

    estilos = getSampleStyleSheet()
    estilo_titulo = ParagraphStyle(
        "TituloNegocio", parent=estilos["Heading1"], fontSize=18,
        textColor=colors.HexColor(COLORES["primario"]), spaceAfter=2,
    )
    estilo_normal = estilos["Normal"]
    estilo_derecha = ParagraphStyle("Derecha", parent=estilos["Normal"], alignment=TA_RIGHT)
    estilo_centrado = ParagraphStyle("Centrado", parent=estilos["Normal"], alignment=TA_CENTER)

    elementos = []

    # ENCABEZADO: logo (si existe) + nombre del negocio
    texto_negocio = [Paragraph(NOMBRE_NEGOCIO, estilo_titulo)]
    if os.path.exists(LOGO_PATH):
        logo = Image(LOGO_PATH, width=3 * cm, height=3 * cm)
        tabla_encabezado = Table([[logo, texto_negocio]], colWidths=[3.5 * cm, 13 * cm])
        tabla_encabezado.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        elementos.append(tabla_encabezado)
    else:
        elementos.extend(texto_negocio)

    elementos.append(Spacer(1, 0.5 * cm))

    # NÚMERO DE FACTURA Y FECHA/HORA
    fecha_actual = datetime.now()
    datos_factura = [[
        Paragraph("<b>Factura N.&#176; " + numero_formateado + "</b>", estilo_normal),
        Paragraph(
            "<b>Fecha y hora:</b> " + fecha_actual.strftime("%d/%m/%Y %H:%M:%S"),
            estilo_derecha
        ),
    ]]
    tabla_datos = Table(datos_factura, colWidths=[8.25 * cm, 8.25 * cm])
    elementos.append(tabla_datos)
    elementos.append(Spacer(1, 0.5 * cm))

    # TABLA DE PRODUCTOS
    filas = [["Producto", "Cantidad", "Precio unitario", "Subtotal"]]
    for producto in carrito:
        subtotal_producto = producto["precio"] * producto["cantidad"]
        filas.append([
            producto["nombre"],
            str(producto["cantidad"]),
            "$" + formato_dinero(producto["precio"]),
            "$" + formato_dinero(subtotal_producto),
        ])

    tabla_productos = Table(filas, colWidths=[7 * cm, 2.5 * cm, 3.5 * cm, 3.5 * cm])
    tabla_productos.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(COLORES["primario"])),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F2F2")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    elementos.append(tabla_productos)
    elementos.append(Spacer(1, 0.5 * cm))

    # TOTALES: subtotal, descuento (si hay), IVA y total final
    filas_totales = [["Subtotal:", "$" + formato_dinero(subtotal)]]
    if descuento:
        filas_totales.append([
            "Descuento (" + str(porcentaje_descuento) + "%):",
            "- $" + formato_dinero(descuento),
        ])
    filas_totales.append(["IVA 19%:", "$" + formato_dinero(iva)])
    filas_totales.append(["TOTAL A PAGAR:", "$" + formato_dinero(total)])

    tabla_totales = Table(filas_totales, colWidths=[13 * cm, 3.5 * cm])
    tabla_totales.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, -1), (-1, -1), 12),
        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
        ("TOPPADDING", (0, -1), (-1, -1), 6),
    ]))
    elementos.append(tabla_totales)
    elementos.append(Spacer(1, 1 * cm))
    elementos.append(Paragraph("Gracias por su compra.", estilo_centrado))

    doc.build(elementos)

    return ruta


# ============================================================
# CONFIRMAR VENTA Y PAGAR
# ============================================================

def confirmar_venta():
    global numero_factura

    if len(carrito) == 0:
        messagebox.showwarning("Carrito vacio", "Primero debe agregar un producto al carrito.")
        return

    subtotal = sum(p["precio"] * p["cantidad"] for p in carrito)

    try:
        porcentaje_descuento = float(entrada_descuento.get())
    except ValueError:
        porcentaje_descuento = 0

    porcentaje_descuento = max(0, min(100, porcentaje_descuento))

    descuento = subtotal * porcentaje_descuento / 100
    subtotal_con_descuento = subtotal - descuento
    iva = subtotal_con_descuento * IVA
    total = subtotal_con_descuento + iva

    mensaje = (
        "¿Desea confirmar la venta?\n\n"
        "Subtotal: $" + formato_dinero(subtotal) + "\n"
        "Descuento: $" + formato_dinero(descuento) + "\n"
        "IVA 19%: $" + formato_dinero(iva) + "\n"
        "TOTAL A PAGAR: $" + formato_dinero(total)
    )

    if not messagebox.askyesno("CONFIRMAR PAGO", mensaje):
        return

    # Verificar inventario otra vez (por si cambió entre que se
    # agregó al carrito y se confirmó el pago)
    for producto_carrito in carrito:
        for producto in inventario:
            if producto["id"] == producto_carrito["id"]:
                if producto_carrito["cantidad"] > producto["cantidad"]:
                    messagebox.showerror(
                        "Error",
                        "No hay suficiente inventario para " + producto["nombre"]
                    )
                    return

    # Generar factura PDF
    try:
        ruta_factura = generar_factura_pdf(
            numero_factura, subtotal, descuento, porcentaje_descuento, iva, total
        )
    except Exception:
        detalle = traceback.format_exc()
        print(detalle)  # queda en la consola para depurar
        messagebox.showerror(
            "No se pudo generar la factura PDF",
            "Ocurrió un error al generar el PDF. Detalle técnico:\n\n" + detalle
        )
        return

    # Actualizar inventario
    for producto_carrito in carrito:
        for producto in inventario:
            if producto["id"] == producto_carrito["id"]:
                producto["cantidad"] -= producto_carrito["cantidad"]

    messagebox.showinfo(
        "VENTA REALIZADA",
        "¡Venta realizada correctamente!\n\n"
        "Factura No: " + formatear_numero_factura(numero_factura) + "\n"
        "Fecha: " + datetime.now().strftime("%d/%m/%Y %H:%M:%S") + "\n"
        "Total pagado: $" + formato_dinero(total) + "\n\n"
        "Factura PDF guardada en:\n" + ruta_factura
    )

    numero_factura += 1
    carrito.clear()

    entrada_descuento.delete(0, tk.END)
    entrada_descuento.insert(0, "0")

    mostrar_carrito()
    mostrar_inventario()


# ============================================================
# VENTANA PRINCIPAL
# ============================================================

ventana = tk.Tk()
ventana.title("Sistema de Inventario y Ventas")
ventana.geometry("1150x800")
ventana.minsize(950, 700)
ventana.configure(bg=COLORES["fondo"])

estilo = ttk.Style(ventana)
estilo.theme_use("clam")

estilo.configure(
    "Treeview",
    background=COLORES["tarjeta"],
    fieldbackground=COLORES["tarjeta"],
    foreground=COLORES["texto"],
    rowheight=28,
    font=FUENTE_BASE,
    borderwidth=0,
)
estilo.configure(
    "Treeview.Heading",
    background=COLORES["primario"],
    foreground="white",
    font=("Segoe UI", 10, "bold"),
    relief="flat",
)
estilo.map("Treeview.Heading", background=[("active", COLORES["primario_2"])])
estilo.map("Treeview", background=[("selected", COLORES["acento"])],
           foreground=[("selected", "white")])

estilo.configure("TNotebook", background=COLORES["fondo"], borderwidth=0)
estilo.configure(
    "TNotebook.Tab",
    background=COLORES["fondo"],
    foreground=COLORES["texto_suave"],
    font=("Segoe UI", 11, "bold"),
    padding=(18, 10),
    borderwidth=0,
)
estilo.map(
    "TNotebook.Tab",
    background=[("selected", COLORES["tarjeta"])],
    foreground=[("selected", COLORES["primario"])],
)


# ============================================================
# ENCABEZADO
# ============================================================

encabezado = tk.Frame(ventana, bg=COLORES["primario"], height=80)
encabezado.pack(fill="x")
encabezado.pack_propagate(False)

tk.Label(
    encabezado, text="Sistema de Inventario y Ventas",
    font=FUENTE_TITULO, bg=COLORES["primario"], fg="white"
).pack(side="left", padx=25, pady=15)

tk.Label(
    encabezado, text="IVA 19%  ·  Facturación en PDF",
    font=("Segoe UI", 10), bg=COLORES["primario"], fg="#c9d6e8"
).pack(side="right", padx=25)


# ============================================================
# CUERPO CON PESTAÑAS
# ============================================================

notebook = ttk.Notebook(ventana)
notebook.pack(fill="both", expand=True, padx=15, pady=15)

pestana_inventario = tk.Frame(notebook, bg=COLORES["fondo"])
pestana_ventas = tk.Frame(notebook, bg=COLORES["fondo"])

notebook.add(pestana_inventario, text="📦  Inventario")
notebook.add(pestana_ventas, text="🛒  Ventas y Facturación")


# ------------------------------------------------------------
# PESTAÑA INVENTARIO
# ------------------------------------------------------------

panel_form_inv = tarjeta(pestana_inventario, padx=20, pady=15)
panel_form_inv.pack(fill="x", pady=(5, 12))

tk.Label(panel_form_inv, text="Nuevo producto", font=FUENTE_SUBTITULO,
          bg=COLORES["tarjeta"], fg=COLORES["primario"]).grid(
    row=0, column=0, columnspan=8, sticky="w", pady=(0, 10)
)


def campo_inline(padre, fila, columna, etiqueta, ancho=15):
    tk.Label(padre, text=etiqueta, bg=COLORES["tarjeta"], fg=COLORES["texto_suave"],
              font=FUENTE_BASE).grid(row=fila, column=columna, sticky="w", padx=(0, 5))
    entrada = tk.Entry(padre, width=ancho, font=FUENTE_BASE, relief="flat",
                        highlightthickness=1, highlightbackground=COLORES["borde"],
                        highlightcolor=COLORES["acento"])
    entrada.grid(row=fila, column=columna + 1, padx=(0, 15), ipady=5)
    return entrada


entrada_nombre = campo_inline(panel_form_inv, 1, 0, "Nombre:", 18)
entrada_precio = campo_inline(panel_form_inv, 1, 2, "Precio:", 12)
entrada_cantidad = campo_inline(panel_form_inv, 1, 4, "Cantidad:", 8)

boton_estilizado(
    panel_form_inv, "AGREGAR PRODUCTO", agregar_producto,
    COLORES["acento"], COLORES["acento_hover"]
).grid(row=1, column=6, padx=(5, 0))

entrada_id_modificar = campo_inline(panel_form_inv, 2, 0, "ID modificar:", 8)
boton_estilizado(
    panel_form_inv, "MODIFICAR", modificar_producto,
    COLORES["primario_2"], COLORES["primario"]
).grid(row=2, column=2, padx=(0, 15), pady=(10, 0), sticky="w")

entrada_id_eliminar = campo_inline(panel_form_inv, 2, 3, "ID eliminar:", 8)
boton_estilizado(
    panel_form_inv, "ELIMINAR", eliminar_producto,
    COLORES["peligro"], COLORES["peligro_hover"]
).grid(row=2, column=5, pady=(10, 0), sticky="w")

for i in range(2, 8):
    panel_form_inv.grid_rowconfigure(i, pad=2)

tk.Label(
    panel_form_inv, text="Tip: haz clic en una fila de la tabla para autocompletar el ID.",
    bg=COLORES["tarjeta"], fg=COLORES["texto_suave"], font=("Segoe UI", 8, "italic")
).grid(row=3, column=0, columnspan=7, sticky="w", pady=(10, 0))

panel_tabla_inv = tarjeta(pestana_inventario)
panel_tabla_inv.pack(fill="both", expand=True)

columnas_inv = ("id", "nombre", "precio", "cantidad")
tabla_inventario = ttk.Treeview(panel_tabla_inv, columns=columnas_inv, show="headings", height=14)
tabla_inventario.heading("id", text="ID")
tabla_inventario.heading("nombre", text="Producto")
tabla_inventario.heading("precio", text="Precio")
tabla_inventario.heading("cantidad", text="Cantidad disponible")
tabla_inventario.column("id", width=60, anchor="center")
tabla_inventario.column("nombre", width=300)
tabla_inventario.column("precio", width=150, anchor="e")
tabla_inventario.column("cantidad", width=180, anchor="center")
tabla_inventario.pack(fill="both", expand=True, padx=12, pady=12)
tabla_inventario.bind("<<TreeviewSelect>>", al_seleccionar_inventario)


# ------------------------------------------------------------
# PESTAÑA VENTAS
# ------------------------------------------------------------

panel_form_venta = tarjeta(pestana_ventas, padx=20, pady=15)
panel_form_venta.pack(fill="x", pady=(5, 12))

tk.Label(panel_form_venta, text="Agregar al carrito", font=FUENTE_SUBTITULO,
          bg=COLORES["tarjeta"], fg=COLORES["primario"]).grid(
    row=0, column=0, columnspan=6, sticky="w", pady=(0, 10)
)

entrada_id_venta = campo_inline(panel_form_venta, 1, 0, "ID producto:", 8)
entrada_cantidad_venta = campo_inline(panel_form_venta, 1, 2, "Cantidad:", 8)

boton_estilizado(
    panel_form_venta, "AGREGAR AL CARRITO", agregar_al_carrito,
    COLORES["acento"], COLORES["acento_hover"]
).grid(row=1, column=4, padx=(5, 0))

entrada_id_quitar = campo_inline(panel_form_venta, 2, 0, "ID quitar:", 8)
boton_estilizado(
    panel_form_venta, "QUITAR DEL CARRITO", quitar_del_carrito,
    COLORES["peligro"], COLORES["peligro_hover"]
).grid(row=2, column=2, pady=(10, 0), sticky="w")

entrada_descuento = campo_inline(panel_form_venta, 2, 3, "Descuento %:", 6)
entrada_descuento.insert(0, "0")
boton_estilizado(
    panel_form_venta, "CALCULAR", calcular_totales,
    COLORES["primario_2"], COLORES["primario"]
).grid(row=2, column=5, pady=(10, 0), sticky="w")

boton_pagar = boton_estilizado(
    pestana_ventas, "PAGAR Y GENERAR FACTURA PDF", confirmar_venta,
    COLORES["exito"], COLORES["exito_hover"], alto_pad=14
)
# Se ancla al fondo ANTES de empacar el carrito, para que este último
# nunca lo empuje fuera de la ventana al usar expand=True.
boton_pagar.pack(side="bottom", fill="x", pady=(10, 5))

panel_carrito = tarjeta(pestana_ventas)
panel_carrito.pack(fill="both", expand=True)

tk.Label(panel_carrito, text="Carrito de compra", font=FUENTE_SUBTITULO,
          bg=COLORES["tarjeta"], fg=COLORES["primario"]).pack(anchor="w", padx=15, pady=(12, 0))

columnas_carrito = ("id", "nombre", "cantidad", "precio", "subtotal")
tabla_carrito = ttk.Treeview(panel_carrito, columns=columnas_carrito, show="headings", height=6)
tabla_carrito.heading("id", text="ID")
tabla_carrito.heading("nombre", text="Producto")
tabla_carrito.heading("cantidad", text="Cantidad")
tabla_carrito.heading("precio", text="Precio unitario")
tabla_carrito.heading("subtotal", text="Subtotal")
tabla_carrito.column("id", width=50, anchor="center")
tabla_carrito.column("nombre", width=260)
tabla_carrito.column("cantidad", width=100, anchor="center")
tabla_carrito.column("precio", width=150, anchor="e")
tabla_carrito.column("subtotal", width=150, anchor="e")
tabla_carrito.pack(fill="both", expand=True, padx=12, pady=12)
tabla_carrito.bind("<<TreeviewSelect>>", al_seleccionar_carrito)

panel_totales = tk.Frame(panel_carrito, bg=COLORES["tarjeta"])
panel_totales.pack(fill="x", padx=15, pady=(0, 15))

bloque_totales = tk.Frame(panel_totales, bg=COLORES["tarjeta"])
bloque_totales.pack(side="right")

etiqueta_subtotal = tk.Label(bloque_totales, text="Subtotal: $0", font=FUENTE_BASE,
                               bg=COLORES["tarjeta"], fg=COLORES["texto"])
etiqueta_subtotal.pack(anchor="e")

etiqueta_descuento = tk.Label(bloque_totales, text="Descuento: $0", font=FUENTE_BASE,
                                bg=COLORES["tarjeta"], fg=COLORES["texto"])
etiqueta_descuento.pack(anchor="e")

etiqueta_iva = tk.Label(bloque_totales, text="IVA 19%: $0", font=FUENTE_BASE,
                          bg=COLORES["tarjeta"], fg=COLORES["texto"])
etiqueta_iva.pack(anchor="e")

etiqueta_total = tk.Label(bloque_totales, text="TOTAL A PAGAR: $0", font=FUENTE_TOTAL,
                            bg=COLORES["tarjeta"], fg=COLORES["primario"])
etiqueta_total.pack(anchor="e", pady=(6, 0))


# ============================================================
# INICIAR
# ============================================================

numero_factura = inicializar_numero_factura()

mostrar_inventario()
mostrar_carrito()

ventana.mainloop()
