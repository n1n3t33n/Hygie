# Prompt de passage au mobile : Hygie Client et Hygie Agent

État au 27 décembre 2026, après la version `v1.1.0-backend` (Réf. 79 du backlog). Ce texte se donne tel quel à un outil de maquette (Google Stitch, Figma) ou à la personne qui modélise ou développe les applications. Il est fait pour être copié en entier ou par section. Le détail de chaque route est dans [contrat-api-mobile.md](contrat-api-mobile.md) ; la référence exacte des champs est le schéma OpenAPI (`/api/docs/`).

---

## 1. Le produit

Hygie Sanitaire lave les voitures à domicile, à Abidjan, dans les cités (Lys 1, Lys 2, Morroufié, 3CB…). L'équipe vient sur place, sur deux créneaux que les lavages auto n'occupent pas : **Matin (4h–6h30)** et **Soir (20h–00h)**.

La promesse n'est pas « laver une voiture ». C'est gagner du temps, être ponctuel et fiable, inspirer confiance, et que le client ne pense plus au lavage.

Client type : « sort tôt, rentre tard ». Il part avant 7h, rentre après 20h et ne veut pas gérer de rendez-vous compliqué. Il veut une preuve que son véhicule a été traité avec soin : les photos avant et après.

## 2. Deux applications, un paquet commun

| Application | Pour qui | Dossier |
|---|---|---|
| **Hygie Client** | les clients | `mobile/client` |
| **Hygie Agent** | les agents laveurs et le Chef d'équipe (écrans de planification visibles selon le rôle) | `mobile/agent` |
| Paquet commun | thème, composants, client d'API, connexion, notifications, traductions | `mobile/commun` |

- Flutter, **Android d'abord** ; iPhone ensuite, sans changer le code d'API.
- Le rôle est lu dans le jeton de connexion (claim `role` : `client`, `agent`, `chef_equipe`). Un compte `client` ne doit pas pouvoir utiliser Hygie Agent, et inversement : afficher un message clair et proposer l'autre application.
- L'Administrateur n'a pas d'application mobile : il travaille dans le back-office web (`/admin/`).

## 3. Décisions de conception (fixées)

