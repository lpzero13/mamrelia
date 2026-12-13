from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("ledger", "0001_initial")]
    operations = [
        migrations.RunSQL(
            f"CREATE TRIGGER keep_{name} BEFORE {action} ON ledger_{table} "
            "BEGIN SELECT RAISE(ABORT, 'Protected history'); END;",
            f"DROP TRIGGER keep_{name};",
        )
        for name, action, table in [
            ("audit", "UPDATE", "audit"),
            ("history", "DELETE", "audit"),
            ("original", "UPDATE OF content, digest, name, mime, added", "document"),
            ("file", "DELETE", "document"),
            ("entry", "DELETE", "entry"),
            ("payment", "DELETE", "payment"),
            ("money", "UPDATE OF cents, day, account, entry_id, key", "payment"),
        ]
    ]
