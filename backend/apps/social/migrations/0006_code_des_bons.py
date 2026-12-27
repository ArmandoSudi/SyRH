"""A verification code for the vouchers already issued (voucher printing D3). The next migration
makes it required and unique. Nothing else on them changes."""

import secrets

from django.db import migrations, models

ALPHABET = "23456789ABCDEFGHJKMNPQRSTVWXYZ"


def donner(apps, schema_editor):
    BonDeSoins = apps.get_model("social", "BonDeSoins")
    pris = set()
    lot = []
    for bon in BonDeSoins.objects.filter(code=None).only("pk").iterator():
        code = None
        while code is None or code in pris:
            code = "".join(secrets.choice(ALPHABET) for _ in range(8))
        pris.add(code)
        bon.code = code
        lot.append(bon)
    BonDeSoins.objects.bulk_update(lot, ["code"], batch_size=1000)


class Migration(migrations.Migration):
    dependencies = [("social", "0005_bons_urgence")]

    operations = [
        migrations.AddField(
            model_name="bondesoins",
            name="code",
            field=models.CharField(
                editable=False, max_length=8, null=True, verbose_name="code de vérification"
            ),
        ),
        migrations.RunPython(donner, migrations.RunPython.noop),
    ]
