from apps.reservations.services.exceptions import ErreurMetier


class ActionNonAutorisee(ErreurMetier):
    """
    L'acteur n'a pas le droit d'effectuer l'action sur cet objet (ex. un Chef d'équipe qui
    modifie les agents d'une tournée qu'il n'a pas créée, RG8). La couche API la traduit en
    403, alors qu'une ErreurMetier ordinaire devient un 400 (avec champ) ou un 409.
    """
