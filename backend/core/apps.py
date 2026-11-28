from django.apps import AppConfig
from django.conf import settings


class CoreConfig(AppConfig):
    name = "core"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        if settings.XAMPP_MARIADB_COMPAT and settings.DATABASES["default"]["ENGINE"].endswith("mysql"):
            # LOCAL DEV ONLY: allow XAMPP's MariaDB 10.4 (Django 5.2 requires 10.5+).
            from django.db.backends.mysql.features import DatabaseFeatures

            def _min_version(self):
                return (10, 4) if self.connection.mysql_is_mariadb else (8, 0, 11)

            def _can_return(self):
                # INSERT ... RETURNING exists only from MariaDB 10.5
                return self.connection.mysql_is_mariadb and self.connection.mysql_version >= (10, 5)

            DatabaseFeatures.minimum_database_version = property(_min_version)
            DatabaseFeatures.can_return_columns_from_insert = property(_can_return)
            DatabaseFeatures.can_return_rows_from_bulk_insert = property(_can_return)