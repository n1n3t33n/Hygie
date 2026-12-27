"""
Règles de gestion de l'entité Mission : création et affectation des agents.

Décisions provisoires du 22/12/2026 :
  M2 — une mission est créée par le Chef d'équipe créateur de la tournée (RG8 : il n'encadre
       que sa propre tournée), à partir d'une réservation « confirmée » qui n'a pas encore de
       mission et dont la date est celle de la tournée ;
  M3 — au moins un agent (REALISE 1..*), tout profil Agent (agent laveur ou chef) ; un agent
       ne peut pas être affecté à deux missions de même date et de même créneau (les missions
       dont la réservation est annulée ne comptent plus) ;
  M4 — les agents ne se modifient (remplacement de la liste) que tant que la mission est
       planifiée, par le Chef de la tournée ; les règles M3 sont revérifiées ;
  visibilité — Agent laveur : les missions où il est affecté ; Chef d'équipe : celles de ses
  tournées et celles où il est affecté ; Client : celles de ses réservations (lecture seule) ;
  Administrateur : toutes (l'accès effectif reste soumis à missions.view_mission, vérifié par
  la couche API) ; tout autre profil : aucune ;
  notifications (24/12/2026) — à la création, le Client et les agents affectés sont prévenus ;
  au remplacement des agents, le Client et les seuls agents nouvellement affectés.

Les agents sont verrouillés (SELECT ... FOR UPDATE, ordre de clé stable) pendant la
vérification du conflit : deux affectations simultanées du même agent sont sérialisées.
"""
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils.translation import gettext, gettext_lazy

from apps.comptes.models import Agent
from apps.comptes.models.agent import Role
from apps.missions.models import Mission, Realise
from apps.reservations.models import Reservation, StatutReservation
from apps.reservations.services.exceptions import ErreurMetier

from . import notifications
from .exceptions import ActionNonAutorisee

MESSAGE_CHEF_SEUL = gettext_lazy(
    "Seul le Chef d'équipe créateur de la tournée peut organiser ses missions."
)
MESSAGE_MISSION_DEMARREE = gettext_lazy(
    "Les agents ne peuvent plus être modifiés : la mission est déjà démarrée."
)


def _avec_relations(queryset):
    # Le détail de la réservation (client, lieu, véhicule) est chargé ici : pas de N+1.
    return queryset.select_related(
        'tournee', 'reservation__client__utilisateur', 'reservation__zone',
        'reservation__type_vehicule', 'reservation__vehicule__type_vehicule',
    ).prefetch_related('agents')


def missions_accessibles(utilisateur):
    """Missions qu'un utilisateur a le droit de voir (voir la docstring du module)."""
    role = utilisateur.get_role()
    if role == 'agent':
        filtre = Q(agents=utilisateur.agent)
    elif role == 'chef_equipe':
        filtre = Q(tournee__createur=utilisateur.agent) | Q(agents=utilisateur.agent)
    elif role == 'client':
        filtre = Q(reservation__client=utilisateur.client)
    elif role == 'administrateur':
        filtre = Q()
    else:
        return Mission.objects.none()
    return _avec_relations(Mission.objects.filter(filtre).distinct())


def _dedoublonner(agents):
    """Liste d'agents sans doublon, ordre conservé."""
    return list({agent.pk: agent for agent in agents}.values())


def affectations_du_creneau(date, creneau):
    """
    M3 : affectations (Realise) aux missions d'une date et d'un créneau, hors réservations
    annulées. Règle partagée entre le contrôle de conflit et la disponibilité des agents.
    """
    return Realise.objects.filter(
        mission__reservation__date_reservation=date,
        mission__reservation__creneau=creneau,
    ).exclude(mission__reservation__statut=StatutReservation.ANNULEE)


def _verifier_conflits_agents(agents, reservation, *, hors_mission=None):
    """M3 : aucun agent déjà pris à la même date et au même créneau."""
    occupes = affectations_du_creneau(
        reservation.date_reservation, reservation.creneau,
    ).filter(agent__in=agents)
    if hors_mission is not None:
        occupes = occupes.exclude(mission=hors_mission)
    premier = occupes.select_related('agent__utilisateur').first()
    if premier is not None:
        raise ErreurMetier(
            gettext(
                "{agent} est déjà affecté à une autre mission le même jour sur le créneau "
                "« {creneau} »."
            ).format(agent=premier.agent, creneau=reservation.get_creneau_display()),
            champ='agents',
        )


