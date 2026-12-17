"""Genera el Oficio de salida a terreno a partir de la plantilla institucional.

La plantilla (gestion/plantillas/plantilla_oficio.docx) es el Word oficial del liceo:
logos, timbre, firma, pie de página y textos fijos vienen de ahí tal cual.
Solo se reemplazan: N° de ORD, fecha del día y la tabla de actividades.
"""
import copy
import io
import re
import zipfile
from pathlib import Path

from django.utils import timezone
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from docx.text.run import Run

PLANTILLA = Path(__file__).resolve().parent / 'plantillas' / 'plantilla_oficio.docx'
FUENTE = 'Calibri'
MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio',
         'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
# Suma = ancho útil de la hoja (6.93") de la plantilla
ANCHOS_TABLA = [0.35, 1.3, 0.75, 1.0, 0.6, 0.85, 1.2, 0.85]


def _redondear_medidas(xml):
    """La plantilla tiene medidas decimales en pgMar/pgSz que python-docx no puede leer."""
    def fix(m):
        return re.sub(rb'="(\d+)\.\d+"', rb'="\1"', m.group(0))
    return re.sub(rb'<w:(?:pgMar|pgSz)\b[^>]*>', fix, xml)


def _cargar_plantilla():
    buffer = io.BytesIO()
    with zipfile.ZipFile(PLANTILLA) as zin, zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == 'word/document.xml':
                data = _redondear_medidas(data)
            zout.writestr(item, data)
    buffer.seek(0)
    return Document(buffer)


def _buscar(doc, inicio):
    for p in doc.paragraphs:
        if p.text.strip().startswith(inicio):
            return p
    raise ValueError(f'No se encontró "{inicio}" en la plantilla del oficio.')


def _set_ord(p, valor):
    """Mantiene el formato original: etiqueta en negrita, valor en gris normal."""
    runs = p.runs
    separador = runs[1]._r            # ".: "
    for r in runs[2:]:
        p._p.remove(r._r)
    nuevo = copy.deepcopy(separador)
    p._p.append(nuevo)
    Run(nuevo, p).text = valor


def _set_fecha(p, texto):
    runs = p.runs
    runs[0].text = '       ' + texto
    for r in runs[1:]:
        p._p.remove(r._r)


def _quitar_dibujos(p):
    for r in list(p.runs):
        if r._r.xpath('.//w:drawing'):
            p._p.remove(r._r)


def _bordes(tabla):
    tblPr = tabla._tbl.tblPr
    borders = OxmlElement('w:tblBorders')
    for lado in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        el = OxmlElement(f'w:{lado}')
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), '4')
        el.set(qn('w:space'), '0')
        el.set(qn('w:color'), '000000')
        borders.append(el)
    tblPr.append(borders)


def _anchos(tabla, anchos):
    tabla.autofit = False
    for col, ancho in zip(tabla.columns, anchos):
        col.width = Inches(ancho)
    for fila in tabla.rows:
        for celda, ancho in zip(fila.cells, anchos):
            celda.width = Inches(ancho)


def _celda(celda, texto, negrita=False):
    celda.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    p = celda.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = pf.space_after = Pt(0)
    pf.line_spacing = 1.0
    r = p.add_run(texto)
    r.font.name = FUENTE
    r.font.size = Pt(9)
    r.bold = negrita


def _insertar_tabla(doc, ancla, encabezados, fila):
    tabla = doc.add_table(rows=2, cols=len(encabezados))
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
    ancla._p.addnext(tabla._tbl)
    _bordes(tabla)
    _anchos(tabla, ANCHOS_TABLA)
    for celda, texto in zip(tabla.rows[0].cells, encabezados):
        _celda(celda, texto, negrita=True)
    for celda, texto in zip(tabla.rows[1].cells, fila):
        _celda(celda, texto)


def generar_oficio(sol, numero_ord='', nombre_secretaria=''):
    doc = _cargar_plantilla()
    hoy = timezone.localdate()

    # N° de ORD (la plantilla traía 370/2026; ahora viene del formulario)
    ord_valor = f"{numero_ord}/{hoy.year}" if numero_ord else f"S/N/{hoy.year}"
    _set_ord(_buscar(doc, 'ORD'), ord_valor)

    # Fecha del día de generación
    _set_fecha(_buscar(doc, 'Arica,'),
               f"Arica, {hoy.day} de {MESES[hoy.month - 1]} del {hoy.year}.-")

    # Tabla: va en el párrafo vacío que sigue a "Junto con saludar..."
    idx = next(i for i, p in enumerate(doc.paragraphs) if p.text.strip().startswith('Junto con saludar'))
    ancla = doc.paragraphs[idx + 1]
    _quitar_dibujos(ancla)  # la tabla de la plantilla es una imagen; se reemplaza por una tabla real

    participantes = sol.alumnos.count() or sol.cant_alumnos
    hora = f"{sol.horario_inicio.strftime('%H:%M')} – {sol.horario_fin.strftime('%H:%M')}"
    fila = [
        '1',
        sol.nombre_salida.upper(),
        sol.curso,
        str(participantes),
        sol.fecha_pedida.strftime('%d/%m'),
        hora,
        sol.destino.upper(),
        'SÍ' if sol.estado_transporte else 'NO',
    ]
    encabezados = ['N°', 'ACTIVIDAD', 'CURSOS', 'PARTICIPANTES', 'FECHA', 'HORA', 'LUGAR', 'TRANSPORTE']
    _insertar_tabla(doc, ancla, encabezados, fila)
    # La tabla de la plantilla ocupaba menos alto que una tabla real: se quitan 2 párrafos vacíos para igualar el espacio
    for vacio in doc.paragraphs[idx + 2:idx + 4]:
        if not vacio.text.strip() and not vacio.runs[0:1] or not vacio.text.strip():
            vacio._p.getparent().remove(vacio._p)
            break

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
