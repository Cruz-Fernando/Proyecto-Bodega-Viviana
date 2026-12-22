"""
Pool de conexiones a PostgreSQL (Supabase).

Reutiliza conexiones entre peticiones y evita hacer ping en cada request
si la conexión estuvo activa recientemente (misma optimización de AppWeb-Prados-Pets).
"""

import time

INACTIVIDAD_MAXIMA = 60  # segundos


def comprobar_conexion(conexion):
    """Callback check para psycopg_pool."""
    try:
        from psycopg_pool import ConnectionPool
    except ImportError:
        return
    ahora = time.monotonic()
    ultimo_uso = getattr(conexion, "_bodega_ultimo_uso", None)
    conexion._bodega_ultimo_uso = ahora
    if ultimo_uso is not None and ahora - ultimo_uso > INACTIVIDAD_MAXIMA:
        ConnectionPool.check_connection(conexion)
