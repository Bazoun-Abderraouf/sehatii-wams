# Sehatii WAMS : le guide de l'équipe

*English version: [TEAM_GUIDE.en.md](TEAM_GUIDE.en.md).*

Ce guide explique tout le projet depuis le début, pour que n'importe qui dans le groupe puisse le présenter et répondre aux questions du jury. Lisez-le une fois du début à la fin, puis gardez la section 9 (les questions) ouverte le jour J.

---

## 1. Le projet en une minute

Sehatii est une plateforme de prise de rendez-vous médicaux pour l'Algérie. Un patient cherche un médecin privé par spécialité et par wilaya, voit ses créneaux libres et en réserve un. Le médecin publie une disponibilité hebdomadaire et consulte son agenda. Un administrateur gère les médecins. Chacun reçoit une notification quand un rendez-vous est pris ou annulé.

Nous l'avons construit en **cinq microservices Django** :

| Service | Possède | Port |
|---|---|---|
| auth-service | les comptes et les rôles ; émet les JWT | 8001 |
| directory-service | spécialités, wilayas, médecins, disponibilité hebdomadaire | 8002 (et une réplique sur 8012) |
| booking-service | créneaux et rendez-vous | 8003 |
| notification-service | les notifications (une API et un worker RabbitMQ) | 8004 |
| ui-service | l'interface web, en templates Django | 8000 |

**Autour, l'infrastructure :**
- **Traefik** est le point d'entrée unique (reverse proxy et répartiteur de charge), sur le port 80.
- **Consul** est le registre de services, avec health checks, sur le port 8500.
- **RabbitMQ** est le broker de messages, sur le port 5672, avec son interface sur 15672.

**Déploiement :** chaque microservice tourne sur son propre portable. L'infrastructure tourne dans Docker sur un sixième portable.

Les deux points forts du projet :
1. **La double réservation est impossible, et c'est la base de données qui le garantit.**
2. **Le flux asynchrone survit aux pannes :** worker arrêté, broker arrêté, instance arrêtée.

---

## 2. Les cinq services, un par un

