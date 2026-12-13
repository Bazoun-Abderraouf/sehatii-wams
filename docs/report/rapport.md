<div class="cover">

**Université M'Hamed Bougara de Boumerdès (UMBB)**\
Faculté des Sciences, Département d'informatique\
ING4 Génie Logiciel, semestre 7\
Matière : WAMS (Web Avancé et Microservices)

# Sehatii : pipeline microservices complet

## Plateforme de prise de rendez-vous médicaux en Algérie

Rapport technique, version 1.0, 12 décembre 2026

**Groupe :** Bazoun Abderraouf, Aissaoui Djamel Eddine, Bouchiouani Abderrahmane, Boudhane Zakaria, Kendel Yasser, Richi Amine

Dépôt Git : `github.com/Bazoun-Abderraouf/sehatii-wams`

</div>

<div class="toc-title">Sommaire</div>

1. Contexte et objectifs
2. Architecture générale
3. Les services et leurs API
4. Les données de chaque service
5. Les flux principaux
6. Sécurité
7. Communication asynchrone (RabbitMQ)
8. Découverte de services et reverse proxy (Consul, Traefik)
9. Déploiement
10. Tests et résultats
11. Captures d'écran
12. État de réalisation
13. Limites et perspectives
14. Annexe : décisions de conception

# 1. Contexte et objectifs

Ce chapitre constitue le document de contexte demandé par l'énoncé : contexte, besoins métier, utilisateurs cibles, contraintes fonctionnelles et techniques, et justification du domaine.

## 1.1 Contexte

En Algérie, prendre rendez-vous chez un médecin privé passe encore presque toujours par le téléphone ou par un déplacement au cabinet. Le patient doit appeler plusieurs cabinets aux heures d'ouverture, souvent sans réponse, et ne sait pas quels médecins d'une spécialité exercent dans sa wilaya. Le cabinet, lui, gère un agenda papier ou un tableur, avec des doubles réservations, des oublis et des annulations dont le patient n'est pas toujours prévenu.

**Sehatii** (« ma santé ») est une plateforme de prise de rendez-vous médicaux pensée pour ce contexte : recherche d'un médecin par spécialité et par wilaya, consultation de ses créneaux libres, réservation en quelques clics, et notification du patient et du médecin à chaque réservation ou annulation. Le groupe a conçu la version complète de Sehatii dans un autre module ; pour le projet WAMS, l'enseignant a validé Sehatii comme sujet du groupe, et nous en reconstruisons ici le cœur sous forme de **microservices Python/Django**. Aucune ligne de code de la version précédente n'est reprise : seuls le domaine, les règles métier et le découpage en services sont conservés.

## 1.2 Problématique

Comment permettre à un patient de réserver un créneau réellement libre chez un médecin privé, **sans double réservation**, tout en informant les deux parties de façon fiable, avec une architecture distribuée où chaque composant peut être déployé, mis à l'échelle et tomber en panne indépendamment des autres ?

## 1.3 Utilisateurs cibles

| Utilisateur | Besoins |
|---|---|
| **Patient** | trouver un médecin par spécialité, wilaya ou nom ; voir ses créneaux libres ; réserver ; consulter et annuler ses rendez-vous ; être notifié |
| **Médecin** | publier ses disponibilités hebdomadaires et la durée de ses créneaux ; consulter son agenda jour par jour ; annuler un rendez-vous avec un motif ; tenir son profil à jour ; être notifié |
| **Administrateur** | créer les comptes et profils des médecins ; désactiver ou réactiver un médecin ; voir et annuler tous les rendez-vous ; surveiller l'état du système |

## 1.4 Besoins métier

- **B1.** Recherche publique des médecins actifs, filtrée par spécialité, wilaya (les 58 wilayas officielles) et nom, avec pagination.
- **B2.** Calcul des créneaux libres d'un médecin pour une date : découpage de ses plages hebdomadaires selon la durée de créneau (15, 20, 30, 45 ou 60 minutes), en retirant les créneaux passés et ceux déjà réservés.
- **B3.** Réservation d'un créneau par un patient, avec la garantie qu'**un créneau ne peut être réservé qu'une seule fois**, même si plusieurs patients cliquent en même temps.
- **B4.** Annulation : par le patient (pas pour un rendez-vous passé), par le médecin ou l'administrateur (motif obligatoire). Un créneau annulé redevient libre.
- **B5.** Notifications en français au patient et au médecin à chaque réservation et annulation.
- **B6.** Inscription libre des patients ; comptes médecins créés par l'administrateur.

## 1.5 Contraintes fonctionnelles

