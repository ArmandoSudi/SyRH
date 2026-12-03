from django.utils import timezone
from rest_framework import authentication

COMPTE_SORTI = (
    "Votre compte n'est plus actif : votre sortie de l'ARPTC est enregistrée (dernier jour de "
    "service le {jour}). Adressez-vous à la Direction des Ressources Humaines."
)


def sortie_du_compte(user):
    """The validated exit that closes a user's account: their agent is out of service
    today (exit D11), or None."""
    agent_id = getattr(user, "agent_id", None)
    if not agent_id:
        return None
    from apps.agents.models import Agent

    agent = Agent.objects.filter(pk=agent_id).first()
    return agent.sortie_au(timezone.localdate()) if agent else None


class SessionAuthentication(authentication.SessionAuthentication):
    """Session authentication that answers 401 to anonymous requests.

    Stock DRF answers 403 both to "not signed in" and to "not allowed", because
    its session class sends no WWW-Authenticate header. The frontend needs to
    tell the two apart: 401 means "sign in again", 403 means "forbidden".
    """

    def authenticate_header(self, request):
        return "Session"

    def authenticate(self, request):
        """An exited agent's open session no longer counts (exit D11): the request is
        anonymous, the frontend sends them back to sign in, where the login says why."""
        result = super().authenticate(request)
        if result is not None and sortie_du_compte(result[0]) is not None:
            return None
        return result