Chaque service a la même structure (`services/<nom>_service/`) :
- `manage.py`, un dossier de projet Django (settings, urls, wsgi) et une app ;
- `requirements.txt`, `.env.example`, un `Dockerfile` ;
- `setup.ps1` / `setup.sh` (crée l'environnement virtuel), `run.ps1` / `run.sh` (démarre le service) ;
- les tests dans `<app>/tests.py`.

Le code partagé est dans `libs/sehatii_common/` : Consul, JWT, RabbitMQ, health check, réglages communs.

### 2.1 auth-service (`services/auth_service`, app `accounts`)

**Ce qu'il fait :** l'inscription (patients seulement), la connexion (JWT), « qui suis-je », la gestion des comptes par l'admin, et la clé publique.

**Comment :**
- **Le modèle utilisateur personnalisé** est `Account` (`accounts/models.py`) : `AbstractBaseUser` + `PermissionsMixin`, `USERNAME_FIELD = "email"`, un champ `role` (PATIENT, DOCTOR ou ADMIN), et un manager avec `create_user` / `create_superuser`. À l'enregistrement, un compte est placé dans exactement un groupe Django, celui de son rôle.
- **Les groupes et les permissions** sont créés par un handler `post_migrate` (`accounts/signals.py`). ADMIN a add, change, delete et view sur les comptes ; DOCTOR et PATIENT ont view. Le même handler crée le premier admin à partir de `FIRST_ADMIN_EMAIL` et `FIRST_ADMIN_PASSWORD`, une seule fois.
- **JWT avec Simple JWT**, signé en **RS256** (`auth_service/settings.py`) : accès 30 minutes, refresh 1 jour. Le serializer personnalisé (`SehatiiTokenObtainPairSerializer`) ajoute les claims `role`, `email` et `full_name`.
- **Endpoints** (sous `/api/auth/`) :

  | Endpoint | Ce qu'il fait |
  |---|---|
  | `register/` | crée un patient |
  | `token/` | connexion |
  | `token/refresh/` | un nouveau jeton d'accès à partir du refresh |
  | `me/` | le compte connecté |
  | `public-key/` | la clé publique RS256 |
  | `accounts/` | un ViewSet avec un router, ADMIN seulement |

  Le ViewSet `accounts/` est protégé deux fois : `IsAdminRole` (le claim de rôle) et `DjangoModelPermissions` (les permissions du groupe). DELETE répond 405 exprès : un compte se désactive, il ne se supprime jamais.

### 2.2 directory-service (`services/directory_service`, app `directory`)

**Ce qu'il fait :** les données de référence (12 spécialités et les 58 wilayas, chargées par la migration de données `0002_reference_data.py` à partir de `directory/reference_data.py`), les profils des médecins et leur disponibilité hebdomadaire.

**Comment :**
- **Modèles :**
  - `Specialty` ;
  - `Wilaya` ;
  - `DoctorProfile` : `account_id` est l'id du compte dans auth. C'est un simple nombre, **pas une clé étrangère**, car le compte vit dans un autre service.
  - `WeeklyAvailability` : jour de la semaine, heure de début et de fin.
- **Le serializer valide les plages de disponibilité :** début avant fin, durée multiple de la durée d'un créneau, pas de chevauchement.
- **`DoctorViewSet` :**
  - la recherche publique (`?specialty=`, `?wilaya=`, `?q=` sur le nom ; paginée, médecins actifs seulement) ;
  - le détail avec les disponibilités ;
  - la création et la modification par l'admin ;
  - les `@action` `me` (le profil du médecin connecté) et `by-account/<id>` ;
  - `get_permissions()` donne des règles différentes selon l'action : tout le monde peut lire, seul un admin peut créer.
- **`AvailabilityViewSet` :** un médecin ne gère que ses propres plages (`get_queryset` filtre sur son profil).
- **Authentification :** il vérifie les jetons localement avec la clé publique (`JWTStatelessUserAuthentication`). Il n'appelle jamais auth pour vérifier un jeton.

### 2.3 booking-service (`services/booking_service`, app `booking`)

**Ce qu'il fait :** les créneaux libres, la réservation, la liste des rendez-vous selon le rôle, et l'annulation.

**Comment :**
- **Modèles (`booking/models.py`) :**
  - `Appointment` : l'id et le nom du patient ; l'id du médecin, son id de compte, son nom, sa spécialité et sa wilaya. Ces données sont copiées au moment de la réservation : c'est un **instantané** (snapshot) de données qui appartiennent à directory. Il contient aussi le début, la fin, le statut et le motif d'annulation.
  - **La contrainte** `one_booked_appointment_per_slot` : une **contrainte d'unicité partielle** sur (médecin, début) quand le statut est BOOKED. Deux rendez-vous actifs sur le même créneau sont impossibles, quoi que fasse le code.
  - `OutboxEvent` : les événements en attente de publication.
- **Créneaux libres** (`booking/slots.py`) :
  1. booking demande à directory le profil et les plages du médecin (`booking/directory_client.py`). Il trouve directory **via Consul** (découverte côté client), et passe par la passerelle si Consul ne répond pas ;
  2. il découpe les plages en créneaux, à l'heure d'Alger ;
  3. il retire les créneaux passés et ceux déjà réservés.
- **Réservation** (`AppointmentViewSet.create` dans `booking/views.py`) :
  1. vérifier que le créneau est sur la grille du médecin et dans le futur (sinon 400) ;
  2. dans **une seule transaction**, écrire le rendez-vous **et** l'événement outbox ;
  3. si la contrainte de la base se déclenche, répondre **409 SLOT_TAKEN** ;
  4. après le commit, publier les événements en attente vers RabbitMQ.
- **Listes selon le rôle** (`get_queryset`) : un patient voit ses rendez-vous, un médecin les siens, un admin tous. Le rendez-vous d'un autre utilisateur n'est tout simplement pas dans le queryset, donc c'est un **404**.
- **Annulation** (`@action cancel`) : seulement depuis BOOKED (sinon 409). Un médecin ou un admin doit donner un motif. Un patient ne peut pas annuler un rendez-vous passé. Elle publie `appointment.cancelled`.
- **Réglages SQLite** (`libs/sehatii_common/conf.py`) : un timeout de 20 secondes, des transactions `IMMEDIATE` et le mode WAL. Les écritures concurrentes attendent au lieu d'échouer, et les perdants d'une course reçoivent le 409 propre.

### 2.4 notification-service (`services/notification_service`, app `notifications`)

**Ce qu'il fait :** il transforme les événements de rendez-vous en notifications pour le patient et le médecin, et les sert à l'UI.

**Comment :**
- **Le worker** est une commande de gestion, `python manage.py consume_events` (`notifications/management/commands/consume_events.py`) :
  - `BlockingConnection` ;
  - il déclare l'exchange topic `sehatii.events` et la file durable `notifications.appointments`, liée par `appointment.*` ;
  - `basic_qos(prefetch_count=1)` et `auto_ack=False`.
- **Pour chaque message,** il appelle `handle_event` (`notifications/handlers.py`), qui écrit deux notifications en français, puis envoie **`basic_ack`** :
  - un message mal formé est rejeté (`nack`, sans remise en file) ;
  - une erreur de base de données le remet en file (`nack`, requeue).
  - Si RabbitMQ est injoignable, le worker réessaie toutes les 5 secondes.
- **Idempotence :** chaque notification est unique sur (event_id, destinataire) et créée avec `get_or_create` ; un message livré deux fois ne crée rien de nouveau.
- **API** (`/api/notifications/`) : la liste de l'utilisateur, le nombre de non-lues, marquer une notification comme lue, tout marquer comme lu.
- **Dans `run.ps1` / `run.sh`,** le worker démarre à côté de l'API et s'arrête avec elle.

### 2.5 ui-service (`services/ui_service`, app `portal`)

**Ce qu'il fait :** l'application web classique, en français : recherche, page médecin et créneaux, inscription, connexion, les rendez-vous du patient, l'agenda et les disponibilités du médecin, les notifications, les médecins et rendez-vous de l'admin, et la page système.

**Comment :**
- **Vues et templates Django** (`base.html` avec des blocks et `{% extends %}`), formulaires Django avec `{% csrf_token %}`.
- **Il ne possède aucune donnée métier.** Toutes les données viennent des API, appelées **côté serveur** via Traefik (`portal/api_client.py`, avec `requests` et un timeout de 5 secondes).
- **Après la connexion,** les jetons d'accès et de refresh sont gardés dans la **session Django** ; le navigateur n'a qu'un cookie de session HttpOnly. `api_client` ajoute `Authorization: Bearer` ; sur un 401, il rafraîchit une fois, et si cela échoue, il déconnecte l'utilisateur (« Session expirée »).
- **Le décorateur `role_required`** protège les pages par rôle. Ce n'est que de l'affichage : la sécurité est appliquée par les API.
- **Si une API est en panne,** l'utilisateur voit une page claire (« Service momentanément indisponible »), pas un plantage.
- **La page système** (`/systeme/`, admin) lit Consul en direct : services, instances, santé.

---

## 3. Les flux, étape par étape

### 3.1 Connexion

1. L'utilisateur envoie le formulaire de connexion à ui-service (POST avec le jeton CSRF).
2. L'UI appelle `POST /api/auth/token/` via Traefik.
3. auth vérifie le mot de passe et signe un jeton d'accès et un jeton de refresh avec sa clé **privée**. Le jeton d'accès porte `user_id`, `role`, `email` et `full_name`.
4. L'UI garde les jetons dans la session et redirige.
5. Ensuite, chaque appel d'API porte `Authorization: Bearer <access>`. Chaque service vérifie la signature et l'expiration **localement**, avec la clé publique, qu'il a récupérée auprès d'auth au démarrage via Consul.

### 3.2 Recherche

Le navigateur va sur `http://<L1>/`. Traefik route `/` vers ui-service, et l'UI appelle `/api/directory/doctors/?specialty=...`. Traefik répartit cet appel entre les deux instances de directory ; l'en-tête de réponse `X-Sehatii-Instance` montre laquelle a répondu.

### 3.3 Réservation (partie synchrone)

1. Le patient confirme un créneau. L'UI appelle `POST /api/booking/appointments/` avec `{doctor_id, start_at}`.
2. booking demande à Consul une instance saine de directory, et récupère le médecin et ses plages.
3. booking vérifie que le créneau est sur la grille et dans le futur.
4. Une transaction écrit le rendez-vous et l'événement outbox. Si le créneau est pris, la contrainte d'unicité échoue, et la réponse est 409.
5. La réponse est 201, et l'UI affiche « Rendez-vous confirmé ».

### 3.4 Notification (partie asynchrone)

1. Après le commit, booking publie les événements en attente. Chacun est un message persistant (`delivery_mode=2`) avec confirmations de publication (publisher confirms), envoyé à l'exchange topic avec la clé de routage `appointment.booked`. L'événement est alors marqué comme publié.
2. L'exchange route le message vers la file durable (liaison `appointment.*`).
3. Le worker le reçoit (prefetch 1), crée les deux notifications de façon idempotente, et acquitte.
4. Le badge de l'UI affiche le nombre de non-lues.

### 3.5 Ce qui se passe quand quelque chose tombe

| Ce qui s'arrête | Ce qui se passe |
|---|---|
| **Le worker de notification** | La réservation fonctionne toujours : booking n'appelle pas notification. Les messages attendent dans la file (« Ready » dans l'interface RabbitMQ) et sont consommés au retour du worker |
| **RabbitMQ** | La réservation fonctionne toujours : l'événement reste dans la table outbox. Il est publié à la réservation suivante, ou par `manage.py publish_outbox` |
| **Une instance de directory** | Le health check de Consul la marque critique ; Traefik et booking n'utilisent que les instances saines ; la recherche continue de marcher |
| **auth** | Les utilisateurs déjà connectés continuent jusqu'à l'expiration de leur jeton d'accès : la vérification est locale. Les nouvelles connexions échouent |

