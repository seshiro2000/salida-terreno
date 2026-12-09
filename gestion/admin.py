from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import PerfilRol, Usuario, Docente, Secretaria, CalendarioDia, SolicitudSalida, AlumnoParticipante


@admin.register(Usuario)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (('Rol Institucional', {'fields': ('id_rol',)}),)


admin.site.register([PerfilRol, Docente, Secretaria, CalendarioDia, SolicitudSalida, AlumnoParticipante])