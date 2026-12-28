"""The five templates SyRH starts with (document templates D6); HR corrects their wording (Q79)."""

from django.db import migrations

DRH = "Le Directeur des Ressources humaines"
DG = "Le Directeur général"
MODELES = [
    ("AS", "Attestation de service", "attestation", "ATTESTATION DE SERVICE", DRH, """\
Je soussigné, Directeur des Ressources humaines de l'Autorité de Régulation de la Poste et des Télécommunications du Congo (ARPTC), atteste que :

**{{civilite}} {{nom_complet}}**, né{{e}} à {{lieu_naissance}} le {{date_naissance}}, de nationalité {{nationalite}}, matricule {{matricule}},

est au service de l'ARPTC depuis le {{date_engagement}} (contrat : {{type_contrat}}). À ce jour, {{il}} exerce la fonction de **{{fonction}}** ({{service}}), au grade de « {{grade}} ».

La présente attestation est délivrée à l'intéressé{{e}} pour servir et valoir ce que de droit."""),
    ("CFS", "Certificat de fin de service", "attestation", "CERTIFICAT DE FIN DE SERVICE", DRH, """\
Je soussigné, Directeur des Ressources humaines de l'Autorité de Régulation de la Poste et des Télécommunications du Congo (ARPTC), certifie que :

**{{civilite}} {{nom_complet}}**, né{{e}} à {{lieu_naissance}} le {{date_naissance}}, matricule {{matricule}},

a été au service de l'ARPTC du {{date_engagement}} au **{{date_sortie}}**, soit {{anciennete}}.

À cette dernière date, {{il}} exerçait la fonction de {{fonction}} ({{service}}), au grade de « {{grade}} ».

Le présent certificat est délivré à l'intéressé{{e}} pour servir et valoir ce que de droit."""),
    ("DP", "Décision de promotion", "decision", "DÉCISION PORTANT PROMOTION EN GRADE", DG, """\
Le Directeur général de l'Autorité de Régulation de la Poste et des Télécommunications du Congo,

Vu le statut du personnel de l'ARPTC ;

Vu le dossier de {{civilite}} {{nom_complet}}, matricule {{matricule}} ;

**DÉCIDE :**

**Article 1.** {{civilite}} {{nom_complet}}, {{fonction}}, est promu{{e}} du grade de « {{ancien_grade}} », échelon {{ancien_echelon}}, au grade de **« {{grade}} »**, échelon {{echelon}}.

**Article 2.** La présente décision prend effet le {{date_classement}}.

**Article 3.** La Direction des Ressources humaines est chargée de son exécution."""),
    ("DM", "Décision de mutation", "decision", "DÉCISION PORTANT MUTATION", DG, """\
Le Directeur général de l'Autorité de Régulation de la Poste et des Télécommunications du Congo,

Vu le statut du personnel de l'ARPTC ;

Vu les nécessités du service ;

**DÉCIDE :**

**Article 1.** {{civilite}} {{nom_complet}}, matricule {{matricule}}, précédemment {{ancienne_fonction}} ({{ancien_service}}), est affecté{{e}} à l'unité suivante : **{{service}}**, en qualité de {{fonction}}.

**Article 2.** La présente décision prend effet le {{date_affectation}}.

**Article 3.** La Direction des Ressources humaines est chargée de son exécution."""),
    ("LT", "Courrier à un agent", "courrier", "", DRH, """\
À {{civilite}} {{nom_complet}}
Matricule {{matricule}}
{{fonction}}, {{service}}

**Objet :** [à compléter : objet]

{{civilite}},

[à compléter : texte]

Veuillez agréer, {{civilite}}, l'expression de mes salutations distinguées."""),
]  # fmt: skip


def creer(apps, schema_editor):
    ModeleDocument = apps.get_model("editions", "ModeleDocument")
    for code, nom, genre, titre, signataire, corps in MODELES:
        ModeleDocument.objects.get_or_create(code=code, defaults={
            "nom": nom, "genre": genre, "titre": titre, "signataire": signataire, "corps": corps,
        })  # fmt: skip


class Migration(migrations.Migration):
    dependencies = [("editions", "0001_initial")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
