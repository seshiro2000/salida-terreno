document.addEventListener('DOMContentLoaded', function () {
    const calendarEl = document.getElementById('calendar');
    const detalleEl = document.getElementById('detalle-dia');

    const calendar = new FullCalendar.Calendar(calendarEl, {
        initialView: 'dayGridMonth',
        locale: 'es',
        firstDay: 1,
        height: 620,
        events: '/api/calendario/eventos/',
        dateClick: function (info) {
            detalleEl.innerHTML = `
                <h6 class="fw-bold">${info.dateStr}</h6>
                <p class="text-success small mb-2">Fecha disponible para solicitud (máx. 2 salidas diarias).</p>
                <a href="/solicitud/nueva/?fecha=${info.dateStr}" class="btn btn-sm btn-primary">Agendar en esta fecha</a>
            `;
        },
        eventClick: function (info) {
            const props = info.event.extendedProps;
            const salidas = props.salidas || [];
            let html = `<h6 class="fw-bold mb-2">Fecha: ${info.event.startStr} (${info.event.title})</h6>`;
            if (salidas.length === 0) {
                html += `<p class="text-muted small">Sin salidas activas.</p>`;
            } else {
                salidas.forEach(s => {
                    html += `
                        <div class="border rounded p-2 mb-2 bg-light">
                            <div class="d-flex justify-content-between">
                                <strong>${s.nombre}</strong>
                                <span class="badge bg-success">${s.estado}</span>
                            </div>
                            <div class="small text-muted">Docente: ${s.docente} | Curso: ${s.curso}</div>
                            <div class="small text-muted">Destino: ${s.destino} | Horario: ${s.horario}</div>
                        </div>
                    `;
                });
            }
            if (props.cupos_disponibles > 0) {
                html += `<a href="/solicitud/nueva/?fecha=${info.event.startStr}" class="btn btn-sm btn-primary mt-2">+ Usar cupo disponible</a>`;
            } else {
                html += `<div class="alert alert-danger py-1 px-2 small mt-2 mb-0">Día bloqueado: cupo diario completo (2/2).</div>`;
            }
            detalleEl.innerHTML = html;
        }
    });

    calendar.render();
});