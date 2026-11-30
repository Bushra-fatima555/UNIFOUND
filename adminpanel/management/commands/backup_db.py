
import sqlite3
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connections


class Command(BaseCommand):
    help = "Create and verify a backup of the SQLite database."

    def handle(self, *args, **options):
        database_settings = settings.DATABASES["default"]

        if database_settings["ENGINE"] != "django.db.backends.sqlite3":
            raise CommandError("This backup command supports SQLite only.")

        database_path = Path(database_settings["NAME"])

        if not database_path.is_file():
            raise CommandError(
                f"Database file not found: {database_path}"
            )

        backup_dir = Path(settings.BASE_DIR) / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = backup_dir / f"unifound_backup_{timestamp}.sqlite3"
        temp_path = backup_path.with_suffix(".tmp")

        db_connection = connections["default"]
        destination = None

        try:
            db_connection.ensure_connection()
            source = db_connection.connection

            destination = sqlite3.connect(str(temp_path))

            # Create a consistent SQLite backup.
            source.backup(destination)

            # Verify database integrity.
            result = destination.execute(
                "PRAGMA integrity_check"
            ).fetchone()

            destination.close()
            destination = None

            if not result or result[0] != "ok":
                raise CommandError("Backup integrity verification failed.")

            # Publish the verified backup.
            temp_path.replace(backup_path)

            self.stdout.write(
                self.style.SUCCESS(
                    f"Backup created successfully: {backup_path}"
                )
            )

            self.stdout.write(
                self.style.SUCCESS("Database integrity: OK")
            )

            self.stdout.write(
                f"Backup size: {backup_path.stat().st_size:,} bytes"
            )

        except Exception as error:
            if destination is not None:
                destination.close()

            if temp_path.exists():
                temp_path.unlink()

            if isinstance(error, CommandError):
                raise

            raise CommandError(f"Backup failed: {error}") from error