- Fuseau horaire Africa/Algiers ; semaine de travail du dimanche au jeudi.
- Interface entièrement en français.
- Rôles PATIENT, MÉDECIN, ADMINISTRATEUR, chacun ne voyant que ses propres données (un patient ne voit jamais le rendez-vous d'un autre).
- Réservation au plus 60 jours à l'avance.
- Périmètre volontairement minimal mais complet : les tickets de file d'attente, la téléconsultation, le report de rendez-vous, les rappels SMS ou e-mail et le paiement de la version complète sont hors périmètre (chapitre 13).

## 1.6 Contraintes techniques

Imposées par l'enseignant : backend **Python/Django**, construit uniquement avec les technologies du cours : Django, Django REST Framework, Simple JWT, Pika et RabbitMQ, Consul, Traefik. Les exigences minimales de l'énoncé et la façon dont nous y répondons :

| # | Exigence | Réponse |
|---|---|---|
| 2.1 | Application REST métier (CRUD et endpoints métier) | **directory-service** et **booking-service** |
| 2.2 | Service d'authentification dédié, jetons, rôles et permissions | **auth-service** : JWT RS256, rôles PATIENT/DOCTOR/ADMIN, groupes et permissions Django |
| 2.3 | Application web classique consommant l'API | **ui-service** : templates Django, appels aux API via Traefik, jetons gardés dans la session |
| 2.4 | Communication asynchrone (RabbitMQ) | booking publie `appointment.booked` et `appointment.cancelled` ; le worker de **notification-service** les consomme |
| 2.5 | Registre et découverte (Consul) | chaque service s'enregistre avec un health check ; booking découvre directory via Consul |
| 2.6 | Reverse proxy et load balancer (Traefik) | Traefik avec le fournisseur Consul Catalog ; deux instances de directory |
| 2.7 | Déploiement multi-serveurs | un portable par service, plus un portable d'infrastructure (chapitre 9) |

Contraintes pratiques : le déploiement se fait sur les portables des membres du groupe (Windows, Fedora, Arch Linux), sur un réseau Wi-Fi local, sans serveur de base de données à installer.

## 1.7 Justification du domaine

- **Un vrai besoin local**, connu du groupe, avec des utilisateurs bien identifiés.
- **Un domaine qui se découpe naturellement en services** : identité, annuaire, réservation, notifications et interface ont des données, des rythmes de changement et des exigences différents.
- **Une règle métier forte** (pas de double réservation) qui oblige à réfléchir à la cohérence des données dans un système distribué.
- **Un flux asynchrone naturel** : la notification est un effet de bord qui ne doit ni ralentir ni bloquer la réservation.
- **Un sujet validé** par l'enseignant, distinct de ceux des autres groupes.

# 2. Architecture générale

![Architecture microservices de Sehatii](../diagrams/architecture.png)

L'application est composée de **cinq microservices Django** et de **trois composants d'infrastructure** :

- **auth-service** : comptes, rôles, émission des jetons JWT.
- **directory-service** : spécialités, wilayas, profils des médecins, disponibilités hebdomadaires.
- **booking-service** : calcul des créneaux, rendez-vous, publication des événements.
- **notification-service** : une API REST et un worker RabbitMQ qui crée les notifications.
- **ui-service** : l'application web (templates Django, en français).
- **Traefik** : passerelle d'API (API gateway), reverse proxy et load balancer.
- **Consul** : registre de services, health checks, découverte.
- **RabbitMQ** : broker de messages.

**Principes appliqués (vocabulaire du cours) :**

- **API gateway** : le navigateur et l'UI n'appellent qu'une seule adresse, Traefik, qui route selon le préfixe du chemin.
- **Database per service** : chaque service a sa propre base SQLite, sur sa propre machine ; aucune clé étrangère ne traverse les frontières. Un service garde l'identifiant d'un objet d'un autre service, et une copie (snapshot) des quelques champs dont il a besoin.
- **Couplage faible** : les services ne se connaissent que par leurs API HTTP et par les événements RabbitMQ.
- **Communication synchrone et asynchrone** : HTTP pour ce qui doit répondre tout de suite (vérifier un créneau), RabbitMQ pour ce qui peut attendre (notifier).
- **Découverte côté serveur** (Traefik lit Consul) et **côté client** (booking interroge Consul pour trouver une instance de directory).
- **Services stateless** : aucune session côté API ; chaque requête porte son jeton JWT, vérifié localement. Seule l'UI garde une session, propre à elle.
- **Scalabilité horizontale** : une deuxième instance de directory s'ajoute sans configuration ; Traefik répartit la charge (round robin).
- **Résilience** : outbox transactionnel, file durable, health checks, repli sur la passerelle (chapitre 5.5).

**Pourquoi ce découpage.** L'identité change rarement et doit être isolée car elle détient la clé privée. L'annuaire est une donnée publique très lue, candidate naturelle à la réplication. La réservation porte la seule règle de cohérence forte. La notification est un effet de bord, donc asynchrone. L'interface est un client des API comme le serait une application mobile.

# 3. Les services et leurs API

| Service | Port | Route Traefik | Données | Appelle |
|---|---|---|---|---|
| auth-service | 8001 | `/api/auth` | comptes, rôles, clé de signature | personne |
| directory-service | 8002 (+ 8012) | `/api/directory` | spécialités, wilayas, médecins, disponibilités | personne |
| booking-service | 8003 | `/api/booking` | rendez-vous, outbox | directory (HTTP, via Consul), RabbitMQ |
| notification-service | 8004 | `/api/notifications` | notifications | RabbitMQ (consommation) |
| ui-service | 8000 | `/` (priorité 1) | sessions Django | toutes les API via Traefik ; Consul (page système) |

Chaque service expose aussi `GET /health/` (utilisé par Consul) et ajoute l'en-tête `X-Sehatii-Instance` à chaque réponse, ce qui rend la répartition de charge visible.

**Concepts Django/DRF utilisés :** un projet et une application par service, modèles et migrations, `ModelSerializer` avec validation (`validate_<champ>`, `validate`), `ModelViewSet` et `DefaultRouter`, `@action` pour les endpoints métier, filtrage par utilisateur dans `get_queryset()`, permissions par action dans `get_permissions()`, classes `BasePermission` personnalisées, pagination (10 éléments), commandes de gestion.

## 3.1 auth-service (`/api/auth/`)

| Méthode et chemin | Qui | Rôle |
|---|---|---|
| `POST register/` | tous | inscription d'un PATIENT ; 201 ; e-mail déjà utilisé : 400 ; mot de passe < 8 caractères : 400 |
| `POST token/` | tous | `{email, password}` → `{access, refresh}` ; mauvais mot de passe ou compte désactivé : 401 |
| `POST token/refresh/` | tous | `{refresh}` → `{access}` |
| `GET me/` | authentifié | son propre compte (jamais le mot de passe) |
| `GET public-key/` | tous | la clé publique RS256 |
| `accounts/` (ModelViewSet) | ADMIN | liste (`?role=`), détail, création (tout rôle), modification partielle (`full_name`, `phone`, `is_active`, `role`) ; suppression refusée (405 : on désactive) |

## 3.2 directory-service (`/api/directory/`)

| Méthode et chemin | Qui | Rôle |
|---|---|---|
| `GET specialties/`, `GET wilayas/` | tous | listes de référence (12 spécialités, 58 wilayas) |
| `GET doctors/?specialty=&wilaya=&q=` | tous | recherche des médecins actifs, paginée |
| `GET doctors/{id}/` | tous | profil avec disponibilités et durée de créneau |
| `POST doctors/`, `PATCH doctors/{id}/` | ADMIN | création (compte unique), modification, activation |
| `GET`/`PATCH doctors/me/` | DOCTOR | son propre profil (bio, adresse, téléphone, tarif, durée de créneau) |
| `GET doctors/by-account/{id}/` | ADMIN | le profil associé à un compte |
| `availability/` (ModelViewSet) | DOCTOR | CRUD de ses propres plages horaires |

Validation des plages : début avant la fin, durée multiple de la durée de créneau, aucun chevauchement avec ses autres plages du même jour.

## 3.3 booking-service (`/api/booking/`)

| Méthode et chemin | Qui | Rôle |
|---|---|---|
| `GET doctors/{id}/slots/?date=AAAA-MM-JJ` | tous | créneaux libres de la date ; médecin inconnu ou inactif : 404 ; date invalide ou à plus de 60 jours : 400 |
| `POST appointments/` | PATIENT | réservation `{doctor_id, start_at}` ; 201 ; hors grille ou passé : 400 ; déjà pris : **409 `SLOT_TAKEN`** |
| `GET appointments/` | authentifié | patient : les siens ; médecin : les siens ; admin : tous ; filtres `?status=`, `?date=` ; paginé |
| `GET appointments/{id}/` | propriétaire ou ADMIN | les autres reçoivent 404 |
| `POST appointments/{id}/cancel/` | patient, médecin concernés, ADMIN | annulation ; motif obligatoire pour médecin et admin ; seulement depuis BOOKED (sinon 409) |

## 3.4 notification-service (`/api/notifications/`)

`GET notifications/` (les siennes, les plus récentes d'abord, paginées), `GET notifications/unread-count/`, `POST notifications/{id}/read/`, `POST notifications/read-all/`. Plus la commande `manage.py consume_events` : le worker RabbitMQ.

## 3.5 ui-service

| Page | Qui | Contenu |
|---|---|---|
| `/` | tous | recherche (spécialité, wilaya, nom) et résultats paginés |
| `/medecins/<id>/` | tous | profil, choix de la date, créneaux libres sous forme de boutons |
| `/medecins/<id>/reserver/` | patient | confirmation (connexion demandée si besoin) |
| `/connexion/`, `/inscription/`, `/deconnexion/` | tous | formulaires Django avec `{% csrf_token %}` |
| `/mes-rendez-vous/` | patient | rendez-vous à venir et passés, annulation |
| `/agenda/`, `/disponibilites/`, `/profil/` | médecin | agenda par jour, plages hebdomadaires, profil |
| `/notifications/` | connecté | liste, marquer comme lu |
| `/admin-portal/medecins/`, `/admin-portal/rendez-vous/` | admin | gestion des médecins (création en deux étapes : compte puis profil), tous les rendez-vous |
| `/systeme/` | admin | état du système lu en direct dans Consul |

L'UI appelle les API côté serveur (style backend-for-frontend) avec `requests`, à travers Traefik. Les jetons sont stockés dans la session Django ; le navigateur ne reçoit qu'un cookie de session HttpOnly. Sur un 401, l'UI rafraîchit le jeton une fois ; si une API est injoignable, elle affiche « Service momentanément indisponible » au lieu d'une erreur.

# 4. Les données de chaque service

| Service | Modèles |
|---|---|
| auth | `Account` : modèle utilisateur personnalisé (`AbstractBaseUser`, `PermissionsMixin`, `AccountManager` avec `create_user` et `create_superuser`, `USERNAME_FIELD = "email"`), champ `role` ; groupes ADMIN, DOCTOR, PATIENT et leurs permissions créés dans un handler `post_migrate` |
| directory | `Specialty` (code, nom), `Wilaya` (numéro 1 à 58, nom), `DoctorProfile` (`account_id`, nom, spécialité, wilaya, adresse, téléphone, bio, tarif en DZD, durée de créneau, actif), `WeeklyAvailability` (médecin, jour de la semaine, début, fin) |
| booking | `Appointment` (patient, snapshot du médecin, début, fin, statut, motif, dates) ; `OutboxEvent` (`event_id` UUID, clé de routage, contenu JSON, date de publication) |
| notification | `Notification` (`event_id`, destinataire, type, titre, texte, rendez-vous, lu le) |
| ui | uniquement la table des sessions Django |

**La garantie contre la double réservation est dans la base de données :**

```python
UniqueConstraint(fields=["doctor_id", "start_at"], condition=Q(status="BOOKED"),
                 name="one_booked_appointment_per_slot")
```

C'est une contrainte d'unicité **partielle** : elle ne porte que sur les rendez-vous BOOKED, donc un créneau annulé redevient réservable. Les créneaux suivent une grille fixe (même heure de début pour tout le monde), ce qui rend la contrainte suffisante.

Toutes les bases SQLite utilisent `timeout=20`, des transactions `IMMEDIATE` et le mode WAL : les écritures concurrentes attendent leur tour au lieu d'échouer avec « database is locked » ; la perdante d'une course reçoit alors l'erreur d'intégrité, transformée en 409.

# 5. Les flux principaux

## 5.1 Connexion

![Séquence de connexion](../diagrams/seq_login.png)

## 5.2 Recherche

UI → Traefik → directory (l'une des deux instances, en round robin ; l'en-tête `X-Sehatii-Instance` indique laquelle) → JSON paginé → template.

## 5.3 Réservation, partie synchrone

![Séquence de réservation](../diagrams/seq_booking.png)

1. L'UI envoie `POST /api/booking/appointments/` via Traefik.
2. booking demande à Consul une instance saine de directory (**découverte côté client**) et l'appelle directement (délai 3 s). Si Consul ou l'instance échoue, il passe par la passerelle.
3. Il vérifie que l'heure demandée est sur la grille du médecin et dans le futur, sinon 400.
4. Dans **une seule transaction**, il écrit le rendez-vous et l'événement dans l'outbox. Si le créneau est déjà pris, la contrainte partielle lève une erreur d'intégrité et la réponse est **409**.
5. Réponse 201 ; l'événement est publié **après le commit**.

## 5.4 Réservation, partie asynchrone

![Séquence asynchrone](../diagrams/seq_async.png)

Après le commit, booking publie `appointment.booked` (message persistant) sur l'exchange topic `sehatii.events` ; la file durable `notifications.appointments` le reçoit ; le worker (prefetch 1) crée deux notifications de façon idempotente puis acquitte le message ; le badge de l'UI affiche le nombre de notifications non lues.

## 5.5 Résilience

| Panne | Comportement | Vérifié |
|---|---|---|
| Worker de notification arrêté | les messages attendent dans la file durable et sont traités au redémarrage | oui (pile Docker) |
| RabbitMQ arrêté | la réservation réussit quand même ; l'événement reste dans l'outbox et est publié plus tard | oui (pile Docker) |
| Une instance de directory arrêtée | Consul la marque critique, Traefik et booking ne l'utilisent plus, la recherche continue | oui (pile Docker) |
| auth-service arrêté | les jetons existants restent valides partout (validation locale) ; seules la connexion et le rafraîchissement échouent | par conception |
| Une API injoignable | l'UI affiche « Service momentanément indisponible » | test unitaire |

# 6. Sécurité

- **JWT signé en RS256.** Seul auth-service détient la clé privée, générée sur sa machine par `scripts/gen_jwt_keys.py` et jamais versionnée. Les autres services récupèrent la **clé publique** au démarrage (`GET /api/auth/public-key/`, trouvée via Consul) et **valident les jetons localement** : signature et expiration. Il n'y a aucun secret partagé, et une API n'a pas besoin d'appeler auth à chaque requête.
- **Jetons :** accès 30 minutes, rafraîchissement 1 jour, claims personnalisés `role`, `email`, `full_name` (en plus de `user_id`). Par simplicité, pas de rotation des jetons de rafraîchissement (`ROTATE_REFRESH_TOKENS=False`).
- **Rôles et permissions :** dans auth-service, groupes Django avec permissions de modèle (`DjangoModelPermissions`) et une permission `IsAdminRole` ; dans les autres services, des classes `BasePermission` qui lisent le claim `role` (`IsPatient`, `IsDoctor`, `IsAdmin`), choisies par action dans `get_permissions()`.
- **401 contre 403 :** 401 = non authentifié (pas de jeton, signature invalide, jeton expiré) ; 403 = authentifié mais rôle non autorisé. Et **404** pour une ressource qui existe mais n'appartient pas à l'appelant : elle est hors de son `get_queryset()`, on ne révèle donc même pas son existence.
- **Mots de passe** hachés par Django (PBKDF2), jamais renvoyés.
- **Interface :** jeton CSRF sur tous les formulaires (`CSRF_TRUSTED_ORIGINS` alimenté par `PUBLIC_ORIGINS`), cookie de session HttpOnly, jetons gardés côté serveur, redirection `next` vérifiée.
- **Secrets** uniquement dans des fichiers `.env` non versionnés ; un `.env.example` par service.
- **RabbitMQ** avec un utilisateur dédié `sehatii`, pas `guest`.
- **Limites assumées** : HTTP sans TLS sur le réseau local de démonstration, Consul sans ACL, tableau de bord Traefik en mode « insecure », pas de révocation des jetons, `ALLOWED_HOSTS = ["*"]` (les services ne sont joignables que via Traefik et Consul sur un réseau privé ; en production on restreindrait).

# 7. Communication asynchrone (RabbitMQ)

| Élément | Choix |
|---|---|
| Bibliothèque | Pika, `BlockingConnection` |
| Exchange | `sehatii.events`, type **topic**, durable |
| Clés de routage | `appointment.booked`, `appointment.cancelled` |
| File | `notifications.appointments`, **durable**, liée avec `appointment.*` |
| Messages | **persistants** (`delivery_mode=2`), JSON, `message_id = event_id`, confirmations d'éditeur (`confirm_delivery()`) |
| Consommateur | `basic_qos(prefetch_count=1)`, `auto_ack=False`, **`basic_ack` manuel** après traitement ; message mal formé : `basic_nack(requeue=False)` ; erreur de base : `basic_nack(requeue=True)` après 2 s |
| Idempotence | contrainte unique (`event_id`, destinataire) et `get_or_create` : un message livré deux fois ne crée rien de plus |
| Lancement | commande de gestion Django `python manage.py consume_events`, qui se reconnecte toutes les 5 s si RabbitMQ est absent |

**Outbox transactionnel.** Publier directement dans la vue poserait deux problèmes : si RabbitMQ est en panne, faut-il refuser le rendez-vous ? Et si le message part mais que la transaction échoue, la notification annonce un rendez-vous qui n'existe pas. L'outbox résout les deux : l'événement est écrit dans la même transaction que le rendez-vous, puis publié après le commit. Si RabbitMQ ne répond pas, l'événement reste en attente et sera publié à la publication suivante ou par `manage.py publish_outbox`. La livraison est donc « au moins une fois », et le consommateur idempotent rend les doublons inoffensifs.

Exemple de message :

```json
{"event_id": "51b133bf-...", "type": "appointment.booked", "occurred_at": "2026-12-12T17:37:48+00:00",
 "appointment": {"id": 3, "start_at": "2026-12-13T09:00:00+01:00", "end_at": "...", "status": "BOOKED"},
 "patient": {"account_id": 7, "name": "Yasmine Belkacem"},
 "doctor": {"id": 2, "account_id": 3, "name": "Sara Khelifi", "specialty": "Pédiatrie", "wilaya": "Boumerdès"},
 "cancelled_by": null}
```

Notification produite : « Rendez-vous confirmé avec Dr Sara Khelifi le dimanche 13 décembre 2026 à 09:00. »

# 8. Découverte de services et reverse proxy (Consul, Traefik)

## 8.1 Consul

- Un serveur Consul (`agent -server -bootstrap-expect=1 -ui`) sur la machine d'infrastructure : interface web sur le port 8500, DNS sur 8600.
- **Enregistrement** : au démarrage, chaque service appelle `PUT /v1/agent/service/register` avec son nom, l'adresse IP de sa machine, son port, un **health check HTTP** sur `/health/` (toutes les 10 s, délai 3 s, désenregistrement après 1 minute en état critique) et les tags Traefik de sa route.
- **Découverte** : `GET /v1/health/service/<nom>?passing=true` renvoie les instances saines. booking l'utilise pour trouver directory (découverte côté client) ; les services l'utilisent pour trouver auth et récupérer la clé publique ; la page `/systeme/` de l'UI l'affiche en direct.
- **Raft et quorum** : avec un seul serveur, il n'y a pas de tolérance aux pannes du registre. Un cluster de 3 serveurs (`-bootstrap-expect=3`) élit un leader par Raft et tolère la perte d'un serveur ; 2f+1 serveurs tolèrent f pannes (objectif optionnel S2).

## 8.2 Traefik

- Traefik v3, point d'entrée `web` sur le port 80, tableau de bord sur 8080.
- **Configuration dynamique** par le fournisseur **Consul Catalog** (`exposedByDefault: false`, rafraîchissement toutes les 5 s) : aucun fichier de routes, aucun redémarrage. Les tags d'un service suffisent :

```
traefik.enable=true
traefik.http.routers.directory.rule=PathPrefix(`/api/directory`)
traefik.http.routers.directory.entrypoints=web
traefik.http.services.directory.loadbalancer.healthcheck.path=/health/
```

- L'UI a la règle ``PathPrefix(`/`)`` avec la priorité la plus basse, pour que toutes les routes `/api/...` passent avant elle.
- **Répartition de charge** : les deux instances de directory s'enregistrent sous le même nom avec les mêmes tags ; Traefik les répartit en round robin. Le test S13 compte les valeurs de `X-Sehatii-Instance` : 5 réponses de chaque instance sur 10 appels.

# 9. Déploiement

Le guide complet est dans `docs/DEPLOYMENT.md` ; il suit les cinq étapes de l'énoncé.

## 9.1 Sur une machine (étape de validation)

`infra/docker-compose.yml` lance Consul, RabbitMQ, Traefik, les cinq services, une deuxième instance de directory et le worker de notification, chacun dans son conteneur, avec un volume par base de données. Chaque image est construite à partir d'un `Dockerfile` (`python:3.13-slim`) et démarre par le même script que sur un portable.

## 9.2 Multi-serveurs

![Déploiement multi-serveurs](../diagrams/deployment.png)

| Machine | Système | Rôle | Ports |
|---|---|---|---|
| L1 | Fedora | Consul, RabbitMQ, Traefik (Docker) | 80, 8080, 8500, 8600/udp, 5672, 15672 |
| L2 | Windows | auth-service | 8001 |
| L3 | Windows | directory-service (instance et réplique) | 8002, 8012 |
| L4 | Windows | booking-service | 8003 |
| L5 | Windows | notification-service (API et worker) | 8004 |
| L6 | Arch Linux | ui-service | 8000 |

Sur les portables, chaque service tourne dans un environnement virtuel Python (pas de Docker nécessaire sous Windows) et sous **waitress**, le même serveur WSGI sous Windows et Linux. La réplique de directory partage la base SQLite de la première instance et tourne donc sur la même machine : deux bases séparées contiendraient des médecins différents (décision WD-21).

**Les cinq étapes de l'énoncé :**

1. **Préparation des serveurs** : même réseau Wi-Fi (partage de connexion d'un téléphone ou routeur personnel, pas le Wi-Fi de l'université qui isole les clients) ; repérage des adresses IP (`ipconfig`, `hostname -I`) ; profil réseau « Privé » et règle de pare-feu pour le port du service sous Windows ; ports ouverts avec `firewall-cmd` sur Fedora ; installation de Python 3.13 et récupération du code ; vérification avec `scripts/netcheck`.
2. **Démarrage du broker et du registre** : `docker compose -f docker-compose.infra.yml up -d` sur L1.
3. **Déploiement des microservices** : sur chaque portable, `setup` puis `run -InfraIp <IP de L1> -MyIp <IP du portable>`. Le script applique les migrations, charge les données initiales, récupère la clé publique, s'enregistre dans Consul et lance waitress. Ordre : auth, directory, booking, notification, ui.
4. **Configuration du reverse proxy** : rien à éditer ; Traefik crée les routes à partir des tags Consul. Vérification dans le tableau de bord (routeurs, deux serveurs pour directory).
5. **Tests de la communication asynchrone** : `seed_demo.py`, puis `smoke_test.py` (S09 et S12 vérifient la chaîne RabbitMQ), puis arrêt du worker, réservation, message visible dans la file, redémarrage, notification reçue.

**Preuve du déploiement** : `scripts/check_deployment.py` interroge Consul et Traefik et affiche, pour chaque instance, son adresse IP, sa santé et l'URL utilisée par Traefik, puis le nombre d'hôtes distincts ; le dossier `docs/deployment-proof/` réunit sa sortie, celle du test de bout en bout, les captures et une photo des portables.

Résultat attendu de `check_deployment.py` : tous les services « passing », `DISTINCT HOSTS: 5` (L2 à L6, L3 portant les deux instances de directory).

# 10. Tests et résultats

## 10.1 Tests unitaires et d'intégration (Django)

Chaque service a ses tests (`python manage.py test`, base SQLite en mémoire, sans réseau ; Consul, directory et RabbitMQ sont simulés avec `unittest.mock`).

| Service | Tests | Ce qui est couvert |
|---|---|---|
| auth | 21 | inscription (201, doublon 400, mot de passe court 400), jeton (claim `role`, RS256, mauvais mot de passe 401, compte inactif 401), rafraîchissement, `me`, clé publique, ViewSet des comptes (admin, patient 403, anonyme 401, `DjangoModelPermissions`), groupes créés par `post_migrate`, premier admin idempotent |
| directory | 21 | 58 wilayas, filtres et pagination de la recherche, médecins inactifs masqués, profil avec disponibilités, création par l'admin (403 pour un médecin, 401 anonyme), `doctors/me`, plages limitées au propriétaire, validation (ordre, alignement, chevauchement), jeton expiré ou falsifié 401 |
| booking | 18 | calcul des créneaux (fenêtres, créneaux passés, créneaux réservés, fuseau Africa/Algiers, créneaux de 20 min), réservation 201 avec ligne d'outbox, 400 hors grille ou passé, **409 sur double réservation par la contrainte**, règles d'annulation, querysets par rôle (404 pour un autre patient), outbox en attente si RabbitMQ est en panne puis publiée, repli de la découverte sur la passerelle, 503 si directory est injoignable |
| notification | 12 | textes français et dates en heure d'Alger, réservation et annulation, **idempotence**, callback du worker (ack, nack sans remise en file, remise en file sur erreur de base), liste personnelle, compteur de non-lues, marquer comme lu |
| ui | 24 | connexion (jetons en session), échec de connexion, `next` sûr, inscription, protection des pages, mauvais rôle, badge, **rafraîchissement sur 401**, déconnexion forcée si le rafraîchissement échoue, réservation envoyée à l'API, 409 affiché, création de médecin en deux appels, désactivation, page système, API en panne → page aimable |
| **Total** | **96** | **tous réussis** |

## 10.2 Test de bout en bout (`scripts/smoke_test.py`)

Exécuté sur la pile Docker complète (Consul, RabbitMQ, Traefik, les cinq services, deux instances de directory), à travers Traefik, après `seed_demo.py` :

| ID | Vérification | Résultat |
|---|---|---|
| S01 | passerelle joignable, page d'accueil servie | PASS |
| S02 | 12 spécialités, 58 wilayas | PASS |
| S03 | inscription, connexion, `/me` rôle PATIENT | PASS |
| S04 | 401 sans jeton, 403 pour un patient sur `/api/auth/accounts/` | PASS |
| S05 | la recherche trouve un médecin de démonstration | PASS |
| S06 | créneaux libres le prochain jour ouvré | PASS |
| S07 | réservation 201, même créneau à nouveau 409 `SLOT_TAKEN` | PASS |
| S08 | **10 réservations simultanées du même créneau : un 201, neuf 409, aucune erreur 5xx** | PASS |
| S09 | notification de réservation via RabbitMQ en moins de 15 s | PASS |
| S10 | le médecin voit le rendez-vous | PASS |
| S11 | un autre patient reçoit 404 | PASS |
| S12 | annulation 200, nouvelle annulation 409, notification d'annulation | PASS |
| S13 | répartition de charge : deux instances de directory répondent (5 + 5) | PASS |
| S14 | le jeton de rafraîchissement donne un nouveau jeton d'accès | PASS |
| S15 | Consul liste les cinq services, tous sains | PASS |

**Résultat : `SMOKE SUMMARY: 15 passed, 0 failed`.** Le test a été exécuté deux fois : dans l'environnement de développement, puis sur le portable Fedora d'un membre du groupe (même résultat, 15/15, le 12 décembre 2026). Les scénarios de résilience du chapitre 5.5 ont aussi été joués sur la pile Docker.

Le même test est rejoué après le déploiement multi-serveurs ; sa sortie est versée dans `docs/deployment-proof/` du dépôt.

# 11. Captures d'écran

![Accueil et recherche](img/ui-01-accueil.png)

![Profil d'un médecin et créneaux libres](img/ui-03-medecin-creneaux.png)

![Confirmation de réservation](img/ui-05-confirmation.png)

![Rendez-vous du patient](img/ui-06-mes-rendez-vous.png)

![Notification reçue par le patient](img/ui-07-notifications-patient.png)

![Agenda du médecin après une annulation avec motif](img/ui-09-annulation-medecin.png)

![Disponibilités hebdomadaires du médecin](img/ui-10-disponibilites.png)

![Administration : médecins et création d'un médecin](img/ui-11-admin-medecins.png)

![Page système : état lu en direct dans Consul](img/ui-14-systeme.png)

![Consul : services enregistrés et sains](img/infra-consul-services.png)

![Traefik : routeurs créés à partir de Consul](img/infra-traefik-routers.png)

![Traefik : deux serveurs pour directory](img/infra-traefik-directory-lb.png)

![RabbitMQ : un message en attente pendant l'arrêt du worker](img/infra-rabbitmq-queue-waiting.png)

# 12. État de réalisation

| Élément | État |
|---|---|
| Cinq microservices, bibliothèque commune, tests (96) | terminé |
| Infrastructure (Consul, RabbitMQ, Traefik), Docker Compose, scripts de démarrage Windows et Linux | terminé |
| Validation sur une machine (pile Docker complète, portable Fedora) : test de bout en bout 15/15, scénarios de résilience | terminé |
| Déploiement multi-serveurs sur les portables du groupe | prévu le 13-14 décembre ; preuve dans `docs/deployment-proof/` |
| Présentation et démonstration | 14 décembre |

Le déploiement sur les portables a lieu après la remise de ce rapport ; sa preuve (sortie de `check_deployment.py` avec les adresses IP de chaque machine, test de bout en bout, captures Consul, Traefik et RabbitMQ, photo) est versée dans le dossier `docs/deployment-proof/` du dépôt et présentée lors de la démonstration du 14 décembre.

# 13. Limites et perspectives

**Limites actuelles**

- **SQLite** : simple et suffisant pour la démonstration, mais une réplique de service sur une autre machine aurait besoin d'une base partagée. C'est pourquoi la réplique de directory tourne sur la même machine que la première instance.
- **Un seul serveur Consul** : le registre n'est pas tolérant aux pannes.
- **HTTP sans TLS**, Consul sans ACL, tableau de bord Traefik non protégé : acceptable sur un réseau local de démonstration, pas en production.
- **Pas de révocation des jetons** : un jeton d'accès reste valide jusqu'à son expiration (30 min).
- Livraison des événements « au moins une fois » : correcte grâce au consommateur idempotent, mais un même événement peut être publié deux fois.

**Perspectives**

- PostgreSQL par service (avec réplication) pour une vraie mise à l'échelle horizontale sur plusieurs machines.
- Cluster Consul à trois serveurs (Raft, tolérance d'une panne) et agents clients sur chaque machine.
- HTTPS sur Traefik (Let's Encrypt), ACL Consul, rotation et liste noire des jetons de rafraîchissement.
- Observabilité : Prometheus et Grafana pour les métriques, ELK pour les journaux centralisés (présents à titre d'exemple dans le schéma de l'énoncé).
- Cache Redis pour l'annuaire, très lu.
- Fonctions de la version complète de Sehatii : rappels par SMS ou e-mail (nouveaux consommateurs des mêmes événements, sans toucher à booking), report de rendez-vous, téléconsultation, tickets de file d'attente.

# 14. Annexe : décisions de conception

| ID | Décision | Raison |
|---|---|---|
| WD-01 | Reconstruire un sous-ensemble de Sehatii en Django, sans le code de la version Spring | Python/Django imposé |
| WD-02 | Cinq services : auth, directory, booking, notification (API + worker), ui | toutes les exigences avec le moins de services |
| WD-03 | UI en templates Django qui appelle les API côté serveur, jetons en session | « application web classique », CSRF géré par Django |
| WD-04 | Une base SQLite par service | database per service, rien à installer |
| WD-05 | Double réservation empêchée par une contrainte unique partielle sur une grille fixe | la base de données est la garantie |
| WD-06 | JWT RS256, clé privée uniquement sur auth, validation locale avec la clé publique | pas de secret partagé |
| WD-07 | Rôles en groupes Django dans auth, en claim `role` ailleurs | groupes et permissions du cours, vérifications sans état |
| WD-08 | Patients inscrits librement, médecins créés par l'admin, premier admin depuis l'environnement | comme dans Sehatii |
| WD-09 | Exchange topic, file durable, messages persistants, ack manuel, prefetch 1 | modèles du cours |
| WD-10 | Outbox transactionnel dans booking | aucun rendez-vous perdu si le broker est en panne |
| WD-11 | Consommateur idempotent | livraison au moins une fois |
| WD-12 | Un serveur Consul, auto-enregistrement avec health check HTTP | registre le plus simple qui fonctionne |
| WD-13 | Découverte côté serveur (Traefik) et côté client (booking → directory) | les deux formes du cours |
| WD-14 | Traefik v3, fournisseur Consul Catalog, routes par tags | routage dynamique sans redémarrage |
| WD-15 | Deux instances de directory, en-tête `X-Sehatii-Instance` | répartition de charge visible |
| WD-16 | waitress partout, whitenoise pour les fichiers statiques de l'UI | même commande sous Windows et Linux |
| WD-17 | Docker Compose sur une machine ; sur les portables, infra en Docker et services en venv | le moins d'installations |
| WD-18 | Fuseau Africa/Algiers, semaine du dimanche au jeudi, créneaux de 30 min par défaut | contexte algérien |
| WD-19 | Versions figées : Python 3.13, Django 6.1.4, DRF 3.18.3, Simple JWT 5.5.1, pika 1.5.1, waitress 3.0.2 ; images Consul 1.20, RabbitMQ 4, Traefik 3.3 | mêmes versions partout |
| WD-20 | Hors périmètre : files d'attente, téléconsultation, report, rappels, paiement, observabilité, HTTPS | minimal mais complet |
| WD-21 | La réplique de directory partage la base de la première instance, sur la même machine | deux bases SQLite divergeraient |
| WD-22 | 400 pour une heure hors grille ou passée ; 409 pour un créneau pris, décidé par la contrainte | une seule règle, au même endroit |
| WD-23 | URL RabbitMQ construite à partir de l'hôte et du mot de passe sur les portables | n'importe quel mot de passe fonctionne |
| WD-24 | Les scripts de démarrage écrivent `.env` une fois et prennent les adresses IP en paramètre | un nouveau réseau ne demande aucune modification de fichier |
| WD-25 | Désactiver un médecin désactive son profil et son compte | état cohérent en une action |
