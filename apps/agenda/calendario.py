"""
Calendario visual diario, semanal y mensual de entregas / ventas de bodega.
Inspirado en apps/agendamiento/calendario.py de AppWeb-Prados-Pets.
"""

import calendar
from dataclasses import dataclass
from datetime import date, time, timedelta

from django.utils import timezone

HORA_INICIO = 7   # 7:00 a. m.
HORA_FIN = 19     # 7:00 p. m.

DIAS_SEMANA = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
DIAS_CORTO = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


@dataclass
class EventoCalendario:
    despacho: object
    fecha: date
    inicio: time
    fin: time
    top_pct: float = 0.0
    alto_pct: float = 10.0

    @property
    def horario(self):
        return f"{self.inicio.strftime('%H:%M')}–{self.fin.strftime('%H:%M')}"

    @property
    def clase_css(self):
        if self.despacho.estado == "cancelada":
            return "ev-cancelada"
        if self.despacho.estado == "completada":
            return "ev-completada"
        if self.despacho.esta_atrasada:
            return "ev-atrasada"
        return f"ev-{self.despacho.tipo}"


def _construir_evento(d):
    total_min = (HORA_FIN - HORA_INICIO) * 60
    ini_min = max(0, (d.hora_inicio.hour - HORA_INICIO) * 60 + d.hora_inicio.minute)
    fin_min = max(ini_min + 30, (d.hora_fin.hour - HORA_INICIO) * 60 + d.hora_fin.minute)
    fin_min = min(total_min, fin_min)
    top_pct = round((ini_min / total_min) * 100, 2)
    alto_pct = max(7.0, round(((fin_min - ini_min) / total_min) * 100, 2))
    return EventoCalendario(
        despacho=d,
        fecha=d.fecha,
        inicio=d.hora_inicio,
        fin=d.hora_fin,
        top_pct=top_pct,
        alto_pct=alto_pct,
    )


def construir_horas():
    return [f"{h:02d}:00" for h in range(HORA_INICIO, HORA_FIN + 1)]


def construir_semana(fecha_ref, despachos):
    hoy = timezone.localdate()
    lunes = fecha_ref - timedelta(days=fecha_ref.weekday())
    por_fecha = {}
    for d in despachos:
        por_fecha.setdefault(d.fecha, []).append(_construir_evento(d))

    dias = []
    for i in range(7):
        f = lunes + timedelta(days=i)
        dias.append({
            "fecha": f,
            "nombre": DIAS_SEMANA[i],
            "corto": DIAS_CORTO[i],
            "numero": f.day,
            "es_hoy": f == hoy,
            "eventos": sorted(por_fecha.get(f, []), key=lambda e: e.inicio),
        })
    return lunes, lunes + timedelta(days=6), dias


def construir_dia(fecha_ref, despachos):
    hoy = timezone.localdate()
    eventos = sorted([_construir_evento(d) for d in despachos if d.fecha == fecha_ref], key=lambda e: e.inicio)
    return {
        "fecha": fecha_ref,
        "nombre": DIAS_SEMANA[fecha_ref.weekday()],
        "es_hoy": fecha_ref == hoy,
        "eventos": eventos,
    }


def construir_mes(fecha_ref, despachos):
    hoy = timezone.localdate()
    cal = calendar.Calendar(firstweekday=0)
    semanas_raw = cal.monthdatescalendar(fecha_ref.year, fecha_ref.month)
    por_fecha = {}
    for d in despachos:
        por_fecha.setdefault(d.fecha, []).append(_construir_evento(d))

    semanas = []
    for sem in semanas_raw:
        fila = []
        for f in sem:
            fila.append({
                "fecha": f,
                "numero": f.day,
                "en_mes": f.month == fecha_ref.month,
                "es_hoy": f == hoy,
                "eventos": sorted(por_fecha.get(f, []), key=lambda e: e.inicio),
            })
        semanas.append(fila)
    return semanas


def titulo_periodo(vista, fecha_ref, lunes=None, domingo=None):
    if vista == "dia":
        return f"{DIAS_SEMANA[fecha_ref.weekday()]} {fecha_ref.day} de {MESES[fecha_ref.month - 1]} de {fecha_ref.year}"
    if vista == "semana" and lunes and domingo:
        if lunes.month == domingo.month:
            return f"{lunes.day}–{domingo.day} de {MESES[lunes.month - 1]} de {lunes.year}"
        return f"{lunes.day} {MESES[lunes.month - 1][:3]} – {domingo.day} {MESES[domingo.month - 1][:3]} de {domingo.year}"
    return f"{MESES[fecha_ref.month - 1].capitalize()} {fecha_ref.year}"
