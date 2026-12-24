# Contrat d'API : applications mobiles Client et Agent

État au 22 décembre 2026 (Réf. 71 du backlog). Ce document dit, écran par écran, ce que le backend sait déjà faire et ce qui manque. La référence exacte des champs reste le schéma OpenAPI : `/api/docs/` (Swagger) ou `/api/redoc/`.

## Règles communes

| Sujet | Contrat |
|---|---|
| Base | `https://<hôte>/api/` ; JSON en entrée et en sortie, sauf les photos (multipart) |
| Connexion | `POST /api/auth/login/` (`username`, `password`) renvoie `access` et `refresh` |
| Appels authentifiés | en-tête `Authorization: Bearer <access>` |
| Jeton expiré | `POST /api/auth/refresh/` (`refresh`) renvoie un nouveau couple ; l'ancien `refresh` est mis en liste noire (rotation) |
| Durées | développement : accès 60 min, rafraîchissement 30 jours ; production : 15 min et 7 jours (réglables) |
| Rôle | lu dans le jeton d'accès, claim `role` : `client`, `agent`, `chef_equipe` ou `administrateur` |
| Identifiant | claim `user_id` ; c'est aussi l'identifiant du profil Client ou Agent |
| Erreurs | 400 : `{"<champ>": ["message"]}` ; 401 : non connecté ; 403 : rôle non autorisé ; 404 : objet inexistant ou non visible ; 405 : méthode non proposée ; 409 : `{"detail": "message"}`, action refusée par l'état de l'objet |
| Listes | réservations, paiements, tournées, missions, avis, signalements : paginées par 20 (`count`, `next`, `previous`, `results`) ; zones, tarifs, véhicules, abonnements et réservations à planifier : liste simple |
| Limitation | production : 30 requêtes/min sans connexion, 600/h une fois connecté (429 au-delà) |
| Fuseau | dates au format `AAAA-MM-JJ`, jour local Africa/Abidjan |

Attention au nom du rôle Agent : à la création d'un compte (par l'Administrateur), la valeur est `agent_laveur` ; dans le jeton, le rôle vaut `agent`.

## Application Client

| Écran | Route | État |
|---|---|---|
| Inscription | `GET /api/comptes/zones/` (public) puis `POST /api/comptes/inscription/` ; `email` facultatif mais unique, sans tenir compte des majuscules (adresse déjà prise : 400 sur `email`) | Disponible |
| Connexion | `POST /api/auth/login/` | Disponible |
| Mon profil | `GET /api/comptes/me/` ; modifier : `PATCH /api/comptes/me/` (`email`, `nom`, `prenom`, `telephone`, `zone`, `point_eau_disponible`, et le dernier lieu mémorisé `repere`, `latitude`, `longitude` ; tout autre champ est refusé en 400) | Disponible |
| Changer de mot de passe | `POST /api/comptes/mot-de-passe/` (ferme les autres sessions) | Disponible |
| Mot de passe oublié (étape 1) | `POST /api/comptes/mot-de-passe-oublie/` (`email`, sans connexion) : toujours 202 avec le même message, que l'adresse existe ou non ; un code à 6 chiffres, valable 15 minutes, est envoyé par e-mail (3 codes par heure et par compte au plus) | Disponible |
| Mot de passe oublié (étape 2) | `POST /api/comptes/mot-de-passe-oublie/confirmer/` (`email`, `code`, `nouveau_mot_de_passe`) : 200 et toutes les sessions sont fermées ; 400 « Code invalide ou expiré. » pour toute cause d'échec (5 essais par code) ; 400 sur `nouveau_mot_de_passe` si la politique n'est pas respectée ; 429 au-delà de 5 appels par minute | Disponible |
| Mes véhicules | `/api/reservations/vehicules/` (liste, ajout, modification, suppression) | Disponible |
| Mes abonnements | `/api/reservations/abonnements/` (souscription ; fin via `PATCH date_fin`) | Disponible |
| Tarifs | `GET /api/paiements/tarifs/` (public, tarifs actifs) | Disponible |
| Réserver | `POST /api/reservations/reservations/` (`date_reservation` au plus tôt demain, `creneau` `matin` ou `soir`, `vehicule` et `abonnement` facultatifs). Lieu du lavage : `zone`, `repere` (obligatoire), `latitude` et `longitude` (ensemble ou aucune) ; sans lieu envoyé, le dernier lieu mémorisé du profil est repris. `point_eau_disponible` confirme le point d'eau du lieu (RG1). `memoriser_lieu` (défaut `true`) enregistre ce lieu sur le profil pour pré-remplir la prochaine réservation. Le lieu est figé : modifier son profil ne déplace pas une réservation existante | Disponible |
| Mes réservations | `GET /api/reservations/reservations/` ; annuler : `POST …/{id}/annuler/` (jusqu'à la veille) | Disponible |
| Mes paiements | `GET /api/paiements/paiements/` (`?reservation=<id>`) | Lecture ; le paiement est saisi par l'Administrateur ; chaque paiement expose `montant_rembourse` |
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

## Manques identifiés

| Manque | Conséquence pour le mobile | Piste |
|---|---|---|
| Pas de paiement depuis l'app | Le client paie hors application ; l'Administrateur saisit le paiement | Intégration mobile money (phase 4) |
| Pas de notifications | Ni confirmation, ni rappel, ni suivi en temps réel | Décision Réf. 66 (canal et budget) |
