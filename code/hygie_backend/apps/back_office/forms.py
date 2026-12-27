from django.core.exceptions import ValidationError
from unfold.forms import AuthenticationForm

from apps.back_office.services import acces


class FormulaireConnexion(AuthenticationForm):
    """
    Connexion au back-office : téléphone, e-mail ou nom d'utilisateur (comptes/backends.py,
    règles C1 à C4). Un compte sans accès (B1) reçoit le même refus qu'un mot de passe faux :
    la page ne révèle pas quels comptes existent.
    """

    def confirm_login_allowed(self, user):
        if not acces.peut_entrer(user):
            raise ValidationError(
                self.error_messages['invalid_login'],
                code='invalid_login',
                params={'username': self.username_field.verbose_name},
            )
