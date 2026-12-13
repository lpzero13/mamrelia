from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("ledger", "0004_invoicing_assets_euer")]
    operations = [
        migrations.RunSQL(
            "CREATE TRIGGER keep_issued_invoice_del BEFORE DELETE ON ledger_invoice "
            "WHEN OLD.status != 'draft' "
            "BEGIN SELECT RAISE(ABORT, 'Protected issued invoice'); END;",
            "DROP TRIGGER keep_issued_invoice_del;",
        ),
        migrations.RunSQL(
            "CREATE TRIGGER keep_issued_invoice_upd BEFORE UPDATE OF "
            "number, kind, recipient_name, recipient_address, sender_snapshot, "
            "issue_day, net_cents, vat_cents, gross_cents, pdf_document_id, entry_id, issued_at "
            "ON ledger_invoice WHEN OLD.status != 'draft' "
            "BEGIN SELECT RAISE(ABORT, 'Protected issued invoice'); END;",
            "DROP TRIGGER keep_issued_invoice_upd;",
        ),
        migrations.RunSQL(
            "CREATE TRIGGER keep_snapshot_upd BEFORE UPDATE ON ledger_yearsnapshot "
            "BEGIN SELECT RAISE(ABORT, 'Protected year snapshot'); END;",
            "DROP TRIGGER keep_snapshot_upd;",
        ),
        migrations.RunSQL(
            "CREATE TRIGGER keep_snapshot_del BEFORE DELETE ON ledger_yearsnapshot "
            "BEGIN SELECT RAISE(ABORT, 'Protected year snapshot'); END;",
            "DROP TRIGGER keep_snapshot_del;",
        ),
    ]
