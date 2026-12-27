"""
Back-office Unfold (Réf. 58) : accès B1, langue B3, planification du Chef d'équipe B2
(règles M1 à M4 appliquées par les formulaires), et affichage de toutes les fiches.
"""
from unittest import mock

from django.contrib import admin
from django.test import TestCase
from django.urls import reverse

from apps.missions.models import Mission, Realise, Tournee
from apps.missions.tests.fabriques import (
    MOT_DE_PASSE, aujourd_hui, creer_administrateur, creer_agent, creer_chef, creer_client,
    creer_mission, creer_superuser, creer_tournee, dans, reservation_confirmee,
)
from apps.reservations.models import Creneau

URL_INDEX = reverse('admin:index')
URL_CONNEXION = reverse('admin:login')
URL_AJOUT_TOURNEE = reverse('admin:missions_tournee_add')
URL_AJOUT_MISSION = reverse('admin:missions_mission_add')
PUSH = 'apps.notifications.services.push.pousser_notifications'


def _se_connecter(client_http, identifiant):
    return client_http.post(
        URL_CONNEXION, {'username': identifiant, 'password': MOT_DE_PASSE, 'next': URL_INDEX},
    )


def _gestion_des_inlines(page):
    """Champs de gestion des inlines (lecture seule) d'une page de modification."""
    donnees = {}
    for inline in page.context['inline_admin_formsets']:
        gestion = inline.formset.management_form
        donnees.update({gestion.add_prefix(nom): valeur for nom, valeur in gestion.initial.items()})
    return donnees


def _erreurs(reponse):
    return reponse.context['adminform'].form.errors, [
        inline.formset.non_form_errors() for inline in reponse.context['inline_admin_formsets']
    ]


class AccesTests(TestCase):
    """B1 : personnel et Chefs d'équipe entrent ; Clients et agents laveurs, non."""

    def test_page_de_connexion_habillee(self):
        reponse = self.client.get(URL_CONNEXION)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'Hygie Sanitaire')

    def test_le_chef_d_equipe_entre_par_son_telephone(self):
        chef = creer_chef()
        reponse = _se_connecter(self.client, chef.utilisateur.telephone)
        self.assertRedirects(reponse, URL_INDEX)
        self.assertEqual(self.client.get(URL_INDEX).status_code, 200)

    def test_client_et_agent_laveur_refuses_comme_un_mot_de_passe_faux(self):
        for compte in (creer_client().utilisateur, creer_agent().utilisateur):
            reponse = _se_connecter(self.client, compte.username)
            self.assertEqual(reponse.status_code, 200)
            self.assertFalse(reponse.wsgi_request.user.is_authenticated)
            self.client.force_login(compte)
            self.assertRedirects(
                self.client.get(URL_INDEX), f'{URL_CONNEXION}?next={URL_INDEX}',
            )
            self.client.logout()

    def test_compte_desactive_refuse(self):
        chef = creer_chef()
        chef.utilisateur.is_active = False
        chef.utilisateur.save(update_fields=['is_active'])
        self.assertFalse(_se_connecter(self.client, chef.utilisateur.username)
                         .wsgi_request.user.is_authenticated)


class LangueTests(TestCase):
    """B3 : le back-office reste en français, l'API suit Accept-Language."""

    def test_back_office_en_francais_meme_si_le_navigateur_demande_l_anglais(self):
        self.client.force_login(creer_superuser())
        reponse = self.client.get(URL_INDEX, HTTP_ACCEPT_LANGUAGE='en')
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.headers['Content-Language'], 'fr')

    def test_l_api_suit_toujours_accept_language(self):
        reponse = self.client.get(reverse('pilotage:statistiques'), HTTP_ACCEPT_LANGUAGE='en')
        self.assertEqual(reponse.headers['Content-Language'], 'en')


class FichesTests(TestCase):
    """Conversion au thème Unfold : chaque liste et chaque page d'ajout s'affiche."""

    def test_toutes_les_listes_et_pages_d_ajout_s_affichent_pour_un_superuser(self):
        superuser = creer_superuser()
        self.client.force_login(superuser)
        for modele, modele_admin in admin.site._registry.items():
            options = modele._meta
            with self.subTest(modele=options.label):
                liste = reverse(f'admin:{options.app_label}_{options.model_name}_changelist')
                self.assertEqual(self.client.get(liste).status_code, 200)
                requete = self.client.get(liste).wsgi_request
                if modele_admin.has_add_permission(requete):
                    ajout = reverse(f'admin:{options.app_label}_{options.model_name}_add')
                    self.assertEqual(self.client.get(ajout).status_code, 200)


