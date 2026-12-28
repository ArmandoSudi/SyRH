"""Ends the sessions left alone (hardening D8)."""

import time

from django.conf import settings
from django.contrib.auth import SESSION_KEY

ACTIVITE = "activite"
OUVERTURE = "ouverture"
# The activity is written once a minute at most.
FINESSE = 60


def commencer(sender, request, **kwargs):
    """At sign-in, so that the first request after it writes nothing."""
    request.session[OUVERTURE] = request.session[ACTIVITE] = int(time.time())


def terminer_les_sessions_inactives(get_response):
    def middleware(request):
        # No cookie, no session to read.
        if settings.SESSION_COOKIE_NAME in request.COOKIES and SESSION_KEY in request.session:
            session, maintenant = request.session, int(time.time())
            ouverture = session.setdefault(OUVERTURE, maintenant)
            activite = session.get(ACTIVITE, 0)
            if (
                maintenant - (activite or maintenant) > settings.SYRH_INACTIVITE * 60
                or maintenant - ouverture > settings.SESSION_COOKIE_AGE
            ):
                session.flush()
            elif maintenant - activite >= FINESSE:
                session[ACTIVITE] = maintenant
        return get_response(request)

    return middleware
