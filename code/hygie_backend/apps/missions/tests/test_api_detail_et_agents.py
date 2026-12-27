"""
Détail de la réservation dans une mission et liste des agents pour le Chef d'équipe
(décisions provisoires du 22/12/2026).
"""
from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.reservations.models import Creneau, StatutReservation

from .fabriques import (
    GROUPE_MISSIONS, creer_administrateur, creer_agent, creer_chef, creer_client,
    creer_mission, creer_reservation, creer_superuser, creer_tournee, creer_vehicule, creer_zone,
    dans, reservation_confirmee,
)

URL_MISSIONS = reverse('missions:mission-list-create')
URL_AGENTS = reverse('missions:agent-list')
GROUPE_UTILISATEURS = 'Administrateur - Gérer les utilisateurs'


class DetailReservationTests(APITestCase):

    def setUp(self):
        self.chef = creer_chef()
        self.agent = creer_agent()
        self.zone = creer_zone('Cocody Angré')
        self.client_hygie = creer_client(point_eau=False, zone=self.zone)
        self.vehicule = creer_vehicule(self.client_hygie)
        self.tournee = creer_tournee(self.chef)
        self.reservation = reservation_confirmee(
            date=self.tournee.date_tournee, creneau=Creneau.SOIR,
            client=self.client_hygie, vehicule=self.vehicule,
            repere='Immeuble Les Palmiers, 3e étage',
            latitude=Decimal('5.359951'), longitude=Decimal('-3.996641'),
        )
        self.mission = creer_mission(self.tournee, [self.agent], reservation=self.reservation)

    def _detail(self, utilisateur):
        self.client.force_authenticate(user=utilisateur)
        reponse = self.client.get(
            reverse('missions:mission-detail', args=[self.mission.pk]),
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        return reponse.data['detail_reservation']

    def test_detail_complet_pour_l_agent_affecte(self):
        detail = self._detail(self.agent.utilisateur)
        utilisateur = self.client_hygie.utilisateur
        self.assertEqual(detail['date_reservation'], self.tournee.date_tournee)
        self.assertEqual(detail['creneau'], 'soir')
        self.assertEqual(detail['statut'], StatutReservation.CONFIRMEE)
        self.assertEqual(detail['client'], {
            'id': self.client_hygie.pk, 'nom': utilisateur.last_name,
            'prenom': utilisateur.first_name, 'telephone': utilisateur.telephone,
        })
        self.assertEqual(detail['lieu'], {
            'zone': {
                'id_zone': self.zone.pk, 'nom': 'Cocody Angré',
                'type_zone': self.zone.type_zone,
            },
            'repere': 'Immeuble Les Palmiers, 3e étage',
            'latitude': '5.359951', 'longitude': '-3.996641',
        })
        self.assertNotIn('point_eau_disponible', detail)
        self.assertEqual(detail['vehicule'], {
            'id_vehicule': self.vehicule.pk,
            'immatriculation': self.vehicule.immatriculation,
            'type_vehicule': self.vehicule.type_vehicule.nom,
        })

    def test_lieu_fige_malgre_un_changement_de_profil(self):
        autre_zone = creer_zone('Marcory Zone 4')
        self.client_hygie.zone = autre_zone
        self.client_hygie.repere = 'Nouvelle adresse'
        self.client_hygie.save()
        lieu = self._detail(self.agent.utilisateur)['lieu']
        self.assertEqual(lieu['zone']['id_zone'], self.zone.pk)
        self.assertEqual(lieu['repere'], 'Immeuble Les Palmiers, 3e étage')

    def test_vehicule_absent_donne_null(self):
        reservation = reservation_confirmee(date=self.tournee.date_tournee)
        mission = creer_mission(self.tournee, [self.agent], reservation=reservation)
        self.client.force_authenticate(user=self.agent.utilisateur)
        reponse = self.client.get(reverse('missions:mission-detail', args=[mission.pk]))
        self.assertIsNone(reponse.data['detail_reservation']['vehicule'])

    def test_visible_par_tous_ceux_qui_voient_la_mission(self):
        visiteurs = (
            self.chef.utilisateur, self.client_hygie.utilisateur,
            creer_administrateur(GROUPE_MISSIONS).utilisateur, creer_superuser(),
        )
        for utilisateur in visiteurs:
            self.assertEqual(self._detail(utilisateur)['creneau'], 'soir')

    def test_regles_de_visibilite_inchangees(self):
        self.client.force_authenticate(user=creer_agent().utilisateur)
        reponse = self.client.get(reverse('missions:mission-detail', args=[self.mission.pk]))
        self.assertEqual(reponse.status_code, status.HTTP_404_NOT_FOUND)

    def test_liste_sans_n_plus_un(self):
        for _ in range(4):
            reservation = reservation_confirmee(
                date=self.tournee.date_tournee, vehicule=None,
            )
            creer_mission(self.tournee, [self.agent], reservation=reservation)
        self.client.force_authenticate(user=self.chef.utilisateur)
        with self.assertNumQueries(4):
            reponse = self.client.get(URL_MISSIONS)
        self.assertEqual(reponse.data['count'], 5)
        self.assertIn('detail_reservation', reponse.data['results'][0])


class AgentsDisponiblesTests(APITestCase):

    def setUp(self):
        self.chef = creer_chef()
        self.libre = creer_agent()
        self.pris = creer_agent()
        self.inactif = creer_agent()
        self.inactif.utilisateur.is_active = False
        self.inactif.utilisateur.save()
        self.date = dans(3)
        self.tournee = creer_tournee(self.chef, self.date)
        reservation = reservation_confirmee(date=self.date, creneau=Creneau.MATIN)
        creer_mission(self.tournee, [self.pris], reservation=reservation)

    def _get(self, utilisateur, **parametres):
        self.client.force_authenticate(user=utilisateur)
        return self.client.get(URL_AGENTS, parametres)

    def test_anonyme_refuse_en_401(self):
        self.assertEqual(self.client.get(URL_AGENTS).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refus_pour_client_agent_et_admin_sans_capacite(self):
        for utilisateur in (
            creer_client().utilisateur, self.libre.utilisateur,
            creer_administrateur(GROUPE_MISSIONS).utilisateur,
        ):
            self.assertEqual(self._get(utilisateur).status_code, status.HTTP_403_FORBIDDEN)

    def test_chef_liste_les_agents_actifs_sans_disponibilite(self):
        reponse = self._get(self.chef.utilisateur)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        ids = {ligne['id'] for ligne in reponse.data}
        self.assertEqual(ids, {self.chef.pk, self.libre.pk, self.pris.pk})
        premier = reponse.data[0]
        self.assertEqual(set(premier), {'id', 'nom', 'prenom', 'role'})

    def test_admin_avec_view_agent_et_superuser_autorises(self):
        admin = creer_administrateur(GROUPE_UTILISATEURS).utilisateur
        self.assertEqual(self._get(admin).status_code, status.HTTP_200_OK)
        self.assertEqual(self._get(creer_superuser()).status_code, status.HTTP_200_OK)

    def test_disponibilite_pour_une_date_et_un_creneau(self):
        reponse = self._get(self.chef.utilisateur, date=self.date.isoformat(), creneau='matin')
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        dispo = {ligne['id']: ligne['disponible'] for ligne in reponse.data}
        self.assertTrue(dispo[self.libre.pk])
        self.assertFalse(dispo[self.pris.pk])
        self.assertNotIn(self.inactif.pk, dispo)

    def test_autre_creneau_ou_autre_date_laisse_l_agent_disponible(self):
        for parametres in (
            {'date': self.date.isoformat(), 'creneau': 'soir'},
            {'date': dans(4).isoformat(), 'creneau': 'matin'},
        ):
            reponse = self._get(self.chef.utilisateur, **parametres)
            dispo = {ligne['id']: ligne['disponible'] for ligne in reponse.data}
            self.assertTrue(dispo[self.pris.pk])

    def test_reservation_annulee_libere_l_agent(self):
        reservation = self.tournee.missions.get().reservation
        reservation.statut = StatutReservation.ANNULEE
        reservation.save()
        reponse = self._get(self.chef.utilisateur, date=self.date.isoformat(), creneau='matin')
        self.assertTrue({l['id']: l['disponible'] for l in reponse.data}[self.pris.pk])

    def test_date_sans_creneau_ou_creneau_sans_date_refuse_en_400(self):
        for parametres in ({'date': self.date.isoformat()}, {'creneau': 'matin'}):
            reponse = self._get(self.chef.utilisateur, **parametres)
            self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_creneau_inconnu_et_date_invalide_refuses_en_400(self):
        for parametres in (
            {'date': self.date.isoformat(), 'creneau': 'midi'},
            {'date': 'pas-une-date', 'creneau': 'matin'},
        ):
            reponse = self._get(self.chef.utilisateur, **parametres)
            self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_requetes_constantes(self):
        for _ in range(5):
            creer_agent()
        with self.assertNumQueries(3):
            self._get(self.chef.utilisateur, date=self.date.isoformat(), creneau='matin')

    def test_ecriture_refusee(self):
        self.client.force_authenticate(user=self.chef.utilisateur)
        self.assertEqual(self.client.post(URL_AGENTS, {}).status_code, 405)
