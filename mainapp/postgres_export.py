# Экспорт линии в PostgreSQL (PostGIS). После поднятия проекта создать таблицу и прописать host/port/dbname в settings.

import math
import logging

from django.conf import settings

logger = logging.getLogger(__name__)


def points_from_azimuth_distances(pairs, start_easting=None, start_northing=None):
    """
    Строит цепочку точек в UTM по парам (азимут_град, расстояние_м).
    Азимут: 0 = север, 90 = восток.
    Возвращает список кортежей (easting, northing).
    """
    if start_easting is None:
        start_easting = getattr(
            settings, 'UTM_ZONE_36N_START_EASTING', 530322.58
        )
    if start_northing is None:
        start_northing = getattr(
            settings, 'UTM_ZONE_36N_START_NORTHING', 6611421.11
        )
    points = [(start_easting, start_northing)]
    e, n = start_easting, start_northing
    for azimuth_deg, distance_m in pairs:
        azimuth_rad = math.radians(float(azimuth_deg))
        # север = 0°, восток = 90°: delta_n = d*cos(α), delta_e = d*sin(α)
        delta_n = distance_m * math.cos(azimuth_rad)
        delta_e = distance_m * math.sin(azimuth_rad)
        e += delta_e
        n += delta_n
        points.append((e, n))
    return points


def send_linestring_to_postgres(list_of_tuples_utm, draw_name=None, draw_id=None):
    """
    Отправляет линию в PostgreSQL. Список точек — пары (easting, northing) в UTM 36N.
    Если передан draw_id — выполняется upsert (при повторной отправке обновляется существующая запись).
    """
    try:
        import psycopg2
        from psycopg2 import sql
    except ImportError:
        logger.warning('psycopg2 не установлен, экспорт в PostgreSQL недоступен')
        return {'ok': False, 'message': 'psycopg2 не установлен'}

    conf = getattr(settings, 'POSTGRES_EXPORT', {})
    if not conf.get('host') or not conf.get('dbname'):
        wkt = 'LINESTRING(' + ','.join(f'{x} {y}' for x, y in list_of_tuples_utm) + ')'
        logger.info('POSTGRES_EXPORT не настроен, заглушка. WKT: %s', wkt[:200])
        return {'ok': True, 'stub': True, 'message': 'Ожидание настройки PostgreSQL'}

    conn_params = {
        'host': conf.get('host', 'localhost'),
        'port': conf.get('port', 5432),
        'dbname': conf.get('dbname', 'abris_export'),
        'user': conf.get('user', ''),
        'password': conf.get('password', ''),
    }
    table = conf.get('table', 'draw_lines')
    name = draw_name or 'draw'

    # SRID 32636 = WGS 84 / UTM zone 36N
    wkt = 'LINESTRING(' + ','.join(f'{x} {y}' for x, y in list_of_tuples_utm) + ')'

    try:
        conn = psycopg2.connect(**conn_params)
        cur = conn.cursor()
        table_ident = sql.Identifier(table)
        if draw_id is not None:
            # Upsert: при повторной отправке обновляем запись с данным draw_id
            cur.execute(sql.SQL("""
                INSERT INTO {} (draw_id, name, geom)
                VALUES (%s, %s, ST_GeomFromText(%s, 32636))
                ON CONFLICT (draw_id) DO UPDATE SET
                    name = EXCLUDED.name,
                    geom = EXCLUDED.geom
            """).format(table_ident), (draw_id, name, wkt))
            msg = 'Обновлено в PostgreSQL'
        else:
            cur.execute(sql.SQL("INSERT INTO {} (name, geom) VALUES (%s, ST_GeomFromText(%s, 32636))").format(table_ident), (name, wkt))
            msg = 'Записано в PostgreSQL'
        conn.commit()
        cur.close()
        conn.close()
        return {'ok': True, 'message': msg}
    except Exception as e:
        logger.exception('Ошибка записи в PostgreSQL: %s', e)
        return {'ok': False, 'message': str(e)}


def delete_draw_from_postgres(draw_id):
    """
    Удаляет запись чертежа из PostgreSQL (только из draw_lines, в SQLite остаётся).
    Возвращает dict с ok и message.
    """
    try:
        import psycopg2
        from psycopg2 import sql
    except ImportError:
        return {'ok': False, 'message': 'psycopg2 не установлен'}

    conf = getattr(settings, 'POSTGRES_EXPORT', {})
    if not conf.get('host') or not conf.get('dbname'):
        return {'ok': True, 'stub': True, 'message': 'PostgreSQL не настроен'}

    conn_params = {
        'host': conf.get('host', 'localhost'),
        'port': conf.get('port', 5432),
        'dbname': conf.get('dbname', 'abris_export'),
        'user': conf.get('user', ''),
        'password': conf.get('password', ''),
    }
    table = conf.get('table', 'draw_lines')

    try:
        conn = psycopg2.connect(**conn_params)
        cur = conn.cursor()
        cur.execute(sql.SQL("DELETE FROM {} WHERE draw_id = %s").format(sql.Identifier(table)), (draw_id,))
        conn.commit()
        cur.close()
        conn.close()
        return {'ok': True, 'message': 'Удалено из PostgreSQL'}
    except Exception as e:
        logger.exception('Ошибка удаления из PostgreSQL: %s', e)
        return {'ok': False, 'message': str(e)}
