import time

from django.contrib.auth import authenticate, update_session_auth_hash
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.db import transaction
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.audit import service
from apps.audit.models import COMPTES
from apps.core.messagerie import MotDePasseIndechiffrable, chiffrer

from . import securite
from .authentication import COMPTE_SORTI, SessionAuthentication, sortie_du_compte
from .models import User
from .serializers import (
    CodeSerializer,
    LoginSerializer,
    PasswordChangeSerializer,
    PreferencesSerializer,
    UserSerializer,
)

# One message for every failure, so the API never reveals which accounts exist.
LOGIN_ERROR = "Identifiant ou mot de passe incorrect."
VERROUILLE = (
    "Trop d'échecs de connexion. Réessayez dans 15 minutes, ou adressez-vous à l'administrateur "
    "du système."
)
CODE_FAUX = "Code incorrect ou déjà utilisé. Saisissez le code affiché maintenant."
ETAPE_EXPIREE = "Le délai est dépassé. Saisissez à nouveau votre mot de passe."
ILLISIBLE = (
    "La double authentification de ce compte ne peut plus être vérifiée. Adressez-vous à "
    "l'administrateur du système."
)
# Who gave a right password and owes a code, in a session that is nobody's yet.
ATTENTE = "double"
ETAPE_SECONDES = 600


@ensure_csrf_cookie
@api_view(["GET"])
@permission_classes([AllowAny])
def csrf(request):
    """Set the CSRF cookie the SPA needs before its first unsafe request."""
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    # DRF only checks CSRF for requests that already carry a session, so an
    # anonymous login would otherwise be open to login CSRF.
    SessionAuthentication().enforce_csrf(request)

    serializer = LoginSerializer(data=request.data)
    if not serializer.is_valid():
        raise ValidationError({"non_field_errors": [LOGIN_ERROR]})
    identifiant = serializer.validated_data["username"]
    if not securite.tenter(identifiant):
        raise ValidationError({"non_field_errors": [VERROUILLE]})
    # Unknown username, wrong password and inactive account all give None.
    user = authenticate(request, **serializer.validated_data)
    if user is None:
        verrouille = securite.echouer(identifiant)
        raise ValidationError({"non_field_errors": [VERROUILLE if verrouille else LOGIN_ERROR]})
    sortie = sortie_du_compte(user)  # exit D11
    if sortie is not None:
        raise ValidationError(
            {
                "non_field_errors": [
                    COMPTE_SORTI.format(jour=sortie.date_sortie.strftime("%d/%m/%Y"))
                ]
            }
        )

    if securite.double_requise(user):
        return _demander_le_code(request, user, identifiant)
    return _ouvrir(request, user, identifiant)


def _ouvrir(request, user, identifiant):
    securite.reussir(identifiant)
    auth_login(request, user)  # rotates the session key and the CSRF token
    return Response(UserSerializer(user).data)


def _demander_le_code(request, user, identifiant):
    """The password is right: the session keeps who it was, and opens nothing (hardening D3)."""
    securite.rendre(identifiant)
    attente = {
        "user": user.pk,
        "identifiant": identifiant,
        "empreinte": user.get_session_auth_hash(),
        "expire": time.time() + ETAPE_SECONDES,
    }
    reponse: dict = {"etape": "code"}
    if user.double_depuis is None:
        secret = securite.nouveau_secret()
        attente["secret"] = chiffrer(secret)
        reponse = {"etape": "activation", **securite.activation(user, secret)}
    request.session.flush()
    request.session[ATTENTE] = attente
    return Response(reponse)


@api_view(["POST"])
@permission_classes([AllowAny])
def login_code(request):
    """POST /api/auth/login/code/: the second step, with the code of the phone."""
    SessionAuthentication().enforce_csrf(request)
    attente = request.session.get(ATTENTE) or {}
    user = User.objects.filter(pk=attente.get("user"), is_active=True).first()
    if (
        user is None
        or attente["expire"] < time.time()
        # A password changed since, or a phone set up since.
        or not constant_time_compare(attente["empreinte"], user.get_session_auth_hash())
        or ("secret" in attente) != (user.double_depuis is None)
    ):
        request.session.flush()
        raise ValidationError({"non_field_errors": [ETAPE_EXPIREE], "etape": "identifiants"})
    serializer = CodeSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    identifiant = attente["identifiant"]
    if not securite.tenter(identifiant):
        raise ValidationError({"non_field_errors": [VERROUILLE]})
    try:
        juste = securite.verifier(
            user, serializer.validated_data["code"], attente.get("secret", "")
        )
    except MotDePasseIndechiffrable as error:
        raise ValidationError({"non_field_errors": [ILLISIBLE]}) from error
    if not juste:
        verrouille = securite.echouer(identifiant)
        raise ValidationError({"non_field_errors": [VERROUILLE if verrouille else CODE_FAUX]})
    del request.session[ATTENTE]
    return _ouvrir(request, user, identifiant)


@api_view(["POST"])
def logout(request):
    auth_logout(request)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
def me(request):
    return Response(UserSerializer(request.user).data)


@api_view(["PATCH"])
def preferences(request):
    """PATCH /api/auth/preferences/: the user's own settings (notifications D10), audited
    like the other account changes. Answers the updated user, as `me` does."""
    user = request.user
    serializer = PreferencesSerializer(user, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    champs = list(serializer.validated_data)
    with transaction.atomic():
        before = service.snapshot(user, champs)
        serializer.save()
        changes = service.changes(user._meta.model, before, service.snapshot(user, champs))
        if changes:
            service.record(user, service.Action.MODIFICATION, changes, module=COMPTES, auteur=user)
    return Response(UserSerializer(user).data)


@api_view(["POST"])
def change_password(request):
    serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
    serializer.is_valid(raise_exception=True)

    user = request.user
    with transaction.atomic():
        before = service.snapshot(user, ["password"])
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        service.record(
            user,
            service.Action.MODIFICATION,
            service.changes(user._meta.model, before, service.snapshot(user, ["password"])),
            module=COMPTES,
            auteur=user,
        )
    # Keeps this session valid; the user's other sessions stop authenticating.
    update_session_auth_hash(request, request.user)
    return Response(status=status.HTTP_204_NO_CONTENT)