---

## 4. Les notions du cours, et où elles sont dans notre code

| Notion | Où |
|---|---|
| Modèles, migrations, migration de données | `models.py` et `migrations/` de chaque app ; les données de référence dans `directory/migrations/0002_reference_data.py` (`RunPython`) |
| `ModelSerializer`, `validate_<champ>`, `validate` | `directory/serializers.py` (plages de disponibilité), `accounts/serializers.py` (email, mot de passe) |
| `ModelViewSet` + `DefaultRouter`, `@action` | `directory/views.py` (`me`, `by-account`), `booking/views.py` (`cancel`), chaque `urls.py` |
| `get_queryset()` selon l'utilisateur | booking (ses rendez-vous), directory (ses disponibilités), notification (ses notifications) |
| `get_permissions()` selon l'action, `BasePermission` personnalisée | `directory/views.py` ; `libs/sehatii_common/jwt_auth.py` (`HasRole`, `IsPatient`, `IsDoctor`, `IsAdmin`) |
| Pagination | `PageNumberPagination`, 10 par page (`settings_base.py`) |
| Modèle utilisateur personnalisé, manager | `accounts/models.py` (`AUTH_USER_MODEL = "accounts.Account"`) |
| Groupes et permissions dans `post_migrate` | `accounts/signals.py`, `accounts/apps.py` |
| Simple JWT (`TokenObtainPairView`, `TokenRefreshView`, claims personnalisés) | `accounts/views.py`, `accounts/serializers.py` |
| 401 ou 403 | 401 : pas de jeton ou jeton invalide ; 403 : mauvais rôle. Test de fumée S04 |
| Templates, `{% extends %}`, blocks, formulaires, CSRF | `ui_service/portal/templates/portal/`, `portal/forms.py` |
| Pika : `BlockingConnection`, exchange, file durable, `delivery_mode=2`, `basic_qos`, `basic_ack` manuel | `libs/sehatii_common/events.py`, `consume_events.py` |
| Consul : enregistrement avec health check, découverte des instances saines | `libs/sehatii_common/consul.py` (`register`, `discover`, `pick`) |
| Traefik : reverse proxy, provider Consul Catalog, routers, `PathPrefix`, répartition de charge | `infra/traefik/traefik.yml`, les tags dans `consul.py` (`traefik_tags`) |
| Une base de données par service | un fichier SQLite par service, sur sa propre machine |
| Découverte côté client ou côté serveur | booking → directory (côté client) ; navigateur et UI → Traefik (côté serveur) |

