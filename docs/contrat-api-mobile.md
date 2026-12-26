# Contrat d'API : applications mobiles Client et Agent

État au 26 décembre 2026 (Réf. 71 du backlog ; prix selon le type de véhicule et forfait mensuel ajoutés le 26/12). Ce document dit, écran par écran, ce que le backend sait déjà faire et ce qui manque. La référence exacte des champs reste le schéma OpenAPI : `/api/docs/` (Swagger) ou `/api/redoc/`.

## Règles communes

| Sujet | Contrat |
|---|---|
| Base | `https://<hôte>/api/` ; JSON en entrée et en sortie, sauf les photos (multipart) |
| Connexion | `POST /api/auth/login/` (`identifiant`, `password`) renvoie `access` et `refresh` ; `identifiant` = téléphone (toute forme : `07 07 12 34 56`, `0707123456`, `+225…`), e-mail (majuscules ignorées) ou nom d'utilisateur ; échec : 401 ; après 5 mots de passe faux pour le même identifiant : 429 (`Retry-After` en secondes, connexion refusée 15 minutes même avec le bon mot de passe) |
| Téléphone | numéro ivoirien à 10 chiffres, saisi librement (espaces, points, tirets, `+225` ou `00225` acceptés), renvoyé au format `+2250707123456` ; un numéro n'appartient qu'à un compte (déjà pris : 400 sur `telephone`) ; numéros étrangers refusés en v1 |
| Appels authentifiés | en-tête `Authorization: Bearer <access>` |
| Jeton expiré | `POST /api/auth/refresh/` (`refresh`) renvoie un nouveau couple ; l'ancien `refresh` est mis en liste noire (rotation) |
| Durées | développement : accès 60 min, rafraîchissement 30 jours ; production : 15 min et 7 jours (réglables) |
| Rôle | lu dans le jeton d'accès, claim `role` : `client`, `agent`, `chef_equipe` ou `administrateur` |
| Identifiant | claim `user_id` ; c'est aussi l'identifiant du profil Client ou Agent. Le jeton porte aussi `username`, `email` et `telephone` |
| Erreurs | 400 : `{"<champ>": ["message"]}` ; 401 : non connecté ; 403 : rôle non autorisé ; 404 : objet inexistant ou non visible ; 405 : méthode non proposée ; 409 : `{"detail": "message"}`, action refusée par l'état de l'objet |
| Listes | réservations, paiements, paiements d'abonnement, tournées, missions, avis, signalements, notifications : paginées par 20 (`count`, `next`, `previous`, `results`) ; zones, types de véhicule, formules d'abonnement, tarifs, véhicules, abonnements et réservations à planifier : liste simple |
| Montants | chaînes décimales en FCFA (`"5000.00"`) ; aucun prix n'est écrit dans l'application : ils viennent tous de l'API |
| Limitation | production : 30 requêtes/min sans connexion, 600/h une fois connecté (429 au-delà) |
| Fuseau | dates au format `AAAA-MM-JJ`, jour local Africa/Abidjan |
| Langue | les messages (erreurs, refus, confirmations) suivent l'en-tête `Accept-Language` de chaque requête : `fr` (défaut, aussi pour une langue non proposée) ou `en` ; l'application envoie la langue de l'appareil ou celle choisie par l'utilisateur. Les codes et noms de champs ne changent pas. Notifications et push : rédigés dans la `langue` du compte (voir Mon profil), quelle que soit la personne qui les déclenche |

Attention au nom du rôle Agent : à la création d'un compte (par l'Administrateur), la valeur est `agent_laveur` ; dans le jeton, le rôle vaut `agent`.

## Application Client

