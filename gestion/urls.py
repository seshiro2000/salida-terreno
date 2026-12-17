from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'calendario', views.CalendarioViewSet, basename='api-calendario')
router.register(r'solicitudes', views.SolicitudSalidaViewSet, basename='api-solicitudes')

urlpatterns = [
    path('', views.inicio_view, name='inicio'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('calendario/', views.calendario_view, name='calendario'),
    path('solicitud/nueva/', views.nueva_solicitud_view, name='nueva_solicitud'),
    path('secretaria/panel/', views.panel_secretaria_view, name='panel_secretaria'),
    path('secretaria/oficio/<int:pk>/', views.exportar_oficio_docx, name='exportar_oficio'),
    path('secretaria/planificacion/<int:pk>/', views.descargar_planificacion, name='descargar_planificacion'),
    path('api/', include(router.urls)),
]