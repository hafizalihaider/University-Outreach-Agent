"""One-time upgrader for the University Outreach Agent database.py.

Place beside database.py and run: python upgrade_database.py
A backup is created before the source file is changed.
"""
from pathlib import Path
import py_compile
import shutil
import sys

TARGET = Path(__file__).resolve().parent / "database.py"


def replace_required(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one source match, found {count}.")
    return text.replace(old, new, 1)


def patch_method(source, method_name, next_marker, patcher):
    start = source.index(f"    def {method_name}(")
    end = source.index(next_marker, start)
    segment = source[start:end]
    return source[:start] + patcher(segment) + source[end:]


def main():
    if not TARGET.is_file():
        print(f"ERROR: database.py not found beside {Path(__file__).name}.")
        return 1

    original = TARGET.read_text(encoding="utf-8")
    updated = original

    try:
        updated = replace_required(
            updated,
            '            self._ensure_column(\n                connection, "universities", "archived_at", "TEXT"\n            )\n',
            '            self._ensure_column(\n                connection, "universities", "archived_at", "TEXT"\n            )\n'
            '            self._ensure_column(connection, "universities", "website", "TEXT")\n'
            '            self._ensure_column(connection, "universities", "host_courses", "TEXT")\n'
            '            self._ensure_column(connection, "universities", "uet_remaining_courses", "TEXT")\n',
            "university-column migration",
        )

        def patch_add(segment):
            segment = replace_required(
                segment,
                '        current_status="Not Contacted"\n    ):',
                '        current_status="Not Contacted",\n'
                '        website="",\n'
                '        host_courses="",\n'
                '        uet_remaining_courses=""\n'
                '    ):',
                "add_university signature",
            )
            segment = replace_required(
                segment,
                '        email = email.strip().lower()\n',
                '        email = email.strip().lower()\n'
                '        website = (website or "").strip()\n'
                '        host_courses = (host_courses or "").strip()\n'
                '        uet_remaining_courses = (uet_remaining_courses or "").strip()\n',
                "add_university normalization",
            )
            segment = replace_required(
                segment,
                '''                    updated_at,
                    archived_at
                )
                VALUES (?, ?, ?, ?, ?, ?, NULL)
            """, (
                name,
                country,
                email,
                current_status,
                timestamp,
                timestamp
            ))''',
                '''                    updated_at,
                    archived_at,
                    website,
                    host_courses,
                    uet_remaining_courses
                )
                VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, ?)
            """, (
                name,
                country,
                email,
                current_status,
                timestamp,
                timestamp,
                website,
                host_courses,
                uet_remaining_courses
            ))''',
                "add_university INSERT",
            )
            return segment

        updated = patch_method(
            updated, "add_university", "    def get_universities(", patch_add
        )

        def patch_update(segment):
            segment = replace_required(
                segment,
                '    def update_university(self, university_id, name, country, email):',
                '    def update_university(\n'
                '        self, university_id, name, country, email, website="",\n'
                '        current_status=None, host_courses="", uet_remaining_courses=""\n'
                '    ):',
                "update_university signature",
            )
            segment = replace_required(
                segment,
                '        email = email.strip().lower()\n',
                '        email = email.strip().lower()\n'
                '        website = (website or "").strip()\n'
                '        host_courses = (host_courses or "").strip()\n'
                '        uet_remaining_courses = (uet_remaining_courses or "").strip()\n',
                "update_university normalization",
            )
            segment = replace_required(
                segment,
                '        if not name or not country or not email:',
                '        if current_status is not None and current_status not in STATUSES:\n'
                '            raise ValueError(f"Invalid university status: {current_status}")\n\n'
                '        if not name or not country or not email:',
                "update_university status validation",
            )
            segment = replace_required(
                segment,
                '                SELECT university_name\n',
                '                SELECT university_name, current_status\n',
                "update_university previous status lookup",
            )
            segment = replace_required(
                segment,
                '''                SET university_name = ?,
                    country = ?,
                    email = ?,
                    updated_at = ?
                WHERE id = ?
                  AND archived_at IS NULL
            """, (
                name,
                country,
                email,
                local_timestamp(),
                university_id
            ))''',
                '''                SET university_name = ?,
                    country = ?,
                    email = ?,
                    website = ?,
                    current_status = COALESCE(?, current_status),
                    host_courses = ?,
                    uet_remaining_courses = ?,
                    updated_at = ?
                WHERE id = ?
                  AND archived_at IS NULL
            """, (
                name,
                country,
                email,
                website,
                current_status,
                host_courses,
                uet_remaining_courses,
                local_timestamp(),
                university_id
            ))''',
                "update_university UPDATE",
            )
            segment = replace_required(
                segment,
                '            self._record_event(\n                connection,\n                university_id,\n                "University Updated",',
                '            if current_status is not None and university["current_status"] != current_status:\n'
                '                self._record_event(\n'
                '                    connection, university_id, "Status Changed",\n'
                '                    university["current_status"], current_status,\n'
                '                    f"{name}: {university[\'current_status\']} -> {current_status}"\n'
                '                )\n\n'
                '            self._record_event(\n'
                '                connection,\n'
                '                university_id,\n'
                '                "University Updated",',
                "update_university status activity",
            )
            return segment

        updated = patch_method(
            updated,
            "update_university",
            "    # ---------------------------------------------------------\n    # PERMANENT DELETION",
            patch_update,
        )

        compile(TARGET.name, TARGET.name, "exec")
    except Exception as exc:
        print(f"ERROR: {exc}")
        print("No changes were written.")
        return 1

    backup = TARGET.with_suffix(TARGET.suffix + ".backup")
    if backup.exists():
        print(f"ERROR: Backup already exists: {backup}")
        print("Rename or move it before running this upgrader again.")
        return 1

    shutil.copy2(TARGET, backup)
    TARGET.write_text(updated, encoding="utf-8")
    try:
        py_compile.compile(str(TARGET), doraise=True)
    except Exception as exc:
        shutil.copy2(backup, TARGET)
        print(f"ERROR: Syntax validation failed; original restored: {exc}")
        return 1

    print("SUCCESS: database.py upgraded and syntax-checked.")
    print(f"Backup created: {backup}")
    print("The SQLite database receives the three new columns on next app startup.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
