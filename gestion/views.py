import io
import json
from datetime import date, timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseForbidden, Http404
from django.db import transaction
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from docx import Document

from .models import CalendarioDia, SolicitudSalida, AlumnoParticipante
from .serializers import CalendarioDiaSerializer, SolicitudSalidaSerializer
from .permissions import EsSecretaria


def inicio_view(request):
    if not request.user.is_authenticated:
        return redirect('login')
    if request.user.es_secretaria():
        return redirect('panel_secretaria')
    return redirect('calendario')


def login_view(request):
    error = None
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('inicio')
        error = 'Usuario o contraseña incorrectos.'
    return render(request, 'gestion/login.html', {'error': error})


def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def calendario_view(request):
    return render(request, 'gestion/calendario.html')


@login_required
def nueva_solicitud_view(request):
    if not hasattr(request.user, 'perfil_docente'):
        return HttpResponseForbidden('Solo los docentes pueden ingresar nuevas solicitudes.')

    docente = request.user.perfil_docente
    error = None
    fecha_pre = request.GET.get('fecha', '')

    if request.method == 'GET' and fecha_pre:
        try:
            dia_pre = CalendarioDia.objects.filter(fecha=date.fromisoformat(fecha_pre)).first()
        except ValueError:
            dia_pre = None
        if dia_pre and (dia_pre.esta_bloqueado or dia_pre.cantidad_salidas >= 2):
            return render(request, 'gestion/nueva_solicitud.html', {
                'docente': docente,
                'fecha_pre': fecha_pre,
                'dia_lleno': True,
            })

    if request.method == 'POST':
        fecha_str = request.POST.get('fecha_pedida')
        nombre_salida = request.POST.get('nombre_salida', '').strip()
        curso = request.POST.get('curso', '2° Medio A').strip()
        destino = request.POST.get('destino', '').strip()
        proposito = request.POST.get('proposito', '').strip()
        horario_inicio = request.POST.get('horario_inicio') or '09:00'
        horario_fin = request.POST.get('horario_fin') or '13:00'
        cant_profesores = int(request.POST.get('cant_profesores') or 1)
        archivo = request.FILES.get('archivo_planificacion')
        alumnos_raw = request.POST.get('alumnos_json', '[]')

        try:
            fecha_obj = date.fromisoformat(fecha_str)
            alumnos_list = json.loads(alumnos_raw)
            archivo_bytes = None
            if archivo:
                if not archivo.name.lower().endswith('.docx'):
                    raise ValueError('El archivo de planificación debe ser formato .docx')
                if archivo.size > 5 * 1024 * 1024:
                    raise ValueError('El archivo de planificación no puede superar los 5 MB.')
                archivo_bytes = archivo.read()
                if not archivo_bytes.startswith(b'PK'):
                    raise ValueError('El archivo no es un documento Word (.docx) válido.')

            with transaction.atomic():
                dia, _ = CalendarioDia.objects.select_for_update().get_or_create(fecha=fecha_obj)
                if dia.esta_bloqueado or dia.cantidad_salidas >= 2:
                    raise ValueError('Fecha bloqueada: ya existen 2 salidas a terreno programadas ese día.')

                sol = SolicitudSalida.objects.create(
                    dia=dia,
                    docente=docente,
                    nombre_salida=nombre_salida,
                    curso=curso,
                    docente_a_cargo=docente.nombre_completo,
                    fecha_pedida=fecha_obj,
                    destino=destino,
                    proposito=proposito,
                    horario_inicio=horario_inicio,
                    horario_fin=horario_fin,
                    cant_profesores=cant_profesores,
                    cant_alumnos=len(alumnos_list),
                    archivo_nombre=archivo.name[:255] if archivo else '',
                    archivo_contenido=archivo_bytes,
                )
                for item in alumnos_list:
                    if item.get('nombre') and item.get('rut'):
                        AlumnoParticipante.objects.create(
                            solicitud=sol,
                            nombre_alumno=item['nombre'].strip(),
                            rut_alumno=item['rut'].strip(),
                        )
                dia.actualizar_estado()

            return redirect('calendario')
        except Exception as exc:
            error = str(exc)

    return render(request, 'gestion/nueva_solicitud.html', {
        'docente': docente,
        'error': error,
        'fecha_pre': fecha_pre,
    })


@login_required
def panel_secretaria_view(request):
    if not request.user.es_secretaria():
        return HttpResponseForbidden('Acceso restringido exclusivamente al rol Secretaría (HTTP 403).')

    solicitudes = SolicitudSalida.objects.select_related('docente', 'dia').all()
    estado = request.GET.get('estado', '')
    q = request.GET.get('q', '').strip()
    if estado:
        solicitudes = solicitudes.filter(estado_solicitud=estado)
    if q:
        solicitudes = solicitudes.filter(docente_a_cargo__icontains=q) | solicitudes.filter(nombre_salida__icontains=q)

    return render(request, 'gestion/panel_secretaria.html', {
        'solicitudes': solicitudes.distinct(),
        'estado_sel': estado,
        'q': q,
    })


