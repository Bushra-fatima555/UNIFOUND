
import sqlite3
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connections


class Command(BaseCommand):
    help = "Restore the SQLite database from a verified backup."

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            type=str,
            help="Name of the backup file to restore."
        )
        parser.add_argument(
            "--yes",
            action="store_true",
            help="Confirm database replacement."
        )

    def handle(self, *args, **options):
        db_settings = settings.DATABASES["default"]

        if db_settings["ENGINE"] != "django.db.backends.sqlite3":
            raise CommandError("SQLite databases only.")

        database_path = Path(db_settings["NAME"])
        backup_dir = Path(settings.BASE_DIR) / "backups"

        backup_files = sorted(
            backup_dir.glob("unifound_backup_*.sqlite3"),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )

        if not backup_files:
            raise CommandError("No backup files found.")

        filename = options["file"]

        if filename:
            selected = (backup_dir / filename).resolve()

            if selected.parent != backup_dir.resolve():
                raise CommandError("Invalid backup path.")

            if selected not in backup_files:
                raise CommandError("Selected backup does not exist.")
        else:
            self.stdout.write("Available backups:")

            for index, backup in enumerate(backup_files, start=1):
                self.stdout.write(
                    f"{index}. {backup.name}"
                )

            choice = input("Enter backup number: ")

            try:
                selected = backup_files[int(choice) - 1]
            except (ValueError, IndexError):
                raise CommandError("Invalid selection.")

        # Verify selected backup before restoration.
        try:
            with sqlite3.connect(
                f"file:{selected.as_posix()}?mode=ro",
                uri=True
            ) as test_db:
                result = test_db.execute(
                    "PRAGMA integrity_check"
                ).fetchone()

                if not result or result[0] != "ok":
                    raise CommandError("Backup integrity check failed.")

        except sqlite3.Error as error:
            raise CommandError(
                f"Cannot read backup: {error}"
            ) from error

        self.stdout.write(f"Selected: {selected.name}")

        if not options["yes"]:
            confirmation = input(
                "This replaces your current database. Type RESTORE to continue: "
            )

            if confirmation != "RESTORE":
                self.stdout.write("Restoration cancelled.")
                return

        safety_dir = Path(settings.BASE_DIR) / "backups"
        safety_path = safety_dir / "before_restore_safety.sqlite3"
        temp_path = database_path.with_name(
            database_path.name + ".restore.tmp"
        )

        db_connection = connections["default"]

        try:
            # Close Django's connection before replacement.
            db_connection.close()

            # Preserve the current database.
            with sqlite3.connect(str(database_path)) as source:
                with sqlite3.connect(str(safety_path)) as destination:
                    source.backup(destination)

            # Restore into a temporary database first.
            with sqlite3.connect(str(selected)) as source:
                with sqlite3.connect(str(temp_path)) as destination:
                    source.backup(destination)

            # Verify the restored temporary database.
            with sqlite3.connect(str(temp_path)) as check_db:
                result = check_db.execute(
                    "PRAGMA integrity_check"
                ).fetchone()

                if not result or result[0] != "ok":
                    raise CommandError(
                        "Restored database verification failed."
                    )

            temp_path.replace(database_path)

            self.stdout.write(
                self.style.SUCCESS(
                    f"Database restored from {selected.name}"
                )
            )

            self.stdout.write(
                self.style.SUCCESS(
                    f"Previous database saved at {safety_path}"
                )
            )

        except Exception as error:
            if temp_path.exists():
                temp_path.unlink()

            if isinstance(error, CommandError):
                raise

            raise CommandError(
                f"Recovery failed: {error}"
            ) from error

        finally:
            db_connection.close()
