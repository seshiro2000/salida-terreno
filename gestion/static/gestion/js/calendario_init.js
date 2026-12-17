document.addEventListener('DOMContentLoaded', function () {
    const calendarEl = document.getElementById('calendar');

    // Estilos de la barra de cupos (vista C)
    const estilo = document.createElement('style');
    estilo.textContent = `
        #calendar .fc-daygrid-event { background: none !important; border: none !important; padding: 0 !important; margin: 2px 3px 0 !important; }
        .cal-barra { width: 100%; display: flex; flex-direction: column; gap: 3px; }
        .cal-track { height: 8px; border-radius: 4px; background: #dcfce7; overflow: hidden; }
        .cal-fill { height: 100%; border-radius: 4px; }
        .cal-texto { font-size: 11px; font-weight: 500; text-align: center; }
    `;
    document.head.appendChild(estilo);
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
        buttonText: { today: 'Hoy', month: 'Mes', week: 'Semana', day: 'Día', list: 'Lista' },
        eventContent: function (arg) {
            const ocupados = 2 - arg.event.extendedProps.cupos_disponibles;
            let ancho = ocupados * 50, color = '#dc3545', colorTexto = '#842029', texto = 'Completo 2/2';
            if (ocupados === 0) { ancho = 0; color = 'transparent'; colorTexto = '#166534'; texto = 'Disponible'; }
            if (ocupados === 1) { color = '#f59e0b'; colorTexto = '#854d0e'; texto = '1 cupo libre'; }
            return { html: `
                <div class="cal-barra">
                    <div class="cal-track"><div class="cal-fill" style="width:${ancho}%;background:${color}"></div></div>
                    <div class="cal-texto" style="color:${colorTexto}">${texto}</div>
                </div>` };
        },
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