- **Langues** : français et anglais dès la V1. Langue de l'appareil par défaut, modifiable dans le profil ; chaque requête envoie `Accept-Language`, et le profil enregistre `langue` pour les notifications.
- **Thème** clair ou sombre automatique (suit l'appareil), sur les deux applications.
- **Charte graphique et logo** à créer de zéro. Ils seront ensuite appliqués au back-office, qui utilise pour l'instant une couleur provisoire (sarcelle). Les choix sont faits : bleu roi, turquoise et or satiné, serif moderne, verre dépoli. Le brief complet est dans [prompt-logo-charte.md](prompt-logo-charte.md).
- **Style** : fluide, animé avec mesure, identité propre. Pas de gabarit générique : ni dégradés violets, ni illustrations de banque d'images, ni cartes toutes identiques. Une interface qui inspire confiance et ponctualité.
- **Lieu du lavage** : une carte avec une épingle déplaçable, plus un **repère** écrit obligatoire (« portail bleu, à côté de la pharmacie »). Le dernier lieu est mémorisé et proposé à la réservation suivante.
- **Connexion** : un seul champ « téléphone, e-mail ou nom d'utilisateur », puis le mot de passe. Les numéros sont ivoiriens (10 chiffres, `+225`) : la saisie est libre et c'est le backend qui normalise.
- **Paiement hors application** en V1. L'application affiche le montant, le reste à payer et les **moyens de paiement** lus dans l'API (Wave, Orange Money, MTN Money, espèces…, avec leurs instructions). Elle n'en écrit aucun en dur.
- **Aucun prix dans l'application** : types de véhicule, prix, formules et remises viennent tous de l'API.
- **Notifications** : une liste dans l'application (lu / non lu, pastille du nombre de non lues) et le push Firebase Cloud Messaging. Un appui sur une notification ouvre l'écran concerné.
- **Hygie Agent hors connexion** : les missions du jour sont gardées en cache et les photos partent en **envoi différé** quand le réseau revient, avec un état visible (« en attente d'envoi »).
- **Accessibilité** : textes agrandissables, contrastes suffisants dans les deux thèmes, cibles tactiles de 48 dp, pas d'information portée par la seule couleur. Utilisable d'une main, tôt le matin ou tard le soir (thème sombre soigné).

## 4. Règles de l'API à respecter partout

- Base `https://<hôte>/api/` ; JSON, sauf les photos (multipart, 10 Mo au plus).
- Connexion `POST /api/auth/login/` (`identifiant`, `password`) → `access` et `refresh`. Rafraîchissement `POST /api/auth/refresh/` : le refresh change à chaque appel, il faut garder le nouveau.
- Les jetons vont dans un stockage sécurisé, jamais en clair.
- Erreurs :
  - 400 `{"champ": ["message"]}` : afficher le message sous le champ ;
  - 409 `{"detail": "..."}` : action refusée par l'état de l'objet ; afficher le message ;
  - 401 : reconnecter ;
  - 403 et 404 : écran « introuvable ou non autorisé » ;
  - 429 : patienter (`Retry-After`).
- Les messages arrivent déjà traduits : les afficher tels quels, sans les retraduire.
- Listes paginées par 20 (`count`, `next`, `previous`, `results`) : prévoir le défilement infini et le « tirer pour rafraîchir ».
- Montants : chaînes décimales en FCFA (`"5000.00"`), affichées `5 000 FCFA`. Dates `AAAA-MM-JJ`, fuseau Africa/Abidjan.
- Photos des missions : lien signé valable 1 h. Ne pas l'enregistrer : relire la mission pour obtenir un lien neuf.
- Chaque écran a ses états **chargement**, **vide**, **erreur réseau** (avec « Réessayer ») et **contenu**.

## 5. Écrans de Hygie Client

| # | Écran | Contenu et actions | Route principale |
|---|---|---|---|
| C1 | Accueil de bienvenue | présentation courte (3 écrans au plus), Se connecter, Créer un compte | — |
| C2 | Inscription | nom, prénom, téléphone (obligatoire, unique), e-mail (facultatif), nom d'utilisateur, mot de passe, zone (liste), point d'eau disponible | `GET comptes/zones/`, `POST comptes/inscription/` |
| C3 | Connexion | champ identifiant unique, mot de passe, « Mot de passe oublié » | `POST auth/login/` |
| C4 | Mot de passe oublié | e-mail → code à 6 chiffres → nouveau mot de passe ; sans e-mail : « Contactez Hygie » | `comptes/mot-de-passe-oublie/` (+ `confirmer/`) |
| C5 | Accueil | prochain lavage (date, créneau, statut, lieu), bouton Réserver, mois d'abonnement en cours (lavages restants, reste à payer), pastille des notifications | `GET reservations/`, `GET reservations/abonnements/{id}/mois/` |
| C6 | Réserver (parcours en étapes) | 1. véhicule enregistré ou type de véhicule (avec son prix) ; 2. date (à partir de demain) et créneau Matin/Soir ; 3. lieu (carte, épingle, repère, point d'eau) ; 4. abonnement à utiliser (si un abonnement du même type existe) ; 5. récapitulatif avec montant, puis Confirmer | `GET reservations/types-vehicule/`, `POST reservations/` |
| C7 | Réservation envoyée | montant, reste à payer, moyens de paiement et instructions ; « en attente de paiement » tant qu'aucun paiement n'est enregistré | `GET paiements/moyens-paiement/` |
| C8 | Mes réservations | onglets À venir / Passées ; statut (`en_attente`, `confirmee`, `terminee`, `annulee` ; une annulation porte son `motif_annulation`, dont l'expiration d'une réservation restée en attente) | `GET reservations/` |
| C9 | Détail d'une réservation | lieu figé, véhicule, montant, payé, reste ; paiements et remboursements ; Annuler (jusqu'à la veille) ; accès au suivi du lavage | `GET reservations/{id}/`, `POST …/annuler/`, `GET paiements/?reservation=` |
| C10 | Suivi du lavage | statut planifiée → en cours → terminée ; heures de démarrage et de fin ; photos avant et après (agrandissables) ; Signaler un problème | `GET missions/` |
| C11 | Donner ou modifier un avis | note de 1 à 5, commentaire ; modifiable 48 h | `POST evaluations/avis/`, `PATCH …/{id}/` |
| C12 | Signaler un problème | description libre, dès le démarrage de la mission | `POST evaluations/signalements/` |
| C13 | Mes véhicules | liste, ajout, modification, suppression ; type de véhicule obligatoire | `reservations/vehicules/` |
| C14 | Abonnements | formules (lavages par mois, remise, prix par type) ; souscrire (formule, type de véhicule, date de début) ; mes abonnements, mois en cours, paiements du mois ; mettre fin | `reservations/formules-abonnement/`, `reservations/abonnements/`, `paiements/paiements-abonnement/` |
| C15 | Paiements | historique des paiements, paiements d'abonnement et remboursements | `GET paiements/`, `paiements-abonnement/`, `remboursements/` |
| C16 | Notifications | liste, non lues mises en avant, Tout marquer comme lu ; un appui ouvre l'écran lié | `notifications/` |
| C17 | Profil | identité, téléphone, e-mail, zone, langue, lieu mémorisé, mot de passe, Déconnexion | `GET`/`PATCH comptes/me/`, `POST comptes/mot-de-passe/` |

Navigation proposée : une barre du bas avec **Accueil**, **Réservations**, **Abonnement**, **Profil**. Les notifications s'ouvrent par une cloche en haut. Le bouton « Réserver » reste visible depuis l'Accueil.

## 6. Écrans de Hygie Agent

| # | Écran | Qui | Contenu et actions | Route principale |
|---|---|---|---|---|
| A1 | Connexion, mot de passe oublié | tous | comme C3 et C4 | `auth/login/` |
| A2 | Missions du jour | agent, chef | liste par créneau (Matin, Soir) ; pour chaque mission : client, téléphone (appel en un appui), lieu, véhicule, statut ; disponible hors connexion | `GET missions/` |
| A3 | Détail d'une mission | agent, chef | carte et itinéraire vers l'épingle, repère, point d'eau, véhicule ; Démarrer (photo avant obligatoire), Terminer (photo après obligatoire), Signaler | `POST missions/{id}/demarrer/`, `…/terminer/` |
| A4 | Prise de photo | agent, chef | appareil photo, aperçu, reprendre ; envoi différé si pas de réseau | multipart `photo_avant` / `photo_apres` |
| A5 | Envois en attente | agent, chef | photos pas encore envoyées, nouvel essai automatique et manuel | — |
| A6 | Signaler un problème | agent, chef | description | `POST evaluations/signalements/` |
| A7 | Réservations à planifier | chef | par date : réservations confirmées sans mission (client, créneau, zone, véhicule) | `GET missions/reservations-a-planifier/?date=` |
| A8 | Mes tournées | chef | liste et création (date à venir, créneau, zone) | `missions/tournees/` |
| A9 | Créer une mission | chef | réservation → tournée → agents (avec « disponible » pour la date et le créneau) | `GET missions/agents/?date=&creneau=`, `POST missions/` |
| A10 | Changer les agents | chef | tant que la mission est planifiée | `PATCH missions/{id}/` |
| A11 | Avis reçus | agent, chef | notes et commentaires des missions | `GET evaluations/avis/` |
| A12 | Notifications, Profil | tous | comme C16 et C17 | `notifications/`, `comptes/me/` |

Navigation proposée : une barre du bas avec **Aujourd'hui**, **Envois**, **Profil**. Pour le Chef d'équipe, un onglet **Planifier** s'ajoute (A7 à A10).

## 7. Notifications et écran à ouvrir

| `type` | Application | Écran |
|---|---|---|
| `reservation_confirmee`, `reservation_annulee`, `reservation_expiree`, `rappel_veille` | Client | C9 Détail de la réservation |
| `mission_planifiee`, `mission_agents_modifies`, `mission_demarree` | Client | C10 Suivi du lavage |
| `mission_terminee` | Client | C11 Donner un avis |
| `mission_affectee` | Agent | A3 Détail de la mission |

- Après la connexion et à chaque nouveau jeton FCM : `POST notifications/appareils/`.
- À la déconnexion : `DELETE notifications/appareils/{jeton}/`, avant d'oublier les jetons.
- Une fois l'écran ouvert : `POST notifications/{id}/lire/`.

## 8. Ordre de travail

**J2 : modélisation (maintenant)**
1. Parcours utilisateurs, en diagrammes draw.io : réserver, payer hors application, suivre le lavage, donner un avis, exécuter une mission, planifier.
2. Charte graphique : logo, couleurs (clair et sombre), typographies, icônes, ton des textes en français et en anglais.
3. Maquettes basse fidélité des écrans C1 à C17 et A1 à A12, puis haute fidélité des écrans clés : C5, C6, C10, A2, A3, A9.
4. Bibliothèque de composants dans Figma : boutons, champs, cartes de réservation et de mission, badges de statut, états vides et d'erreur.
5. Revue : chaque écran a sa route dans le contrat d'API, et aucun manque n'est découvert tard.

**J3 : Hygie Client.** Paquet commun d'abord (thème, client d'API avec rafraîchissement du jeton, traductions, notifications), puis les parcours dans l'ordre : connexion et inscription → réserver → mes réservations et paiements → suivi et avis → abonnements → notifications et profil.

**J4 : Hygie Agent.** Missions du jour et exécution avec photos (cache et envoi différé), puis planification par le Chef d'équipe.

**J5 : mise en production.** Hébergeur, Firebase, Brevo, Supabase Storage, tâches quotidiennes, publication Android.

## 9. Hors périmètre de la V1

- Paiement par mobile money dans l'application (prévu plus tard).
- Mise à jour en direct d'un écran ouvert (WebSocket prévu plus tard) : rafraîchir à l'ouverture de l'écran et à la réception d'un push.
- Numéros de téléphone étrangers (V2).
- Application pour l'Administrateur : il utilise le back-office web.
