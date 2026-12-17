document.addEventListener('DOMContentLoaded', function () {
    const calendarEl = document.getElementById('calendar');
    const detalleEl = document.getElementById('detalle-dia');

    function claseEstado(estado) {
        if (estado === 'Aprobado') return 'bg-success';
        if (estado === 'Rechazado') return 'bg-danger';
        return 'bg-warning text-dark'; // En proceso
    }

    function renderDetalle(dateStr, evento) {
        const props = evento ? evento.extendedProps : {};
        const salidas = props.salidas || [];
        const cupos = evento ? props.cupos_disponibles : 2;
        let html = `<h6 class="fw-bold mb-2">Fecha: ${dateStr}${evento ? ' (' + evento.title + ')' : ''}</h6>`;

        if (salidas.length === 0) {
            html += `<p class="text-muted small">Sin salidas activas.</p>`;
        } else {
            salidas.forEach(s => {
                html += `
                    <div class="border rounded p-2 mb-2 bg-light">
                        <div class="d-flex justify-content-between">
                            <strong>${s.nombre}</strong>
                            <span class="badge ${claseEstado(s.estado)}">${s.estado}</span>
                        </div>
                        <div class="small text-muted">Docente: ${s.docente} | Curso: ${s.curso}</div>
                        <div class="small text-muted">Destino: ${s.destino} | Horario: ${s.horario}</div>
                    </div>
                `;
            });
        }

        if (cupos > 0) {
            html += `<a href="/solicitud/nueva/?fecha=${dateStr}" class="btn btn-sm btn-primary mt-2">${salidas.length ? '+ Usar cupo disponible' : 'Agendar en esta fecha'}</a>`;
        } else {
            html += `<div class="alert alert-danger py-1 px-2 small mt-2 mb-0">Día bloqueado: cupo diario completo (2/2).</div>`;
        }
        detalleEl.innerHTML = html;
    }

    const calendar = new FullCalendar.Calendar(calendarEl, {
        initialView: 'dayGridMonth',
        locale: 'es',
        firstDay: 1,
        height: 620,
        events: '/api/calendario/eventos/',
        dateClick: function (info) {
            // Si el día ya tiene un evento (cupos usados), se usan sus datos reales
            const evento = calendar.getEvents().find(e => e.startStr.slice(0, 10) === info.dateStr);
            renderDetalle(info.dateStr, evento || null);
        },
        eventClick: function (info) {
            renderDetalle(info.event.startStr.slice(0, 10), info.event);
        }
    });

    calendar.render();
});
