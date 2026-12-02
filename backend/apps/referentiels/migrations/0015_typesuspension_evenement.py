"""Each suspension type says whether it is a mise en disponibilité or a détachement
(suspensions D2). The existing rows get theirs from their name or code."""

from django.db import migrations, models


def renseigner(apps, schema_editor):
    TypeSuspension = apps.get_model("referentiels", "TypeSuspension")
    for row in TypeSuspension.objects.all():
        texte = f"{row.code} {row.nom}".lower()
        row.evenement = "disponibilite" if "dispo" in texte else "detachement"
        row.save(update_fields=["evenement"])


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0014_fonction_niveau_hierarchique_and_more")]

    operations = [
        migrations.AddField(
            model_name="typesuspension",
            name="evenement",
            field=models.CharField(
                choices=[("disponibilite", "Mise en disponibilité"), ("detachement", "Détachement")],
                default="detachement",
                help_text="Mise en disponibilité ou détachement : l'événement et le statut de l'agent.",
                max_length=20,
                verbose_name="nature",
            ),
            preserve_default=False,
        ),
        migrations.RunPython(renseigner, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="typesuspension",
            constraint=models.CheckConstraint(
                condition=models.Q(("evenement__in", ["disponibilite", "detachement"])),
                name="typesuspension_evenement_valide",
                violation_error_message="Nature de suspension inconnue.",
            ),
        ),
    ]