---

## 5. L'infrastructure

- **Consul** (`hashicorp/consul:1.20`, mode serveur, `-bootstrap-expect=1`, interface sur 8500) :
  - **Enregistrement :** chaque service s'enregistre au démarrage (`manage.py register_consul`) avec `PUT /v1/agent/service/register`. L'enregistrement contient un ID, un nom, l'IP et le port de la machine, les tags Traefik, et un check HTTP sur `/health/` toutes les 10 secondes. Un service qui reste critique pendant une minute est désenregistré.
  - **Découverte :** `GET /v1/health/service/<nom>?passing=true` ne renvoie que les instances saines.
- **Traefik** (`traefik:v3.3`) :
  - **Configuration :** la configuration statique est dans `infra/traefik/traefik.yml`, avec l'entrypoint `web` sur :80, le tableau de bord sur :8080, et le provider `consulCatalog` avec `exposedByDefault: false`.
  - **Routes :** les tags Consul de chaque service créent sa route (`PathPrefix(/api/auth)`, etc. ; l'UI est `/`, avec la priorité la plus basse). Les deux instances de directory partagent un même service Traefik, donc Traefik les répartit en round robin.
- **RabbitMQ** (`rabbitmq:4-management`) :
  - **L'utilisateur :** un utilisateur dédié `sehatii`. L'utilisateur par défaut `guest` ne peut se connecter que depuis localhost, et les services se connectent depuis d'autres portables.
  - **Routage :** exchange `sehatii.events` (topic, durable), file `notifications.appointments` (durable), liaison `appointment.*`.

**Ce qui se passe au démarrage d'un service** (`run.ps1` / `run.sh`, les mêmes étapes partout) :
1. `migrate` ;
2. `bootstrap` (les données initiales du service) ;
3. `fetch_public_key` (tous les services sauf auth) : il trouve auth via Consul et enregistre sa clé publique ;
4. `register_consul` avec l'IP de ce portable ;
5. `waitress-serve` sur 0.0.0.0 et le port du service.

---

## 6. Le lancer

- **Une seule machine (Docker Compose) :** `docker compose -f infra/docker-compose.yml up -d --build` démarre tout, y compris la deuxième instance de directory et le worker (DEPLOYMENT.md, partie A).
- **Multi-serveurs :** [LAPTOP_CARDS.fr.md](LAPTOP_CARDS.fr.md) :
  1. L1 lance `infra/start-infra.ps1` ;
  2. L2 à L6 lancent `setup` puis `run` avec `-InfraIp` et `-MyIp` ;
  3. L1 lance `scripts/run_checks.ps1 -Seed`.
- **Données de démonstration** (`scripts/seed_demo.py`) : 8 médecins (mot de passe `Docteur2026`), 3 patients (`Patient2026`), créés via les API.
- **Preuve** (`scripts/check_deployment.py`) : ce que voient Consul et Traefik, avec l'IP de chaque instance, et le nombre d'hôtes distincts.
- **Réinitialiser un portable :** arrêter le service, supprimer `db.sqlite3*`, `.env` et (auth seulement) `keys\` dans son dossier, puis relancer.

---

## 7. Les tests

- **96 tests Django :** auth 21, directory 21, booking 18, notification 12, ui 24. On les lance avec `python manage.py test` dans chaque service. Les appels externes (Consul, directory, RabbitMQ) sont simulés (mocks).
- **`scripts/smoke_test.py` :** 15 vérifications de bout en bout via Traefik. 15 sur 15 ont passé dans Docker sur Fedora, et avec les vrais scripts Windows sur Windows.

  | Vérification | Ce qu'elle couvre |
  |---|---|
  | S01–S02 | le site et les données de référence |
  | S03 | inscription et connexion |
  | S04 | 401 et 403 |
  | S05–S06 | recherche et créneaux |
  | S07 | réservation, puis 409 sur le même créneau |
  | S08 | 10 réservations en parallèle : 1 × 201, 9 × 409 |
  | S09 | la notification via RabbitMQ |
  | S10–S11 | le médecin la voit ; un autre patient reçoit 404 |
  | S12 | l'annulation et sa notification |
  | S13 | la répartition de charge |
  | S14 | le refresh |
  | S15 | Consul, tout au vert |

- **Résilience,** vérifiée à la main : worker arrêté, RabbitMQ arrêté, réplique arrêtée (section 3.5).

---

## 8. Les limites (à dire avant que le jury ne les dise)

| Limite | Ce qu'on utiliserait en production |
|---|---|
| HTTP sur le réseau local | HTTPS via Traefik (Let's Encrypt) |
| Un seul serveur Consul, sans ACL | 3 ou 5 serveurs, avec des ACL |
| SQLite par service | PostgreSQL par service |
| Les deux instances de directory partagent un fichier SQLite, donc elles tournent sur le même portable | un serveur de base partagé permettrait de placer les répliques n'importe où |
| Pas de révocation des jetons de refresh ; `ALLOWED_HOSTS = ["*"]` sur un réseau privé | la révocation, et des listes d'hôtes strictes |
| Créer un médecin demande deux appels (auth, puis directory) ; si le second échoue, la page admin propose de réessayer | une saga |
| Pas d'e-mail ni de SMS, seulement des notifications dans l'application | un vrai envoi d'e-mails et de SMS |

---

## 9. Questions probables, avec des réponses courtes

**Architecture**
1. *Pourquoi des microservices ici ?* Chaque capacité métier (comptes, annuaire, réservation, notifications, UI) est indépendante : son code, sa base, son déploiement. On peut en faire évoluer ou en redémarrer une sans toucher aux autres, et la démo le montre.
2. *Pourquoi ces cinq frontières ?* Elles suivent le métier : qui vous êtes (auth), qui sont les médecins (directory), quand ils sont libres et ce qui est réservé (booking), qui doit être prévenu (notification), et la présentation (ui).
3. *Que veut dire « une base par service » dans votre projet ?* Chaque service a son propre fichier SQLite sur sa propre machine, sans tables partagées ni clés étrangères entre services. booking garde un instantané du nom du médecin au lieu de faire une jointure avec la base de directory.
4. *Comment les services communiquent-ils ?* De façon synchrone en REST sur HTTP (via Traefik, ou directement après une découverte Consul), et de façon asynchrone par des événements RabbitMQ.
5. *Quel est le rôle de la passerelle (API gateway) ?* Traefik est le point d'entrée unique : il route selon le chemin vers le bon service, répartit la charge et cache les adresses internes.
6. *Votre système est-il stateless ?* Les API le sont : chaque requête porte son JWT et le serveur n'a pas besoin de se souvenir des requêtes précédentes. L'UI garde une session Django pour le navigateur, et les données sont dans la base de chaque service.
7. *Quelle différence avec un monolithe ?* Une seule unité déployable et une seule base, contre des services indépendants. On gagne en indépendance et en résilience ; on paie en appels réseau, en exploitation plus lourde et en transactions entre services plus difficiles.

**Sécurité**
8. *Comment fonctionne l'authentification ?* auth vérifie le mot de passe et émet un JWT signé en RS256. Les autres services le vérifient localement avec la clé publique d'auth.
9. *Pourquoi RS256 plutôt qu'un secret partagé ?* Seul auth peut signer, car lui seul a la clé privée. Les autres ne peuvent que vérifier, donc un service compromis ne peut pas fabriquer de jetons.
10. *Où les rôles sont-ils vérifiés ?* Dans chaque API : une classe de permission personnalisée lit le claim `role`. auth utilise aussi les groupes et les permissions de modèle de Django. L'UI cache des liens, mais ce n'est que de l'affichage.
11. *401 ou 403 ?* 401 : pas de jeton valide (non authentifié). 403 : un jeton valide mais le mauvais rôle (non autorisé).
12. *Un patient peut-il voir le rendez-vous d'un autre ?* Non. Il n'est pas dans son queryset, donc il reçoit 404, ce qui ne révèle même pas que le rendez-vous existe.
13. *Comment l'UI est-elle protégée ?* Formulaires Django avec le jeton CSRF, jetons gardés côté serveur dans la session, et un cookie HttpOnly.
14. *Que se passe-t-il quand le jeton d'accès expire ?* L'UI utilise une fois le jeton de refresh pour en obtenir un nouveau. Si cela échoue, la session se termine.
15. *Et si auth tombe ?* Les utilisateurs connectés continuent jusqu'à l'expiration de leur jeton, car la vérification est locale. Les nouvelles connexions échouent.

**Réservation et données**
16. *Comment empêchez-vous la double réservation ?* Par une contrainte d'unicité partielle dans la base de booking : un seul rendez-vous BOOKED par (médecin, début). La base refuse la deuxième insertion, et on répond 409.
17. *Pourquoi dans la base et pas dans le code ?* Vérifier d'abord dans le code laisse une course entre la vérification et l'insertion. Seule la base voit les deux écritures de façon atomique. Notre test envoie 10 réservations simultanées : une seule réussit.
18. *Comment les créneaux sont-ils calculés ?* À partir des plages hebdomadaires du médecin (venant de directory), découpées selon la durée de créneau du médecin, à l'heure d'Alger, moins les créneaux passés et ceux réservés.
19. *Pourquoi copier le nom du médecin dans le rendez-vous ?* Une base par service : booking ne peut pas faire de jointure avec les tables de directory. L'instantané garde le rendez-vous lisible même si directory est en panne.

**Communication asynchrone**
20. *Qu'est-ce qui est asynchrone dans votre projet ?* Les notifications. booking publie `appointment.booked` ou `appointment.cancelled` sans attendre personne, et le worker les traite quand il peut.
21. *Pourquoi RabbitMQ et pas un appel HTTP direct ?* Le couplage faible : booking ne connaît pas notification et ne l'attend pas. Si notification est en panne, les messages attendent dans la file.
22. *Quel type d'exchange, et pourquoi ?* Topic, avec les clés de routage `appointment.booked` et `appointment.cancelled` et une liaison `appointment.*`. Un autre service pourrait plus tard s'abonner à une partie seulement des événements.
23. *Comment les messages survivent-ils au redémarrage du broker ?* Exchange durable, file durable, messages persistants (`delivery_mode=2`), et confirmations de publication.
24. *Pourquoi l'acquittement manuel ?* Le message n'est retiré qu'une fois les notifications enregistrées. Si le worker plante entre les deux, RabbitMQ le relivre.
25. *Et si un message est livré deux fois ?* Le consommateur est idempotent : les notifications sont uniques sur (event_id, destinataire), donc la deuxième livraison ne crée rien.
26. *Qu'est-ce que l'outbox ?* L'événement est écrit dans la même transaction que le rendez-vous, puis publié après le commit. Si RabbitMQ est en panne, la réservation réussit quand même et l'événement est publié plus tard : aucun événement n'est perdu.
27. *Que fait `prefetch_count=1` ?* Le worker reçoit un message à la fois. Avec plusieurs workers, le travail est partagé équitablement.

**Découverte et proxy**
28. *Que fait Consul ?* C'est le registre de services. Chaque instance y enregistre son adresse, son port et son health check, et les autres lui demandent les instances saines.
29. *Qu'est-ce qu'un health check ?* Consul appelle `/health/` sur chaque instance toutes les 10 secondes. Une instance en échec est marquée critique et n'est plus renvoyée.
30. *Découverte côté client ou côté serveur ?* Les deux. Côté serveur : Traefik lit Consul et route. Côté client : booking demande à Consul une instance de directory et l'appelle directement.
31. *Comment Traefik connaît-il les routes ?* Grâce au provider Consul Catalog : les routes viennent des tags que chaque service met dans son propre enregistrement. On ne modifie rien dans Traefik, et rien ne redémarre.
32. *Comment fonctionne la répartition de charge ?* Deux instances de directory sont enregistrées sous le même nom. Traefik alterne entre elles (round robin), et l'en-tête d'instance le prouve.
33. *Combien de serveurs Consul en production ?* Un nombre impair, pour le quorum Raft. 3 serveurs tolèrent 1 panne, 5 en tolèrent 2 : 2f+1 serveurs pour f pannes. Nous en utilisons un, et c'est une limite assumée.
34. *Traefik ou Nginx ?* Traefik se configure dynamiquement à partir d'un provider (ici Consul), alors que Nginx utilise des fichiers de configuration statiques.

**Déploiement et tests**
35. *Comment prouvez-vous le déploiement multi-serveurs ?* `check_deployment.py` liste chaque instance avec son IP selon Consul et Traefik (5 hôtes distincts), plus des captures d'écran et une photo, dans `docs/deployment-proof/`.
36. *Comment un service sur un autre portable est-il enregistré avec la bonne adresse ?* `run.ps1 -MyIp` annonce l'IP du portable. Consul la vérifie, et Traefik route vers elle.
37. *Comment avez-vous testé ?* 96 tests Django par service, plus un test de bout en bout de 15 vérifications via Traefik, lancé sous Linux et sous Windows, et des scénarios de résilience manuels.
38. *Comment passeriez-vous à l'échelle ?* Horizontalement : on démarre une autre instance sur une autre machine. Elle s'enregistre, et Traefik lui envoie du trafic automatiquement. directory aurait d'abord besoin d'un serveur de base partagé à la place de SQLite.
39. *Qu'ajouteriez-vous ensuite ?* HTTPS, un cluster Consul avec des ACL, PostgreSQL par service, de la supervision (Prometheus, Grafana) et des logs centralisés.
40. *Quelle a été la partie la plus difficile ?* Rendre le multi-machines reproductible : pare-feu, IP annoncées, origines CSRF, et l'utilisateur RabbitMQ. Les scripts et les fiches par portable sont nés de là.

---

## 10. Phrases clés pour l'oral

- « Chaque service possède sa propre base de données ; aucun service ne lit la base d'un autre. »
- « La garantie contre la double réservation est dans la base de données : une contrainte d'unicité partielle. »
- « La réservation est synchrone ; la notification est asynchrone, via RabbitMQ. »
- « Le message est acquitté manuellement, après traitement ; le consommateur est idempotent. »
- « Consul est le registre ; chaque service s'y enregistre avec un health check. »
- « Traefik est le point d'entrée unique ; il lit ses routes dans Consul, sans redémarrage. »
- « auth signe les jetons avec sa clé privée RS256 ; les autres services les vérifient localement. »
- « 401 : non authentifié ; 403 : authentifié mais non autorisé. »
- « Découverte côté serveur avec Traefik, découverte côté client entre booking et directory. »