def _au_moins_un_agent(agents):
    """M3 : liste sans doublon, jamais vide."""
    agents = _dedoublonner(agents)
    if not agents:
        raise ErreurMetier(gettext("Une mission doit avoir au moins un agent."), champ='agents')
    return agents


def _verrouiller_et_verifier_agents(agents, reservation, *, hors_mission=None):
    """M3 : au moins un agent, puis verrou et contrôle de disponibilité."""
    agents = _au_moins_un_agent(agents)
    list(Agent.objects.select_for_update().filter(pk__in=[a.pk for a in agents]).order_by('pk'))
    _verifier_conflits_agents(agents, reservation, hors_mission=hors_mission)
    return agents


def _verifier_reservation(reservation, tournee):
    """M2 : réservation confirmée, sans mission, datée comme la tournée."""
    if reservation.statut != StatutReservation.CONFIRMEE:
        raise ErreurMetier(
            gettext(
                "Seule une réservation confirmée peut être planifiée (statut actuel : {statut})."
            ).format(statut=reservation.get_statut_display().lower()),
            champ='reservation',
        )
    if Mission.objects.filter(reservation=reservation).exists():
        raise ErreurMetier(gettext("Cette réservation a déjà une mission."), champ='reservation')
    if reservation.date_reservation != tournee.date_tournee:
        raise ErreurMetier(
            gettext("La date de la réservation doit être celle de la tournée."),
            champ='reservation',
        )


def _exiger_chef_de_la_tournee(chef, tournee):
    """RG8 : un Chef d'équipe n'encadre que sa propre tournée."""
    if chef.role != Role.CHEF_EQUIPE or tournee.createur_id != chef.pk:
        raise ActionNonAutorisee(MESSAGE_CHEF_SEUL)


def verifier_creation(*, chef, tournee, reservation, agents):
    """
    M2 et M3 sans rien enregistrer ni verrouiller (formulaire du back-office) : creer_mission
    refait ces contrôles sous verrou au moment d'enregistrer.
    """
    _exiger_chef_de_la_tournee(chef, tournee)
    _verifier_reservation(reservation, tournee)
    _verifier_conflits_agents(_au_moins_un_agent(agents), reservation)


def verifier_modification_agents(mission, *, chef, agents):
    """M4 sans rien enregistrer (formulaire du back-office), revérifié par modifier_agents."""
    _exiger_chef_de_la_tournee(chef, mission.tournee)
    if mission.demarree_le is not None:
        raise ErreurMetier(MESSAGE_MISSION_DEMARREE)
    _verifier_conflits_agents(
        _au_moins_un_agent(agents), mission.reservation, hors_mission=mission,
    )


def creer_mission(*, chef, tournee, reservation, agents):
    """M2 et M3 : crée la mission et affecte ses agents, en une seule transaction."""
    _exiger_chef_de_la_tournee(chef, tournee)
    with transaction.atomic():
        reservation = Reservation.objects.select_for_update().get(pk=reservation.pk)
        _verifier_reservation(reservation, tournee)
        agents = _verrouiller_et_verifier_agents(agents, reservation)
        try:
            with transaction.atomic():
                mission = Mission.objects.create(reservation=reservation, tournee=tournee)
        except IntegrityError:
            raise ErreurMetier(
                gettext("Cette réservation a déjà une mission."), champ='reservation',
            )
        Realise.objects.bulk_create([Realise(agent=a, mission=mission) for a in agents])
        notifications.mission_planifiee(mission, agents)
    return mission


def modifier_agents(mission, *, chef, agents):
    """M4 : remplace les agents d'une mission encore planifiée (règles M3 revérifiées)."""
    _exiger_chef_de_la_tournee(chef, mission.tournee)
    with transaction.atomic():
        courante = Mission.objects.select_for_update().select_related('reservation').get(
            pk=mission.pk,
        )
        if courante.demarree_le is not None:
            raise ErreurMetier(MESSAGE_MISSION_DEMARREE)
        agents = _verrouiller_et_verifier_agents(
            agents, courante.reservation, hors_mission=courante,
        )
        anciens_ids = set(Realise.objects.filter(mission=courante).values_list('agent_id', flat=True))
        Realise.objects.filter(mission=courante).delete()
        Realise.objects.bulk_create([Realise(agent=a, mission=courante) for a in agents])
        notifications.agents_modifies(courante, anciens_ids, agents)
    return mission
