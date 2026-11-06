from rest_framework import status
from rest_framework.exceptions import APIException


class InvalidTransition(APIException):
    """Action impossible dans l'état actuel (400, code `invalid_transition`)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "invalid_transition"
    default_detail = "Cette action n'est pas possible dans l'état actuel."
