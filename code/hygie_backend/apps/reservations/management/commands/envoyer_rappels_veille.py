from django.core.management.base import BaseCommand

from apps.reservations.services import rappels as service_rappels


class Command(BaseCommand):
    help = (
        "Envoie le rappel de la veille aux clients dont le lavage confirmé a lieu demain. "
        "Un seul rappel par réservation : sans danger à relancer. À planifier chaque jour en "
        "fin d'après-midi (par exemple 18h, heure d'Abidjan), éventuellement plusieurs fois."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run', action='store_true',
            help="Affiche combien de rappels partiraient, sans rien envoyer.",
        )

    def handle(self, *args, **options):
        # Aucune règle ici : la commande ne fait qu'appeler le service et afficher le résultat.
        if options['dry_run']:
            nombre = service_rappels.reservations_a_rappeler().count()
            self.stdout.write(f"{nombre} rappel(s) partiraient (simulation, rien envoyé).")
            return
        nombre = service_rappels.envoyer_rappels_veille()
        self.stdout.write(self.style.SUCCESS(f"{nombre} rappel(s) de la veille envoyé(s)."))
