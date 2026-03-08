"""
Создание расширения PostGIS и таблицы draw_lines в целевой БД PostgreSQL.
Запуск: python manage.py setup_postgres_export
Параметры подключения берутся из settings.POSTGRES_EXPORT.
"""
from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = 'Создаёт расширение PostGIS и таблицу draw_lines в БД из POSTGRES_EXPORT'

    def handle(self, *args, **options):
        try:
            import psycopg2
            from psycopg2 import sql
        except ImportError:
            self.stderr.write(self.style.ERROR('Установите psycopg2-binary: poetry add psycopg2-binary'))
            return

        conf = getattr(settings, 'POSTGRES_EXPORT', {})
        if not conf.get('host') or not conf.get('dbname'):
            self.stderr.write(self.style.ERROR('В settings.POSTGRES_EXPORT задайте host и dbname'))
            return

        conn_params = {
            'host': conf.get('host'),
            'port': conf.get('port', 5432),
            'dbname': conf.get('dbname'),
            'user': conf.get('user'),
            'password': conf.get('password', ''),
        }
        table_name = conf.get('table', 'draw_lines')

        self.stdout.write(f'Подключение к {conn_params["host"]}:{conn_params["port"]}/{conn_params["dbname"]}...')

        try:
            conn = psycopg2.connect(**conn_params)
            conn.autocommit = True
            cur = conn.cursor()

            cur.execute('CREATE EXTENSION IF NOT EXISTS postgis;')
            self.stdout.write(self.style.SUCCESS('Расширение PostGIS: создано или уже есть'))

            # Таблица для линий: draw_id — связь с чертежом (для upsert и удаления), name, geom
            cur.execute(sql.SQL("""
                CREATE TABLE IF NOT EXISTS {} (
                    id SERIAL PRIMARY KEY,
                    draw_id INTEGER UNIQUE,
                    name VARCHAR(255),
                    geom GEOMETRY(LineString, 32636),
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
            """).format(sql.Identifier(table_name)))
            self.stdout.write(self.style.SUCCESS(f'Таблица {table_name}: создана или уже есть'))
            # Добавить колонку draw_id, если таблица создана ранее без неё
            cur.execute(sql.SQL("ALTER TABLE {} ADD COLUMN IF NOT EXISTS draw_id INTEGER UNIQUE;").format(sql.Identifier(table_name)))

            cur.close()
            conn.close()
            self.stdout.write(self.style.SUCCESS('Готово. Можно использовать кнопку «Отправить» для экспорта.'))
        except Exception as e:
            self.stderr.write(self.style.ERROR(f'Ошибка: {e}'))
