from django.db import transaction
from rest_framework import serializers
from .models import CalendarioDia, SolicitudSalida, AlumnoParticipante


class AlumnoSerializer(serializers.ModelSerializer):
    class Meta:
        model = AlumnoParticipante
        fields = ['id', 'nombre_alumno', 'rut_alumno']


class CalendarioDiaSerializer(serializers.ModelSerializer):
    cupos_disponibles = serializers.IntegerField(read_only=True)

    class Meta:
        model = CalendarioDia
        fields = ['id', 'fecha', 'cantidad_salidas', 'cupos_disponibles', 'esta_bloqueado']


class SolicitudSalidaSerializer(serializers.ModelSerializer):
    alumnos = AlumnoSerializer(many=True, required=False)
    estado_display = serializers.CharField(source='get_estado_solicitud_display', read_only=True)

    class Meta:
        model = SolicitudSalida
        fields = [
            'id', 'folio', 'nombre_salida', 'curso', 'docente_a_cargo',
            'fecha_pedida', 'destino', 'proposito', 'horario_inicio', 'horario_fin',
            'cant_profesores', 'cant_alumnos', 'archivo_nombre',
            'estado_solicitud', 'estado_display', 'estado_transporte', 'alumnos'
        ]
        read_only_fields = ['folio', 'archivo_nombre']

    def create(self, validated_data):
        alumnos_data = validated_data.pop('alumnos', [])
        fecha = validated_data['fecha_pedida']
        request = self.context['request']

        with transaction.atomic():
            dia, _ = CalendarioDia.objects.select_for_update().get_or_create(fecha=fecha)
            if dia.esta_bloqueado or dia.cantidad_salidas >= 2:
                raise serializers.ValidationError({
                    'fecha_pedida': 'Cupo completo (2/2): ya existen 2 salidas registradas para esta fecha.'
                })

            docente = getattr(request.user, 'perfil_docente', None)
            if docente is None:
                raise serializers.ValidationError({'detail': 'El usuario autenticado no tiene perfil Docente.'})

            validated_data['dia'] = dia
            validated_data['docente'] = docente
            if not validated_data.get('docente_a_cargo'):
                validated_data['docente_a_cargo'] = docente.nombre_completo

            solicitud = SolicitudSalida.objects.create(**validated_data)
            for al in alumnos_data:
                AlumnoParticipante.objects.create(solicitud=solicitud, **al)
            if alumnos_data:
                solicitud.cant_alumnos = len(alumnos_data)
                solicitud.save(update_fields=['cant_alumnos'])

            dia.actualizar_estado()
            return solicitud