@login_required
def descargar_planificacion(request, pk):
    sol = get_object_or_404(SolicitudSalida, pk=pk)
    es_dueno = hasattr(request.user, 'perfil_docente') and sol.docente_id == request.user.perfil_docente.id
    if not (request.user.es_secretaria() or es_dueno):
        return HttpResponseForbidden('No autorizado.')
    if not sol.archivo_contenido:
        raise Http404('Esta solicitud no tiene archivo de planificación.')
    response = HttpResponse(
        bytes(sol.archivo_contenido),
        content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )
    nombre = sol.archivo_nombre.replace('"', '') or f'Planificacion_{sol.folio}.docx'
    response['Content-Disposition'] = f'attachment; filename="{nombre}"'
    return response


@login_required
def exportar_oficio_docx(request, pk):
    if not request.user.es_secretaria():
        return HttpResponseForbidden('No autorizado.')
    sol = get_object_or_404(SolicitudSalida, pk=pk)

    doc = Document()
    doc.add_heading('OFICIO CONDUCTOR - SALIDA A TERRENO', level=1)
    doc.add_paragraph(f"Folio: {sol.folio}")
    doc.add_paragraph(f"Actividad: {sol.nombre_salida} ({sol.curso})")
    doc.add_paragraph(f"Docente a cargo: {sol.docente_a_cargo}")
    doc.add_paragraph(f"Fecha y Horario: {sol.fecha_pedida.strftime('%d/%m/%Y')} | {sol.horario_inicio} - {sol.horario_fin}")
    doc.add_paragraph(f"Destino: {sol.destino}")
    doc.add_paragraph(f"Transporte Tramitado: {'SÍ' if sol.estado_transporte else 'PENDIENTE'}")
    doc.add_heading('Nómina de Estudiantes Participantes', level=2)
    for idx, al in enumerate(sol.alumnos.all(), start=1):
        doc.add_paragraph(f"{idx}. {al.nombre_alumno} — RUT: {al.rut_alumno}")

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    response = HttpResponse(
        buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )
    response['Content-Disposition'] = f'attachment; filename="Oficio_{sol.folio}.docx"'
    return response


class CalendarioViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = CalendarioDia.objects.all()
    serializer_class = CalendarioDiaSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'])
    def eventos(self, request):
        dias_bd = {d.fecha: d for d in CalendarioDia.objects.prefetch_related('solicitudes')}

        # FullCalendar envía el rango visible en ?start=...&end=...
        try:
            inicio = date.fromisoformat(request.query_params.get('start', '')[:10])
            fin = date.fromisoformat(request.query_params.get('end', '')[:10])
        except ValueError:
            inicio = fin = None

        fechas = set(dias_bd)
        if inicio and fin:
            total = min((fin - inicio).days, 62)
            fechas |= {inicio + timedelta(days=i) for i in range(total)}

        eventos = []
        for fecha in sorted(fechas):
            d = dias_bd.get(fecha)
            activas = [s for s in d.solicitudes.all() if s.estado_solicitud != 'RECHAZADO'] if d else []
            if len(activas) >= 2:
                color = '#dc3545'
                titulo = 'Completo (2/2)'
            elif len(activas) == 1:
                color = '#f59e0b'
                titulo = '1 cupo disponible'
            else:
                color = '#16a34a'
                titulo = 'Disponible'

            eventos.append({
                'id': d.id if d else f'libre-{fecha.isoformat()}',
                'title': titulo,
                'start': fecha.isoformat(),
                'color': color,
                'extendedProps': {
                    'cupos_disponibles': max(0, 2 - len(activas)),
                    'salidas': [
                        {
                            'folio': s.folio,
                            'nombre': s.nombre_salida,
                            'curso': s.curso,
                            'docente': s.docente_a_cargo,
                            'destino': s.destino,
                            'horario': f"{s.horario_inicio.strftime('%H:%M')} - {s.horario_fin.strftime('%H:%M')}",
                            'estado': s.get_estado_solicitud_display(),
                        }
                        for s in activas
                    ]
                }
            })
        return Response(eventos)


class SolicitudSalidaViewSet(viewsets.ModelViewSet):
    queryset = SolicitudSalida.objects.select_related('dia', 'docente').prefetch_related('alumnos').all()
    serializer_class = SolicitudSalidaSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=['patch'], permission_classes=[EsSecretaria])
    def cambiar_estado(self, request, pk=None):
        sol = self.get_object()
        nuevo_estado = request.data.get('estado_solicitud')
        if nuevo_estado not in ['EN_PROCESO', 'APROBADO', 'RECHAZADO']:
            return Response({'error': 'Estado inválido'}, status=status.HTTP_400_BAD_REQUEST)
        sol.estado_solicitud = nuevo_estado
        sol.save()
        return Response({'folio': sol.folio, 'estado_solicitud': sol.estado_solicitud})

    @action(detail=True, methods=['patch'], permission_classes=[EsSecretaria])
    def toggle_transporte(self, request, pk=None):
        sol = self.get_object()
        sol.estado_transporte = not sol.estado_transporte
        sol.save()
        return Response({'folio': sol.folio, 'estado_transporte': sol.estado_transporte})

    def destroy(self, request, *args, **kwargs):
        if not request.user.es_secretaria():
            return Response({'detail': 'Solo Secretaría puede anular reservas.'}, status=status.HTTP_403_FORBIDDEN)
        return super().destroy(request, *args, **kwargs)