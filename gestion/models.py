import uuid
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError


class PerfilRol(models.Model):
    DOCENTE = 'DOCENTE'
    SECRETARIA = 'SECRETARIA'
    ROLES = [
        (DOCENTE, 'Docente'),
        (SECRETARIA, 'Secretaría'),
    ]
    nombre_rol = models.CharField(max_length=30, choices=ROLES, unique=True)
    descripcion = models.TextField(blank=True)

    def __str__(self):
        return self.get_nombre_rol_display()


class Usuario(AbstractUser):
    id_rol = models.ForeignKey(
        PerfilRol, on_delete=models.PROTECT, null=True, blank=True, related_name='usuarios'
    )

    def es_secretaria(self):
        return bool(self.id_rol and self.id_rol.nombre_rol == PerfilRol.SECRETARIA)

    def es_docente(self):
        return bool(self.id_rol and self.id_rol.nombre_rol == PerfilRol.DOCENTE)


class Secretaria(models.Model):
    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name='perfil_secretaria')
    nombre_completo = models.CharField(max_length=150)
    area = models.CharField(max_length=100, default='Administración Académica')

    def __str__(self):
        return self.nombre_completo


class Docente(models.Model):
    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name='perfil_docente')
    rut = models.CharField(max_length=15, unique=True)
    nombre_completo = models.CharField(max_length=150)

    def __str__(self):
        return f"{self.nombre_completo} ({self.rut})"


class CalendarioDia(models.Model):
    fecha = models.DateField(unique=True)
    cupo_1_ocupado = models.BooleanField(default=False)
    cupo_2_ocupado = models.BooleanField(default=False)
    cantidad_salidas = models.PositiveSmallIntegerField(default=0)
    esta_bloqueado = models.BooleanField(default=False)

    class Meta:
        ordering = ['fecha']

    def actualizar_estado(self):
        activas = self.solicitudes.exclude(estado_solicitud='RECHAZADO').count()
        self.cantidad_salidas = activas
        self.cupo_1_ocupado = activas >= 1
        self.cupo_2_ocupado = activas >= 2
        self.esta_bloqueado = activas >= 2
        self.save()

    @property
    def cupos_disponibles(self):
        return max(0, 2 - self.cantidad_salidas)

    def __str__(self):
        return f"{self.fecha} ({self.cantidad_salidas}/2)"


def validar_docx(archivo):
    if not archivo.name.lower().endswith('.docx'):
        raise ValidationError('Solo se permiten archivos en formato Word (.docx).')


class SolicitudSalida(models.Model):
    ESTADOS = [
        ('EN_PROCESO', 'En proceso'),
        ('APROBADO', 'Aprobado'),
        ('RECHAZADO', 'Rechazado'),
    ]

    dia = models.ForeignKey(CalendarioDia, on_delete=models.PROTECT, related_name='solicitudes')
    docente = models.ForeignKey(Docente, on_delete=models.PROTECT, related_name='solicitudes')
    folio = models.CharField(max_length=25, unique=True, editable=False)
    nombre_salida = models.CharField(max_length=200)
    curso = models.CharField(max_length=80, default='2° Medio A')
    docente_a_cargo = models.CharField(max_length=150)
    fecha_pedida = models.DateField()
    destino = models.CharField(max_length=150)
    proposito = models.TextField(blank=True)
    horario_inicio = models.TimeField(default='09:00')
    horario_fin = models.TimeField(default='13:00')
    cant_profesores = models.PositiveIntegerField(default=1)
    cant_alumnos = models.PositiveIntegerField(default=0)
    # El .docx se guarda en la base de datos (no en disco) porque el disco de Render es efímero.
    archivo_nombre = models.CharField(max_length=255, blank=True)
    archivo_contenido = models.BinaryField(blank=True, null=True, editable=False)
    estado_solicitud = models.CharField(max_length=20, choices=ESTADOS, default='EN_PROCESO')
    estado_transporte = models.BooleanField(default=False)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha_pedida', '-id']

    @property
    def tiene_archivo(self):
        return bool(self.archivo_nombre)

    def save(self, *args, **kwargs):
        if not self.folio:
            correlativo = SolicitudSalida.objects.count() + 1
            self.folio = f"FOL-2026-{correlativo:03d}-{uuid.uuid4().hex[:3].upper()}"
        super().save(*args, **kwargs)
        self.dia.actualizar_estado()

    def delete(self, *args, **kwargs):
        dia_ref = self.dia
        super().delete(*args, **kwargs)
        dia_ref.actualizar_estado()

    def __str__(self):
        return f"{self.folio} - {self.nombre_salida}"


class AlumnoParticipante(models.Model):
    solicitud = models.ForeignKey(SolicitudSalida, on_delete=models.CASCADE, related_name='alumnos')
    nombre_alumno = models.CharField(max_length=150)
    rut_alumno = models.CharField(max_length=15)

    def __str__(self):
        return f"{self.nombre_alumno} ({self.rut_alumno})"