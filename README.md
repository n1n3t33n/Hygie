# Hygie Sanitaire

Plateforme numérique de gestion d'un service de lavage automobile mobile destiné aux résidences d'Abidjan (Côte d'Ivoire).

**Statut : développement actif du backend.** L'analyse et la modélisation (MERISE + UML) sont terminées. Le backend Django est actuellementc onstruit application par application.

Dernière mise à jour du README : samedi 26 décembre 2026 (voir le [journal des étapes](#14-journal-des-étapes)).

---

## Table des matières

1. [Présentation](#1-présentation)
2. [Surfaces de la plateforme](#2-surfaces-de-la-plateforme)
3. [Stack technique](#3-stack-technique)
4. [Structure du dépôt](#4-structure-du-dépôt)
5. [Architecture du backend](#5-architecture-du-backend)
6. [Rôles, comptes et authentification](#6-rôles-comptes-et-authentification)
7. [Modèle de données et règles de gestion](#7-modèle-de-données-et-règles-de-gestion)
8. [Diagrammes](#8-diagrammes)
9. [Décisions d'architecture](#9-décisions-darchitecture)
10. [Installation et lancement](#10-installation-et-lancement)
11. [Points d'accès de l'API](#11-points-daccès-de-lapi)
12. [Avancement et feuille de route](#12-avancement-et-feuille-de-route)
13. [Points ouverts](#13-points-ouverts)
14. [Journal des étapes](#14-journal-des-étapes)
15. [Conventions de travail](#15-conventions-de-travail)
16. [Auteur et remerciements](#16-auteur-et-remerciements)

---

## 1. Présentation

Hygie Sanitaire propose le lavage de véhicules directement au domicile des clients, dans des résidences (compounds). De petites équipes d'agents interviennent pendant les heures creuses :

| Créneau | Horaires |
|---|---|
| Matin | 4h à 6h30 |
| Soir | 20h à 00h |

La plateforme permet aux clients de réserver ou de s'abonner, aux agents de recevoir et d'exécuter des missions, et à l'équipe de gestion de piloter l'activité (zones, tarifs, paiements, statistiques).

Les comptes Administrateur peuvent recevoir des droits restreints. Cette conception vise une éventuelle commercialisation de la solution à d'autres sociétés de lavage.

---

## 2. Surfaces de la plateforme

| Surface | Technologie | Utilisateurs | État |
|---|---|---|---|
| Application mobile (iOS et Android) | Flutter | Clients et Agents | Non commencée |
| Back-office web | Admin Django, thème Unfold (`/admin/`) | Chefs d'équipe et Administrateurs | Disponible (charte provisoire) |
| Site vitrine public | Next.js | Public | Non commencé |

Les trois surfaces s'appuient sur la même API, fournie par le backend Django.

Reporté à une phase ultérieure :

- le paiement par mobile money (Wave, Orange Money, MTN Money) : en attendant, les statuts de paiement sont gérés manuellement depuis le back-office ;
- l'intégration Odoo.

---

## 3. Stack technique

### Backend

| Composant | Version / détail |
|---|---|
| Python | 3.13.7 |
| Django | 5.2 LTS (5.2.17 dans `requirements.txt`) |
| Django REST Framework | 3.18.0 |
| Authentification | djangorestframework-simplejwt 5.5.1 (contrainte `>=5.5.1` volontaire : elle corrige la faille PYSEC-2026-1305, liée à la désactivation des comptes agents) |
| Documentation d'API | drf-spectacular 0.30.0 ; Swagger UI et Redoc servis par le backend (drf-spectacular-sidecar 2026.10.1, version figée, sans CDN) |
| Configuration | django-environ 0.14.0 |
| Base de données | PostgreSQL 16, pilote psycopg 3.3.5 (`psycopg[binary]`) |
| CORS | django-cors-headers 4.9.0 |
| Images | Pillow 12.3.0 |
| Notifications push | firebase-admin 7.7.0 (Firebase Cloud Messaging, Android et iPhone) |
| Back-office | django-unfold 0.113.0 (thème de l'admin Django) |

Réglages Django : langue `fr`, fuseau horaire `Africa/Abidjan`, clés primaires `BigAutoField`.

### Web (back-office et site vitrine)

Back-office (décision du 25/12/2026) : l'admin Django avec le thème Unfold, servi par le backend sur `/admin/` (app `apps/back_office`). Thème clair ou sombre selon l'appareil ; couleurs et logo réglés dans `hygie_backend/settings/back_office.py`. La couleur principale y est provisoire, en attendant la charte du mobile.

Site vitrine : Next.js 16, Tailwind CSS v4, shadcn/ui, Motion.

### Mobile

Flutter, ciblant iOS et Android.

---

## 4. Structure du dépôt

Dépôt : [github.com/n1n3t33n/Hygie](https://github.com/n1n3t33n/Hygie). Branches : `main` (versions stables, taguées) et `develop` (intégration) ; voir [conventions de travail](#15-conventions-de-travail).

Le dépôt contient l'ensemble du back-end du projet. Une fois le backend terminé, des branches dédiées seront créées, notamment pour le frontend, le mobile et le web.

```text
Hygie/
├── .github/workflows/tests.yml     # Intégration continue (tests à chaque push et PR)
├── docs/                           # Contrat d'API mobile
├── code/
│   └── hygie_backend/              # Projet Django (racine : manage.py, .env)
│       ├── manage.py
│       ├── requirements.txt
│       ├── .env.example
│       ├── apps/
│       │   ├── back_office/            # Accès, connexion, langue et habillage du back-office
│       │   ├── comptes/
│       │   ├── reservations/
│       │   ├── paiements/
│       │   ├── missions/
│       │   ├── evaluations/
│       │   ├── pilotage/
│       │   └── notifications/
│       ├── locale/                 # Traduction anglaise des messages de l'API
│       └── hygie_backend/          # Paquet de configuration
│           ├── urls.py
│           ├── asgi.py
│           ├── wsgi.py
│           └── settings/           # base.py, development.py, production.py, back_office.py, stockage.py
└── diagrammes/                     # Sources draw.io (.drawio) et exports (.svg, .png)
```

---

## 5. Architecture du backend

Le backend est organisé en sept applications Django, une par domaine métier, regroupées dans `apps/` :

| App | Rôle | Dépend de |
|---|---|---|
| `comptes` | Utilisateurs, profils (Client, Agent, Administrateur), zones, profil courant, mot de passe, sessions, permissions | aucune |
| `reservations` | Véhicules, abonnements, réservations, expiration automatique | `comptes` |
| `paiements` | Tarifs, enregistrement des paiements (qui confirment la réservation) et des remboursements faits hors application | `reservations` |
| `missions` | Tournées, missions, affectation des agents, exécution avec photos | `comptes`, `reservations` |
| `evaluations` | Avis et signalements sur les missions | `missions` |
| `pilotage` | Statistiques de l'Administrateur (lecture seule, aucun modèle) | toutes, sans réciproque |
| `notifications` | Notifications dans l'application (lu / non lu) et push Firebase Cloud Messaging ; appelée par les services de `reservations`, `missions` et `evaluations` | `comptes` |

Ces dépendances proviennent du diagramme de packages UML. Elles déterminent l'ordre de développement : on commence par l'app dont les dépendances sont déjà terminées.

Chaque app suit la même découpe : `models/`, `services/` (règles de gestion), `serializers/`, `views/`, `permissions.py`, `admin/`, `tests/`. Une règle violée lève `ErreurMetier` dans un service ; l'API la traduit en 400 (erreur sur un champ) ou 409 (état de l'objet incompatible).

### Convention fondamentale

Aucune logique métier dans les views. Tout calcul ou règle de gestion (par exemple « créneau libre » ou « date limite d'annulation ») va dans un dossier `services/`, pas dans les views ni directement dans les serializers.

### Migrations

Les apps sont migrées. Les groupes de capacités de l'Administrateur sont créés par des migrations de données, dans l'app propriétaire du modèle. Les migrations de `missions` et `evaluations` sont scindées en deux passes chacune. Ce comportement est attendu : il vient des clés étrangères croisées entre apps.

---

## 6. Rôles, comptes et authentification

### Rôles

Quatre rôles fonctionnels : `client`, `agent`, `chef_equipe`, `administrateur`.

- `Utilisateur` étend `AbstractUser` (`AUTH_USER_MODEL = comptes.Utilisateur`) et porte le téléphone (décision du 26/12/2026) : un numéro n'appartient qu'à un compte, tous rôles confondus (contrainte en base), au format `+225` suivi des 10 chiffres ; numéros étrangers prévus en v2.
- `Client`, `Agent` et `Administrateur` sont des profils reliés à `Utilisateur` par une relation un-à-un.
- Le chef d'équipe n'est pas un profil séparé : c'est une variante de `Agent` (choix `agent_laveur` / `chef_equipe`).
- `get_role()` applique la priorité `administrateur > agent > client` et renvoie `None` pour un utilisateur sans profil.
- Un utilisateur n'a qu'un seul profil. Cette exclusivité est vérifiée dans chaque serializer de création.

### Création des comptes

| Profil | Création |
|---|---|
| Client | Inscription publique (nom, prénom, téléphone obligatoire, zone, point d'eau disponible) |
| Agent | Par un administrateur habilité (téléphone obligatoire) |
| Administrateur | Par un administrateur disposant de la permission dédiée |

L'ajout d'un véhicule est une étape distincte, après l'inscription.

### Authentification JWT

Connexion avec un seul champ `identifiant` : téléphone (saisi sous n'importe quelle forme : `07 07 12 34 56`, `+225…`), e-mail (sans tenir compte des majuscules) ou nom d'utilisateur, pour l'API comme pour le back-office (`apps/comptes/backends.py`). Un nouveau nom d'utilisateur ne peut être ni un numéro ni une adresse e-mail (API et back-office). Après 5 mots de passe faux pour un même identifiant (quelle que soit l'écriture du numéro), la connexion est refusée 15 minutes, même avec le bon mot de passe (`CONNEXION_ECHECS_MAX`, `CONNEXION_BLOCAGE_MINUTES`) ; l'API répond alors 429.

| Paramètre | Développement | Production |
|---|---|---|
| Durée du jeton d'accès | 60 minutes | 15 minutes (`JWT_ACCES_MINUTES`) |
| Durée du jeton de rafraîchissement | 30 jours | 7 jours (`JWT_RAFRAICHISSEMENT_JOURS`) |
| Rotation des jetons de rafraîchissement | Oui | Oui |
| Liste noire après rotation | Oui | Oui |
| Mise à jour de `last_login` | Oui | Oui |
| Limitation des requêtes | Non | 30/min anonyme, 600/h connecté |

Claims personnalisées : `username`, `email`, `telephone`, `is_staff`, `is_superuser` et `role` (`client`, `agent`, `chef_equipe`, `administrateur`), calculée par `get_role()` à la génération du jeton (`apps/comptes/serializers/auth.py`). Les claims `id_zone`, `id_agent` et `id_client` ont été abandonnées (redondantes avec `user_id`).

Changer de mot de passe ou désactiver un compte ferme toutes ses sessions : les jetons de rafraîchissement déjà émis sont mis en liste noire.

Par défaut, toute vue de l'API exige un utilisateur authentifié (`IsAuthenticated`).

### Permissions à deux niveaux

1. Le rôle, déterminé par `get_role()`.
2. La capacité, via les Groups et Permissions natifs de Django.

`is_superuser` donne un accès sans restriction (compte d'amorçage du concepteur, créé automatiquement). La permission personnalisée `comptes.creer_administrateur` contrôle la création d'autres administrateurs. Elle n'est jamais attribuée par défaut, uniquement via un groupe.

Groupes d'administrateur, créés par migration :

| Groupe | App |
|---|---|
| « Administrateur - Gérer les utilisateurs » | `comptes` |
| « Administrateur - Gérer les zones » | `comptes` |
| « Administrateur - Gérer les tarifs » | `comptes` |
| « Administrateur - Consulter les statistiques » | `comptes` (utilisé par `pilotage`) |
| « Administrateur - Consulter les véhicules » | `reservations` |
| « Administrateur - Gérer les abonnements » | `reservations` |
| « Administrateur - Gérer les réservations » | `reservations` |
| « Administrateur - Gérer les paiements » | `paiements` |
| « Administrateur - Consulter les missions » | `missions` |
| « Administrateur - Consulter les évaluations » | `evaluations` |
| « Administrateur - Modérer les avis » | `evaluations` (masquer / réafficher un avis) |

L'Administrateur reste en lecture seule sur les missions et les évaluations : elles émanent des agents et des clients (seule exception : la modération des avis, qui permet de les masquer sans les modifier).

### Back-office

Règles B1 à B3 (`apps/back_office/services/acces.py`) :

| Règle | Contenu |
|---|---|
| B1 | Entrent : les comptes actifs du personnel (`is_staff`, Administrateurs) et les Chefs d'équipe (le rôle suffit). Un Client ou un agent laveur reçoit le même refus qu'un mot de passe faux. Connexion par téléphone, e-mail ou nom d'utilisateur, avec le blocage après 5 essais |
| B2 | L'Administrateur voit ce que ses groupes lui ouvrent. Le Chef d'équipe ne voit que le module Missions : il y crée ses tournées, planifie les réservations confirmées sans mission et choisit les agents, avec les règles M1 à M4 (les mêmes que l'API) ; il ne voit pas les tournées des autres Chefs |
| B3 | Le back-office reste en français, quelle que soit la langue du navigateur (l'API, elle, suit `Accept-Language`) |

Les formulaires du back-office ne contiennent aucune règle : ils appellent les services, qui vérifient sans rien écrire, puis enregistrent (sous verrou) et préviennent le Client et les agents.

---

## 7. Modèle de données et règles de gestion

### Entités principales

| Entité | App | Description |
|---|---|---|
| `Zone` | comptes | Zone de service. Types : `compound_ferme`, `quartier_ouvert` |
| `Client`, `Agent`, `Administrateur` | comptes | Profils liés à `Utilisateur` |
| `TypeVehicule` | reservations | Type de véhicule et prix d'un lavage, gérés dans le back-office (ajout, renommage, désactivation, prix) |
| `FormuleAbonnement` | reservations | Formule de forfait mensuel gérée dans le back-office : lavages par mois, remise en % |
| `Vehicule` | reservations | Immatriculation, type (`TypeVehicule`), lié à un Client |
| `Abonnement` | reservations | Formule et type de véhicule choisis à la souscription ; lavages par mois, remise et prix mensuel figés ; date de début et de fin, lié à un Client |
| `Reservation` | reservations | Date, créneau (matin / soir), statut, type de véhicule, montant figé, lieu figé (zone, repère, GPS facultatif), lié à un Véhicule (0..1) et à un Abonnement (0..1) |
| `Tarif` | paiements | Catalogue libre (options, suppléments), sans effet sur les montants |
| `MoyenPaiement` | paiements | Moyen de paiement accepté (code stable, nom, instructions affichées au client, ordre, actif), géré dans le back-office ; au départ Wave, Orange Money et MTN Money, l'Administrateur peut en ajouter (espèces…) ou en désactiver |
| `Paiement` | paiements | Montant, moyen de paiement (`MoyenPaiement`), date ; lié à une Réservation |
| `PaiementAbonnement` | paiements | Paiement d'un mois d'abonnement (forfait), saisi par l'Administrateur ; plafonné au prix mensuel |
| `Remboursement` | paiements | Remboursement d'un Paiement fait à la main hors application, enregistré par l'Administrateur : montant, mode, date, motif ; jamais modifiable ni supprimable |
| `Tournee` | missions | Journée de travail créée par un Chef d'équipe |
| `Mission` | missions | Exécution d'une réservation : agents (table `Realise`), démarrage, fin, photos avant et après |
| `Avis` | evaluations | Note de 1 à 5 et commentaire, un par mission terminée |
| `Signalement` | evaluations | Anomalie signalée par le client ou un agent sur une mission |

### Règles de gestion

| Règle | Contenu |
|---|---|
| RG1 | Un point d'eau est requis au lieu du lavage |
| E-mail | Facultatif ; une adresse renseignée n'appartient qu'à un compte, sans tenir compte des majuscules (contrôle à l'inscription, à la création par l'Administrateur et dans le profil ; contrainte en base) |
| Lieu | Chaque réservation fige son lieu (zone, repère obligatoire, GPS facultatif) ; le profil Client garde le dernier lieu utilisé pour le pré-remplir |
| RG2 | Photo avant obligatoire pour démarrer une mission, photo après pour la terminer |
| RG3 | Deux créneaux : matin (4h–6h30) et soir (20h–00h) |
| RG4 | Le Client annule jusqu'à la veille ; l'Administrateur à tout moment avant la fin |
| Langue | Messages de l'API dans la langue de la requête (`Accept-Language`, français par défaut, anglais proposé) ; notifications et push dans la langue du compte (`langue`), choisie à l'inscription et modifiable dans le profil |
| Rappel | La veille du lavage, le Client d'une réservation confirmée reçoit un rappel (liste et push) ; un seul rappel par réservation, même si la commande repasse |
| RG5 | Le véhicule est optionnel sur une réservation |
| RG6 | Un client n'a qu'une réservation par date et créneau |
| RG7 | Une mission ne se termine qu'après avoir été démarrée |
| RG8 | Un Chef d'équipe n'encadre que sa propre tournée |
| RG9 | Un avis n'est possible qu'après la fin de la mission |
| RG10 | Paiement hors application, par un moyen de paiement actif de la liste gérée dans le back-office (rien en dur) ; un moyen se désactive, il ne se supprime pas, et l'historique le garde |
| Prix | Le prix d'un lavage dépend du type de véhicule (table administrable, rien en dur) ; le type est obligatoire sur une réservation et son montant est figé à la création. Acompte libre ; le total payé ne dépasse jamais le montant |
| Forfait | Abonnement = forfait mensuel (lavages par mois × prix du type × (1 − remise)) ; les lavages compris (montant 0) sont confirmés dès que leur mois a reçu un paiement ; au-delà du quota, prix normal |

Les décisions provisoires du 22/12/2026 (paiement, missions, évaluations, statistiques) sont écrites dans la docstring de chaque service et dans les notes du backlog Notion.

### Cycle de vie d'une réservation

`en_attente` puis `confirmee` (par un paiement, par le paiement du mois d'abonnement pour un lavage compris, ou par l'Administrateur) puis `terminee` (à la fin de la mission), ou `annulee` (client jusqu'à la veille, administrateur, ou expiration automatique d'une réservation restée en attente).

Les états d'une mission (`planifiee`, `en_cours`, `terminee`) sont dérivés des horodatages (pas de champ de statut littéral).

---

## 8. Diagrammes

Les diagrammes se trouvent dans le dossier [`diagrammes/`](diagrammes/), rangés par méthode, puis par format, puis par type de diagramme :

```text
diagrammes/
├── merise/
│   ├── png/   # exports image (Hygie MCD, Hygie MCT, Hygie MLD)
│   ├── svg/   # exports vectoriels, affichés ci-dessous
│   └── xml/   # sources éditables draw.io (.drawio)
└── uml/
    ├── png/   ┐
    ├── svg/   ├─ chacun avec les mêmes sous-dossiers : activité, cas d'utilisation, classe,
    └── xml/   ┘  communication, composants, deploiement, etats, packages, sequence
```

Les diagrammes de séquence sont numérotés comme les processus du MCT (P1 à P7).

Les sources `.drawio` sont la référence. Elles ont été remises en conformité avec le code le 25/12/2026 (version 4 : 18 entités, paiement enregistré par l'administrateur, remboursements, notifications, services externes), puis le 26/12/2026 pour la tarification (version 5 du MCD, du MLD, des classes et des séquences P1 à P4 : types de véhicule, formules et paiements d'abonnement, montant figé, 21 entités). Les images PNG et SVG ci-dessous sont exportées depuis ces sources avec draw.io ; les SVG contiennent aussi le diagramme, ils s'ouvrent donc directement dans draw.io. Le modèle physique est donné en SQL PostgreSQL dans [`diagrammes/merise/sql/Hygie_MPD.sql`](diagrammes/merise/sql/Hygie_MPD.sql) ; il est produit à partir des migrations, qui restent la référence.

### 8.1 Diagramme de cas d'utilisation

![Diagramme de cas d'utilisation](diagrammes/uml/svg/cas%20d'utilisation/Hygie%20Cas%20d'utilisation.drawio.svg)

### 8.2 Diagramme de classes

![Diagramme de classes](diagrammes/uml/svg/classe/Hygie%20Classes.drawio.svg)

### 8.3 Diagramme d'activité

![Diagramme d'activité : parcours](diagrammes/uml/svg/activit%C3%A9/Hygie%20Activit%C3%A9%20Parcours.drawio.svg)

### 8.4 Diagrammes de séquence

**P1. Inscription**

![Séquence : inscription](diagrammes/uml/svg/sequence/Hygie%20S%C3%A9quence%20P1%20Inscription.drawio.svg)

**P2. Réservation**

![Séquence : réservation](diagrammes/uml/svg/sequence/Hygie%20S%C3%A9quence%20P2%20R%C3%A9servation.drawio.svg)

**P3. Abonnement**

![Séquence : abonnement](diagrammes/uml/svg/sequence/Hygie%20S%C3%A9quence%20P3%20Abonnement.drawio.svg)

**P4. Paiement**

![Séquence : paiement](diagrammes/uml/svg/sequence/Hygie%20S%C3%A9quence%20P4%20Paiement.drawio.svg)

**P5. Planification et exécution**

![Séquence : planification et exécution](diagrammes/uml/svg/sequence/Hygie%20S%C3%A9quence%20P5%20Planification-Ex%C3%A9cution.drawio.svg)

**P6. Évaluation et signalement**

![Séquence : évaluation et signalement](diagrammes/uml/svg/sequence/Hygie%20S%C3%A9quence%20P6%20%C3%89valuation-Signalement.drawio.svg)

**P7. Administration et pilotage**

![Séquence : administration et pilotage](diagrammes/uml/svg/sequence/Hygie%20S%C3%A9quence%20P7%20Administration-Pilotage.drawio.svg)

### 8.5 Diagramme de déploiement

![Diagramme de déploiement](diagrammes/uml/svg/deploiement/Hygie%20D%C3%A9ploiement.drawio.svg)

### 8.6 Autres diagrammes disponibles

- Merise : [MCD](diagrammes/merise/svg/Hygie%20MCD.drawio.svg), [MCT](diagrammes/merise/svg/Hygie%20MCT.drawio.svg), [MLD](diagrammes/merise/svg/Hygie%20MLD.drawio.svg)
- États : [réservation](diagrammes/uml/svg/etats/Hygie%20Etats%20Reservation.drawio.svg), [mission](diagrammes/uml/svg/etats/Hygie%20Etats%20Mission.drawio.svg)
- UML : [communication](diagrammes/uml/svg/communication/Hygie%20Communication.drawio.svg), [composants](diagrammes/uml/svg/composants/Hygie%20Composants.drawio.svg), [packages](diagrammes/uml/svg/packages/Hygie%20Packages.drawio.svg)

---

## 9. Décisions d'architecture

| Décision | Justification |
|---|---|
| `Administrateur` est un profil dédié (un-à-un avec `Utilisateur`) | Même schéma que `Client` et `Agent` ; extension du modèle MERISE documenté |
| Claim `role` calculée, non stockée | Évite un champ redondant dans la base |
| Capacités des administrateurs via Groups/Permissions Django | Mécanisme natif, aucun nouveau modèle nécessaire |
| Relation SOUSCRIT corrigée de n,n à 1,n | Chaque abonnement appartient à un seul client |
| Clé étrangère `Client` directe sur `Reservation` | Écart assumé par rapport au MCD v3, où le lien passait indirectement par Véhicule ou Abonnement, tous deux optionnels |
| Exclusivité des profils par validation dans les serializers | Choisie plutôt qu'une contrainte multi-tables complexe en base |
| Logique métier dans `services/` | Voir [architecture du backend](#5-architecture-du-backend) |
| Back-office = admin Django + Unfold, pas Next.js (25/12/2026) | Le back-office réutilise les fiches, permissions et règles déjà écrites, et il est prêt pour la sortie des applications ; Next.js reste pour le site vitrine |
| Notifications : liste dans l'application + push FCM (24/12/2026) | Un WebSocket seul n'atteint pas un téléphone dont l'application est fermée ; le push part après la validation de la transaction et son échec ne bloque jamais l'action. WebSocket (Django Channels) prévu plus tard seulement |

---

## 10. Installation et lancement

### Prérequis

- Python 3.13.7
- PostgreSQL 16
- Git

### Étapes (backend)

```bash
# 1. Cloner le dépôt et se placer à la racine du projet Django
git clone https://github.com/n1n3t33n/Hygie.git
cd Hygie/code/hygie_backend

# 2. Créer et activer un environnement virtuel
python -m venv venv
# Windows (PowerShell) :
venv\Scripts\Activate.ps1
# Linux / macOS :
source venv/bin/activate

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Créer le fichier d'environnement à partir du modèle
# Windows (PowerShell) :
Copy-Item .env.example .env
# Linux / macOS :
cp .env.example .env

# 5. Créer la base PostgreSQL (nom attendu par défaut : hygie_db), puis
#    renseigner USER et PASSWORD dans DATABASE_URL (fichier .env)

# 6. Appliquer les migrations
python manage.py migrate

# 6 bis. (Après avoir modifié un message) régénérer et compiler la traduction anglaise :
#    GNU gettext requis (Windows : winget install mlocati.GetText ; Linux : apt install gettext)
python manage.py makemessages -l en --ignore=venv --ignore="*/tests/*" --ignore="*/migrations/*" --no-location
python manage.py compilemessages --ignore=venv

# 7. Lancer le serveur de développement
python manage.py runserver

# 8. Lancer les tests
python manage.py test apps
```

Les mêmes vérifications (`check`, `makemigrations --check`, `test apps`) tournent automatiquement sur GitHub Actions, avec PostgreSQL 16, à chaque push sur `main` ou `develop` et sur chaque Pull Request.

Au déploiement, `python manage.py collectstatic` rassemble les fichiers du back-office (thème Unfold) dans `staticfiles/`, que l'hébergeur doit servir sous `/static/`.

Tâches quotidiennes à planifier une fois l'hébergeur choisi (`--dry-run` pour simuler) :

- `python manage.py expirer_reservations`, après minuit (heure d'Abidjan) ;
- `python manage.py envoyer_rappels_veille`, en fin d'après-midi (par exemple 18h), éventuellement plusieurs fois : un rappel ne part jamais deux fois.

Le fichier `manage.py` utilise par défaut les réglages `hygie_backend.settings.development` (PostgreSQL local via `DATABASE_URL`, `DEBUG=True`).

### Variables d'environnement

Le fichier `.env` se place à la racine du projet Django, à côté de `manage.py`. Le modèle est fourni dans `.env.example`.

```dotenv (.env)
DJANGO_SECRET_KEY=change-me
DEBUG=True
DATABASE_URL=postgres://USER:PASSWORD@localhost:5432/hygie_db
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:3000
```

| Variable | Rôle |
|---|---|
| `DJANGO_SECRET_KEY` | Clé secrète de Django. La valeur `change-me` est à remplacer |
| `DEBUG` | Mode debug (`True` en local) |
| `DATABASE_URL` | Connexion à PostgreSQL (utilisateur, mot de passe, hôte, port, base) |
| `ALLOWED_HOSTS` | Hôtes autorisés, séparés par des virgules |
| `CORS_ALLOWED_ORIGINS` | Origines autorisées pour les appels cross-origin (ici le futur site vitrine Next.js en local) |

Les variables facultatives de production (durées des jetons, limites de requêtes, HSTS, proxy HTTPS), l'envoi d'e-mails (Brevo), le stockage des photos (disque ou Supabase Storage) et `FCM_FICHIER_IDENTIFIANTS` (chemin du fichier JSON du compte de service Firebase ; vide = push désactivé, les notifications restent dans l'application) sont documentées dans `.env.example`. Ce fichier JSON est un secret : il reste hors du dépôt (motifs `*firebase-adminsdk*.json` et `*compte-service*.json` dans `.gitignore`).

Le fichier `.env` contient des secrets : il ne doit jamais être envoyé sur GitHub.

---

## 11. Points d'accès de l'API

Routes déclarées dans `hygie_backend/urls.py`.

| Route | Rôle |
|---|---|
| `/admin/` | Back-office (admin Django, thème Unfold) : Administrateurs et Chefs d'équipe |
| `/api/auth/login/` | Obtention d'une paire de jetons (accès + rafraîchissement) |
| `/api/auth/refresh/` | Rafraîchissement du jeton d'accès (avec rotation) |
| `/api/auth/verify/` | Vérification d'un jeton |
| `/api/schema/` | Schéma OpenAPI |
| `/api/docs/` | Documentation Swagger |
| `/api/redoc/` | Documentation Redoc |
| `/api/comptes/` | Routes de l'app `comptes` |
| `/api/reservations/` | Routes de l'app `reservations` |
| `/api/paiements/` | Routes de l'app `paiements` |
| `/api/missions/` | Routes de l'app `missions` |
| `/api/evaluations/` | Routes de l'app `evaluations` |
| `/api/pilotage/statistiques/` | Statistiques de l'Administrateur (`?du=&au=`) |
| `/api/notifications/` | Routes de l'app `notifications` (tous les rôles, ses propres notifications) |

| App | Routes principales |
|---|---|
| `comptes` | `inscription/`, `me/` (GET, PATCH), `mot-de-passe/`, `mot-de-passe-oublie/` (+ `confirmer/`), `zones/`, `gestion-utilisateurs/{agents,clients,administrateurs}/` (+ `desactiver/`, `reinitialiser-mot-de-passe/`) |
| `reservations` | racine : les réservations (`{id}/` + `annuler/`, `confirmer/`, `terminer/`) ; `types-vehicule/`, `formules-abonnement/`, `vehicules/`, `abonnements/` (+ `mois/`) |
| `paiements` | racine : les paiements des réservations (`{id}/`) ; `tarifs/`, `moyens-paiement/`, `paiements-abonnement/`, `remboursements/` |
| `missions` | racine : les missions (`{id}/` + `demarrer/`, `terminer/`) ; `tournees/`, `reservations-a-planifier/?date=`, `agents/?date=&creneau=` |
| `evaluations` | `avis/`, `signalements/` |
| `notifications` | racine (liste, `?non_lues=true`), `<id>/lire/`, `tout-lire/`, `non-lues/`, `appareils/` (POST), `appareils/<jeton>/` (DELETE) |

Au 26 décembre 2026, le schéma OpenAPI 3.0.3 compte 67 routes ; `spectacular --validate` ne signale aucune erreur. Le détail par écran des applications mobiles, avec les manques connus, est dans [docs/contrat-api-mobile.md](docs/contrat-api-mobile.md). Les écrans à modéliser, les décisions de conception et l'ordre de travail sont dans [docs/prompt-passage-mobile.md](docs/prompt-passage-mobile.md). Le brief du logo et de la charte graphique (décisions, palette aux contrastes vérifiés, prompts pour Canva et Google Stitch) est dans [docs/prompt-logo-charte.md](docs/prompt-logo-charte.md).

---

## 12. Avancement et feuille de route

### Phase 1. Analyse et modélisation (terminée)

- [x] Modélisation MERISE (MCD v3)
- [x] Modélisation UML (cas d'utilisation, classes, activité, séquences, états, déploiement, composants, packages)

### Phase 2. Backend Django (terminée, version `v1.1.0-backend`)

- [x] Structure du projet et réglages séparés (base / développement / production durcie)
- [x] Authentification JWT (connexion, rafraîchissement avec rotation, vérification, claim `role`)
- [x] App `comptes` : inscription, gestion des utilisateurs, désactivation, zones, profil courant, changement de mot de passe, fermeture des sessions
- [x] App `reservations` : véhicules, abonnements, réservations (RG3 à RG6), expiration automatique
- [x] App `paiements` : tarifs, enregistrement des paiements qui confirment la réservation
- [x] App `missions` : tournées, missions, affectation, exécution avec photos (RG2, RG7, RG8)
- [x] App `evaluations` : avis (RG9) et signalements
- [x] App `pilotage` : statistiques de l'Administrateur
- [x] Tests automatiques sur PostgreSQL 16 et intégration continue GitHub Actions
- [x] Recette de bout en bout par l'API (34 étapes, du compte client à l'avis)
- [x] Swagger UI et Redoc servis par le backend, version figée (`/api/docs/`, `/api/redoc/`)
- [x] Compléments pour le mobile : détail de la réservation dans une mission, liste des agents pour le Chef d'équipe, modification du profil (`PATCH /api/comptes/me/`)
- [ ] Paiement dans l'application (voir [contrat d'API](docs/contrat-api-mobile.md))
- [x] App `notifications` : liste dans l'application et push Firebase Cloud Messaging (réservation confirmée, annulée ou expirée, rappel la veille du lavage, mission planifiée, agents modifiés, mission démarrée ou terminée, signalement)
- [ ] Projet Firebase et fichier du compte de service à créer au déploiement (`FCM_FICHIER_IDENTIFIANTS`)
- [x] Prix selon le type de véhicule et abonnement en forfait mensuel
- [x] Connexion par téléphone, e-mail ou nom d'utilisateur (un numéro = un compte)
- [x] Rappel la veille du lavage
- [x] Moyens de paiement configurables dans le back-office
- [x] Messages de l'API, notifications et push en français et en anglais (`Accept-Language`, langue du compte)
- [x] Back-office : admin Django avec le thème Unfold, planification par le Chef d'équipe
- [x] Version `v1.1.0-backend` (27/12/2026 : 725 tests, 67 routes)

### Phase 3. Interfaces (modélisation mobile en cours)

- [ ] Modélisation mobile : parcours, charte graphique, maquettes
- [ ] Application Hygie Client (Flutter, Android d'abord)
- [ ] Application Hygie Agent (Flutter : Agent laveur et Chef d'équipe)
- [ ] Site vitrine public (Next.js)

### Phase 4. Évolutions ultérieures

- [ ] Paiement par mobile money (Wave, Orange Money, MTN Money)
- [ ] Intégration Odoo
- [ ] Notifications en direct dans l'application ouverte (WebSocket, Django Channels)
- [ ] Envoi des push en tâche de fond (file d'attente) si le volume l'exige

---

## 13. Points ouverts

| Point | Détail |
|---|---|
| Décisions du 22/12/2026 | Validées : paiement non exigé avant le lavage, remboursements faits hors application et enregistrés par l'Administrateur, lieu figé sur la réservation, règles des missions et des évaluations. Reste à valider : la liste des statistiques |
| Swagger `/api/docs/` | Swagger UI et Redoc sont servis par le backend dans une version figée (plus de CDN en `@latest`) ; les pages, le schéma et chaque fichier chargé répondent (200), schéma valide. Reste à regarder les pages dans un navigateur : sur le poste de développement, le navigateur automatisé n'a pas pu démarrer (mémoire insuffisante) |
| Manques pour le mobile | Paiement dans l'application ([contrat d'API](docs/contrat-api-mobile.md)) |
| Envoi d'e-mails | Mot de passe oublié par e-mail (code à 6 chiffres) : fournisseur retenu le 24/12/2026 : Brevo (300 e-mails par jour gratuits, SMTP) ; au déploiement, créer le compte, valider l'adresse d'expédition et renseigner `EMAIL_URL` et `DEFAULT_FROM_EMAIL` (exemple dans `.env.example`) ; ajout du SMS quand les clients seront nombreux. L'administrateur peut aussi réinitialiser un mot de passe (mot de passe temporaire, affiché une seule fois) |
| Notifications | Décidé le 24/12/2026 : liste dans l'application + push FCM. Reste à créer le projet Firebase et à remettre au serveur le fichier du compte de service ; le WebSocket viendra plus tard |
| Photos des missions | Réduites à l'envoi (JPEG, 1600 px de côté au plus). Disque en développement ; Supabase Storage (compatible S3, bucket privé, liens signés valables 1 h) retenu le 24/12/2026 pour les tests en ligne puis la production : créer le bucket et renseigner `STOCKAGE_FICHIERS=s3` et les variables `S3_*` |
| Hébergement | Non choisi : HSTS, cache partagé pour la limitation des requêtes, tâches quotidiennes (expiration, rappel la veille) et taille maximale des envois (10 Mo pour les photos) à configurer |
| Numéro de téléphone non vérifié | En v1 le numéro n'est pas confirmé par SMS : quelqu'un peut s'inscrire avec le numéro d'un autre, qui devra passer par l'Administrateur. Avant toute réinitialisation par SMS (v2), ajouter la vérification du numéro et ne l'utiliser qu'une fois vérifié |
| Licence | À définir |

---

## 14. Journal des étapes

La plus récente en premier.

| Date | Étape | Résumé |
|---|---|---|
| 2026-12-27 | Version `v1.1.0-backend` | Clôture du backend (jalon J1) : 725 tests dans la CI, 67 routes, schéma valide ; passage à la modélisation mobile (J2) |
| 2026-12-27 | Documentation de l'API hors CDN | Swagger UI et Redoc servis comme fichiers statiques du backend (drf-spectacular-sidecar, version figée) ; version du schéma 1.1.0 |
| 2026-12-27 | Routes sans répétition | La ressource principale d'une app est servie à sa racine : `/api/reservations/`, `/api/paiements/`, `/api/missions/` (au lieu de `/api/reservations/reservations/`…), comme `/api/notifications/` ; noms de routes inchangés |
| 2026-12-27 | Back-office Unfold | Thème Unfold sur toutes les fiches (charte provisoire, réglée dans `settings/back_office.py`) ; entrée des Administrateurs et des Chefs d'équipe (B1) ; le Chef d'équipe crée ses tournées et planifie ses missions avec les règles de l'API (B2) ; back-office toujours en français (B3) |
| 2026-12-26 | Messages en français et en anglais | Réponses de l'API selon `Accept-Language` (français par défaut) ; langue préférée du compte (`langue`, inscription et profil) pour les notifications et les push ; 175 messages traduits (`locale/en`) ; le back-office reste en français |
| 2026-12-26 | Moyens de paiement configurables | Table `MoyenPaiement` gérée dans le back-office (nom, instructions, ordre, activation ; code stable) ; liste publique `GET /api/paiements/moyens-paiement/` pour le mobile ; un nouveau paiement ou remboursement n'accepte qu'un moyen actif ; reprise de Wave, Orange Money et MTN Money par migration |
| 2026-12-26 | Rappel la veille du lavage | Notification `rappel_veille` (liste et push) pour chaque réservation confirmée du lendemain ; commande `envoyer_rappels_veille` sans doublon (date d'envoi gardée sur la réservation) ; diagrammes MCD, MLD, classes et MPD |
| 2026-12-26 | Connexion par téléphone ou e-mail | Téléphone porté par le compte (un numéro = un compte, format +225 normalisé, contrainte en base) ; un seul champ `identifiant` (téléphone, e-mail ou nom d'utilisateur) pour l'API et le back-office ; migration qui s'arrête sur un numéro illisible ou partagé |
| 2026-12-26 | Diagrammes de la tarification | MCD, MLD, classes, séquences P1 à P4 et MPD mis à jour (types de véhicule, formules et paiements d'abonnement, montant figé) ; PNG et SVG réexportés |
| 2026-12-26 | Prix selon le type de véhicule | Types de véhicule et formules d'abonnement gérés dans le back-office (rien en dur) ; montant figé sur la réservation, paiements plafonnés avec reste à payer ; abonnement en forfait mensuel (quota de lavages compris, paiement du mois qui les confirme) |
| 2026-12-25 | Diagrammes conformes au code | MCD, MLD, MCT, classes, états, séquences P1 à P7, cas d'utilisation, activité, communication, composants, paquets et déploiement mis à jour ; MPD en SQL généré depuis les migrations |
| 2026-12-24 | Notifications | App `notifications` : liste lu / non lu, compteur, enregistrement des appareils, push Firebase Cloud Messaging après validation de la transaction (jetons invalides supprimés, échec sans effet sur l'action) ; branchée sur les réservations, les missions et les signalements |
| 2026-12-24 | Photos et e-mails | Photos réduites à l'envoi ; stockage au choix : disque ou compatible S3 (Supabase Storage) ; configuration Brevo documentée |
| 2026-12-22 | Mot de passe oublié | Par e-mail (code à 6 chiffres, 15 minutes, 5 essais, limitation des appels) et par l'administrateur (mot de passe temporaire) ; réglages d'e-mail |
| 2026-12-22 | Fin fonctionnelle du backend | Missions, évaluations, statistiques, CI GitHub Actions, réglages de production, fermeture des sessions, recette de bout en bout, contrat d'API mobile |
| 2026-12-22 | Paiements | Tarifs et enregistrement des paiements qui confirment la réservation |
| 2026-12-21 | Comptes finalisés, tests des réservations | Zones, profil courant, mot de passe ; 105 tests des règles de réservation |
| 2026-12-21 | Remise en ordre du dépôt | Historique reconstitué en branches et tags `v0.1.0` à `v0.4.0`, `develop`, `.gitignore` à la racine, diagrammes rangés |
| 2026-10-18 | Création du README | Premier README complet : présentation, architecture, installation, diagrammes, feuille de route |
| Avant | App `comptes` terminée | Inscription, CRUD, désactivation, permissions, 21 tests passants |
| Avant | Authentification JWT | Connexion, rafraîchissement avec rotation, vérification, claims personnalisées |
| Avant | Modélisation | MERISE et UML finalisés ; modèles des cinq apps migrés |

---

## 15. Conventions de travail

- Une préoccupation par session : chaque session est consacrée à un seul bloc technique, et le travail validé est commité avant de passer au suivant.
- Avant d'écrire du code, les fichiers existants concernés sont relus.
- La documentation n'est mise à jour qu'après validation explicite de l'étape.
- Aucune logique métier dans les views (voir [architecture du backend](#5-architecture-du-backend)).
- Git Flow allégé : une branche par tâche (`feature/`, `fix/`, `test/`, `docs/`, `chore/`, `ci/`) partie de `develop`, fusionnée par Pull Request une fois la CI verte ; `main` ne reçoit que des versions taguées. Messages de commit conventionnels, en français.
- Lire l'historique par branche fusionnée : `git log --oneline --first-parent develop`.

---

## 16. Auteur et Remerciements

- Auteur : Moussa Ben Youssouf TRAORE, [github.com/n1n3t33n](https://github.com/n1n3t33n)
- Profession : Etudiant en L3 Computer Science à L'Institut Ivoirien de Technologie
- Remerciements : à venir
---