| Écran | Route | État |
|---|---|---|
| Inscription | `GET /api/comptes/zones/` (public) puis `POST /api/comptes/inscription/` ; `telephone` obligatoire et unique ; `email` facultatif mais unique, sans tenir compte des majuscules (adresse déjà prise : 400 sur `email`) ; `username` ne peut être ni un numéro ni une adresse e-mail ; `langue` facultative (`fr` ou `en`, par défaut celle de `Accept-Language`) | Disponible |
| Connexion | `POST /api/auth/login/` : un seul champ « téléphone, e-mail ou nom d'utilisateur » | Disponible |
| Mon profil | `GET /api/comptes/me/` ; la réponse porte `langue` (`fr` ou `en`) ; modifier : `PATCH /api/comptes/me/` (`email`, `nom`, `prenom`, `langue`, `telephone`, `zone`, `point_eau_disponible`, et le dernier lieu mémorisé `repere`, `latitude`, `longitude` ; tout autre champ est refusé en 400) | Disponible |
| Changer de mot de passe | `POST /api/comptes/mot-de-passe/` (ferme les autres sessions) | Disponible |
| Mot de passe oublié (étape 1) | `POST /api/comptes/mot-de-passe-oublie/` (`email`, sans connexion) : toujours 202 avec le même message, que l'adresse existe ou non ; un code à 6 chiffres, valable 15 minutes, est envoyé par e-mail (3 codes par heure et par compte au plus) | Disponible |
| Mot de passe oublié sans e-mail | compte sans adresse : l'application affiche « contactez Hygie » ; l'Administrateur réinitialise le mot de passe (mot de passe temporaire, `POST …/gestion-utilisateurs/{clients|agents}/{id}/reinitialiser-mot-de-passe/`) ; le SMS viendra plus tard (décision du 26/12/2026) | Disponible (par l'Administrateur) |
| Mot de passe oublié (étape 2) | `POST /api/comptes/mot-de-passe-oublie/confirmer/` (`email`, `code`, `nouveau_mot_de_passe`) : 200 et toutes les sessions sont fermées ; 400 « Code invalide ou expiré. » pour toute cause d'échec (5 essais par code) ; 400 sur `nouveau_mot_de_passe` si la politique n'est pas respectée ; 429 au-delà de 5 appels par minute | Disponible |
| Types de véhicule et prix | `GET /api/reservations/types-vehicule/` (public) : types proposés (actifs et tarifés), `nom` et `prix` d'un lavage ; gérés par l'Administrateur dans le back-office | Disponible |
| Mes véhicules | `/api/reservations/vehicules/` (liste, ajout, modification, suppression) ; `type_vehicule` = identifiant d'un type proposé, la réponse donne aussi `type_vehicule_nom` (affiché même si le type a été désactivé depuis) | Disponible |
| Formules d'abonnement | `GET /api/reservations/formules-abonnement/` (public) : `nom`, `description`, `lavages_par_mois`, `remise` (en %) et `prix_par_type` (prix mensuel pour chaque type proposé = lavages × prix du type × (1 − remise), arrondi au franc) | Disponible |
| Mes abonnements | `/api/reservations/abonnements/` : souscription avec `formule`, `type_vehicule`, `date_debut`, `date_fin` (facultative) ; la réponse fige `lavages_par_mois`, `remise` et `prix_mensuel` (un changement de prix ne touche pas un abonnement souscrit) ; fin via `PATCH date_fin`. Mois en cours : `GET …/{id}/mois/?date=AAAA-MM-JJ` (défaut aujourd'hui) donne `debut`, `fin`, `lavages_compris`, `lavages_utilises`, `lavages_restants`, `prix_mensuel`, `montant_paye`, `reste_a_payer`, `paye`. Les mois se comptent à partir de `date_debut` | Disponible |
| Moyens de paiement | `GET /api/paiements/moyens-paiement/` (public) : moyens acceptés, dans l'ordre d'affichage : `code`, `nom`, `instructions` (comment payer : numéro, bénéficiaire, référence) ; à afficher avec le `reste_a_payer` d'une réservation ou d'un mois d'abonnement. Liste gérée par l'Administrateur (ajout, désactivation) : la relire plutôt que l'écrire en dur. Les champs `mode_paiement` et `mode` des paiements et remboursements contiennent le `code` | Disponible |
| Tarifs | `GET /api/paiements/tarifs/` (public) : catalogue libre (options, suppléments), sans effet sur les montants | Disponible |
| Réserver | `POST /api/reservations/reservations/` (`date_reservation` au plus tôt demain, `creneau` `matin` ou `soir`, `type_vehicule` obligatoire sans véhicule enregistré, sinon c'est celui du `vehicule` ; `vehicule` et `abonnement` facultatifs). La réponse donne `montant` (prix du type au moment de la réservation, figé), `montant_paye` et `reste_a_payer`. Avec un `abonnement` (même type de véhicule obligatoire) : dans la limite des lavages du mois, `montant` vaut 0 et la réservation est confirmée dès que le mois d'abonnement a reçu un paiement ; au-delà, le lavage est facturé au prix normal. Lieu du lavage : `zone`, `repere` (obligatoire), `latitude` et `longitude` (ensemble ou aucune) ; sans lieu envoyé, le dernier lieu mémorisé du profil est repris. `point_eau_disponible` confirme le point d'eau du lieu (RG1). `memoriser_lieu` (défaut `true`) enregistre ce lieu sur le profil pour pré-remplir la prochaine réservation. Le lieu est figé : modifier son profil ne déplace pas une réservation existante | Disponible |
| Mes réservations | `GET /api/reservations/reservations/` ; annuler : `POST …/{id}/annuler/` (jusqu'à la veille) | Disponible |
| Mes paiements | `GET /api/paiements/paiements/` (`?reservation=<id>`) | Lecture ; le paiement est saisi par l'Administrateur (acompte libre, le total ne dépasse jamais le `montant` de la réservation ; le premier paiement la confirme) ; chaque paiement expose `montant_rembourse` |
| Paiements de mes abonnements | `GET /api/paiements/paiements-abonnement/` (`?abonnement=<id>`) : `abonnement`, `debut_periode` (premier jour du mois réglé), `montant`, `mode_paiement`, `date_paiement` | Lecture ; saisi par l'Administrateur, total d'un mois plafonné au `prix_mensuel` |
| Mes remboursements | `GET /api/paiements/remboursements/` (`?paiement=<id>`, `?reservation=<id>`), `GET /api/paiements/remboursements/<id>/` | Lecture seule ; remboursement fait à la main par Hygie (hors application) et enregistré par l'Administrateur : à afficher dans l'écran Paiements du Client |
| Suivi du lavage | `GET /api/missions/missions/` : statut `planifiee`, `en_cours`, `terminee` et URL des photos avant et après (JPEG réduit à 1600 px ; en ligne, lien signé valable 1 h : ne pas l'enregistrer, relire la mission pour en obtenir un neuf) | Disponible |
| Donner un avis | `POST /api/evaluations/avis/` (`mission`, `note` de 1 à 5, `commentaire`), mission terminée, un seul par mission | Disponible |
| Modifier mon avis | `PATCH /api/evaluations/avis/{id}/` (`note` et/ou `commentaire` uniquement ; tout autre champ donne 400) | Disponible : modifiable 48 h après sa création (409 ensuite, ou si l'avis a été masqué par la modération). La réponse porte `cree_le`, `modifie_le` (null tant que jamais modifié) et `masque` (un avis masqué reste visible de son auteur, avec `masque: true`). Pas de suppression ni de PUT |
| Signaler un problème | `POST /api/evaluations/signalements/` (`mission`, `description`), dès le démarrage | Disponible |

## Application Agent (agent laveur et chef d'équipe)

| Écran | Route | Qui | État |
|---|---|---|---|
| Connexion, profil (téléphone modifiable), mot de passe, mot de passe oublié | comme pour le Client | tous | Disponible |
| Mes missions | `GET /api/missions/missions/` | agent : missions affectées ; chef : celles de ses tournées et les siennes | Disponible ; chaque mission porte `detail_reservation` (date, créneau, statut, client avec téléphone, `lieu` figé : zone, repère, latitude, longitude, véhicule) |
| Démarrer | `POST /api/missions/missions/{id}/demarrer/` (multipart `photo_avant`, 10 Mo max) | agent affecté ou chef | Disponible |
| Terminer | `POST /api/missions/missions/{id}/terminer/` (multipart `photo_apres`, 10 Mo max) ; termine aussi la réservation | agent affecté ou chef | Disponible |
| Signaler | `POST /api/evaluations/signalements/` | agent affecté ou chef | Disponible |
| Réservations à planifier | `GET /api/missions/reservations-a-planifier/?date=AAAA-MM-JJ` (client, créneau, véhicule, zone du lieu de la réservation) | chef | Disponible |
| Mes tournées | `/api/missions/tournees/` (création pour une date à venir) | chef | Disponible |
| Créer une mission | `POST /api/missions/missions/` (`reservation` confirmée, `tournee`, `agents`) | chef de la tournée | Disponible |
| Choisir les agents | `GET /api/missions/agents/` (agents actifs ; avec `?date=AAAA-MM-JJ&creneau=matin\|soir`, le champ `disponible` indique s'ils sont libres) | chef | Disponible |
| Changer les agents | `PATCH /api/missions/missions/{id}/` (`agents`) tant que la mission est planifiée | chef de la tournée | Disponible |
| Avis reçus | `GET /api/evaluations/avis/` | missions concernées | Disponible ; les avis masqués par la modération n'apparaissent pas |

## Notifications (Client et Agent)

Décision du 24/12/2026 : une liste de notifications dans l'application (lu / non lu) et un envoi push par Firebase Cloud Messaging (FCM), Android et iPhone. Les routes sont ouvertes à tous les rôles ; chacun ne voit et ne modifie que les siennes (celle d'un autre répond 404). Le push n'est qu'un complément : une notification est toujours présente dans la liste, même si le push n'est pas configuré ou a échoué.

| Écran ou moment | Route | État |
|---|---|---|
| Liste des notifications | `GET /api/notifications/` (paginée par 20, plus récentes d'abord) ; `?non_lues=true` pour les seules non lues (autre valeur que `true`/`false`/`1`/`0` : 400) | Disponible |
| Pastille du nombre de non lues | `GET /api/notifications/non-lues/` → `{"nombre": n}` | Disponible |
| Ouvrir une notification | `POST /api/notifications/{id}/lire/` (sans corps) → la notification, `lue: true` ; déjà lue, sa date de lecture est gardée | Disponible |
| Tout marquer comme lu | `POST /api/notifications/tout-lire/` → `{"nombre": n}` (notifications marquées) | Disponible |
| Après la connexion, et à chaque rafraîchissement du jeton FCM (`onTokenRefresh`) | `POST /api/notifications/appareils/` `{"jeton": "<jeton FCM>", "plateforme": "android" \| "ios" \| "web"}` : 201 si le jeton est nouveau, 200 s'il était connu (il passe au compte connecté s'il appartenait à un autre compte) ; 10 appareils au plus par compte (les moins récents sont retirés) | Disponible |
| Déconnexion (avant d'oublier les jetons d'accès) | `DELETE /api/notifications/appareils/{jeton}/` → 204 ; 404 si ce jeton n'est pas celui du compte connecté | Disponible |

Format d'une notification : `id`, `type`, `titre`, `message`, `donnees` (objet), `cree_le`, `lue_le` (null si non lue), `lue`. Le push FCM porte le même `titre` et `message` (partie `notification`) et, dans sa partie `data` (valeurs toujours en texte) : `type`, `notification_id` et les clés de `donnees`. Un appui sur le push ouvre l'écran indiqué ci-dessous puis appelle `…/{notification_id}/lire/`.

| `type` | Destinataire | `donnees` | Écran à ouvrir |
|---|---|---|---|
| `reservation_confirmee` | Client | `reservation_id` | Détail de la réservation |
| `reservation_annulee` | Client (annulation par un administrateur) | `reservation_id` | Détail de la réservation |
| `reservation_expiree` | Client (réservation restée en attente après sa date) | `reservation_id` | Détail de la réservation |
| `rappel_veille` | Client (réservation confirmée, la veille du lavage ; un seul par réservation) | `reservation_id` | Détail de la réservation |
| `mission_planifiee` | Client | `mission_id`, `reservation_id` | Suivi du lavage |
| `mission_agents_modifies` | Client | `mission_id`, `reservation_id` | Suivi du lavage |
| `mission_affectee` | Agent ou Chef d'équipe nouvellement affecté | `mission_id`, `reservation_id` | Détail de la mission |
| `mission_demarree` | Client | `mission_id`, `reservation_id` | Suivi du lavage |
| `mission_terminee` | Client (invitation à laisser un avis) | `mission_id`, `reservation_id` | Donner un avis |
| `signalement_cree` | Administrateurs habilités à consulter les signalements | `signalement_id`, `mission_id` | Back-office (signalement) |

Les notifications ne contiennent aucune donnée sensible (ni téléphone, ni description de signalement). Pas encore de mise à jour en direct dans l'application ouverte : rafraîchir la liste et la pastille à l'ouverture de l'écran et à la réception d'un push (WebSocket prévu plus tard).

## Manques identifiés

| Manque | Conséquence pour le mobile | Piste |
|---|---|---|
| Pas de paiement depuis l'app | Le client paie hors application ; l'Administrateur saisit le paiement | Intégration mobile money (phase 4) |
| Pas de rappel ni de mise à jour en direct | Les notifications (liste + push FCM) couvrent les événements listés plus haut, mais pas de rappel la veille du lavage ni de rafraîchissement en direct de l'écran ouvert | Rappels planifiés ; WebSocket (Django Channels) plus tard |
