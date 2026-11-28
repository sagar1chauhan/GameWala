from django.apps import AppConfig
from django.conf import settings


class CoreConfig(AppConfig):
    name = "core"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        if settings.XAMPP_MARIADB_COMPAT and settings.DATABASES["default"]["ENGINE"].endswith("mysql"):
            # LOCAL DEV ONLY: allow XAMPP's MariaDB 10.4 (Django 5.2 requires 10.5+).
            # Use MySQL 8 / MariaDB 10.6+ on the server.
            from django.db.backends.mysql.features import DatabaseFeatures

            def _min_version(self):
                return (10, 4) if self.connection.mysql_is_mariadb else (8, 0, 11)

            DatabaseFeatures.minimum_database_version = property(_min_version)