class PlanificationChefTests(TestCase):
    """B2 et M1 à M4 dans le back-office."""

    def setUp(self):
        self.chef = creer_chef()
        self.client.force_login(self.chef.utilisateur)

    def test_le_chef_ne_voit_que_le_module_missions(self):
        reponse = self.client.get(URL_INDEX)
        modules = {app['app_label'] for app in reponse.context['app_list']}
        self.assertEqual(modules, {'missions'})

    def test_creer_une_tournee_le_chef_en_est_le_createur(self):
        reponse = self.client.post(URL_AJOUT_TOURNEE, {'date_tournee': dans(1).isoformat()})
        self.assertEqual(reponse.status_code, 302)
        tournee = Tournee.objects.get()
        self.assertEqual(tournee.createur, self.chef)

    def test_une_tournee_dans_le_passe_est_refusee(self):
        reponse = self.client.post(URL_AJOUT_TOURNEE, {'date_tournee': dans(-1).isoformat()})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'La date de la tournée ne peut pas être dans le passé.')
        self.assertFalse(Tournee.objects.exists())

    def test_la_tournee_d_un_autre_chef_reste_invisible(self):
        autre = creer_tournee(creer_chef())
        reponse = self.client.get(reverse('admin:missions_tournee_change', args=[autre.pk]))
        self.assertEqual(reponse.status_code, 302)  # redirigé vers l'accueil : objet inconnu
        self.assertFalse(
            self.client.get(reverse('admin:missions_tournee_changelist'))
            .context['cl'].queryset.filter(pk=autre.pk).exists()
        )

    def test_planifier_une_mission_previent_et_affecte_les_agents(self):
        tournee = creer_tournee(self.chef, date=dans(2))
        reservation = reservation_confirmee(date=dans(2))
        agents = [creer_agent(), creer_agent()]
        with mock.patch(PUSH), self.captureOnCommitCallbacks(execute=True):
            reponse = self.client.post(URL_AJOUT_MISSION, {
                'tournee': tournee.pk, 'reservation': reservation.pk,
                'equipe': [a.pk for a in agents],
            })
        self.assertEqual(reponse.status_code, 302, getattr(reponse, 'context', None)
                         and reponse.context['adminform'].form.errors)
        mission = Mission.objects.get()
        self.assertEqual(set(mission.agents.all()), set(agents))
        self.assertTrue(
            reservation.client.utilisateur.notifications.filter(type='mission_planifiee').exists()
        )

    def test_un_agent_deja_pris_sur_le_creneau_est_refuse_sur_le_champ_agents(self):
        agent = creer_agent()
        tournee = creer_tournee(self.chef, date=dans(2))
        creer_mission(tournee, [agent], reservation=reservation_confirmee(date=dans(2)))
        nouvelle = reservation_confirmee(date=dans(2), creneau=Creneau.MATIN)
        reponse = self.client.post(URL_AJOUT_MISSION, {
            'tournee': tournee.pk, 'reservation': nouvelle.pk, 'equipe': [agent.pk],
        })
        self.assertEqual(reponse.status_code, 200)
        self.assertIn('equipe', reponse.context['adminform'].form.errors)
        self.assertEqual(Mission.objects.count(), 1)

    def test_seules_ses_tournees_a_venir_et_les_reservations_sans_mission_sont_proposees(self):
        a_venir = creer_tournee(self.chef, date=dans(2))
        passee = creer_tournee(self.chef, date=aujourd_hui())
        Tournee.objects.filter(pk=passee.pk).update(date_tournee=dans(-1))
        creer_tournee(creer_chef(), date=dans(2))
        libre = reservation_confirmee(date=dans(2))
        deja_planifiee = reservation_confirmee(date=dans(2))
        creer_mission(a_venir, [creer_agent()], reservation=deja_planifiee)
        formulaire = self.client.get(URL_AJOUT_MISSION).context['adminform'].form
        self.assertEqual(list(formulaire.fields['tournee'].queryset), [a_venir])
        self.assertEqual(list(formulaire.fields['reservation'].queryset), [libre])

    def test_remplacer_les_agents_d_une_mission_planifiee(self):
        ancien, nouveau = creer_agent(), creer_agent()
        mission = creer_mission(creer_tournee(self.chef, date=dans(2)), [ancien])
        url = reverse('admin:missions_mission_change', args=[mission.pk])
        donnees = {'equipe': [nouveau.pk], **_gestion_des_inlines(self.client.get(url))}
        with mock.patch(PUSH), self.captureOnCommitCallbacks(execute=True):
            reponse = self.client.post(url, donnees)
        self.assertEqual(reponse.status_code, 302, reponse.context and _erreurs(reponse))
        self.assertEqual(list(mission.agents.all()), [nouveau])

    def test_une_mission_demarree_n_est_plus_modifiable(self):
        mission = creer_mission(creer_tournee(self.chef, date=dans(2)), [creer_agent()])
        Mission.objects.filter(pk=mission.pk).update(
            demarree_le='2026-12-28T05:00:00Z', photo_avant='avant.png',
        )
        url = reverse('admin:missions_mission_change', args=[mission.pk])
        reponse = self.client.post(url, {'equipe': [creer_agent().pk]})
        self.assertEqual(reponse.status_code, 403)
        self.assertEqual(Realise.objects.filter(mission=mission).count(), 1)


class AdministrateurTests(TestCase):
    """L'Administrateur consulte les tournées ; il ne les crée pas (M1)."""

    def test_consultation_sans_creation(self):
        administrateur = creer_administrateur('Administrateur - Consulter les missions')
        self.client.force_login(administrateur.utilisateur)
        self.assertEqual(self.client.get(reverse('admin:missions_tournee_changelist'))
                         .status_code, 200)
        self.assertEqual(self.client.get(URL_AJOUT_TOURNEE).status_code, 403)
