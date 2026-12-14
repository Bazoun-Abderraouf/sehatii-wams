# Démonstration en direct : le déroulé complet (environ 14 minutes)

*English version: [DEMO_SCRIPT.en.md](DEMO_SCRIPT.en.md).*

Ce document est tout ce qu'il faut pour présenter : la préparation, les slides, chaque étape de la démo (où cliquer, quoi montrer, quoi dire) et quoi faire si quelque chose coince.

## Les trois modes

| | **Mode A : six portables** (le vrai déploiement) | **Mode C : deux PC** ([TWO_PC_SETUP.fr.md](TWO_PC_SETUP.fr.md)) | **Mode B : un seul portable** (repli, ou répétition) |
|---|---|---|---|
| Lancement | [LAPTOP_CARDS.fr.md](LAPTOP_CARDS.fr.md) : L1 lance `infra\start-infra.ps1`, L2 à L6 lancent `run.ps1` | PC1 : `infra\start-infra.ps1`, puis `scripts\start-services.ps1 -Services auth,ui` ; PC2 : `scripts\start-services.ps1 -Services directory,directory2,booking,notification` | `docker compose -f infra\docker-compose.yml up -d` sur le portable du présentateur |
| Adresse du site | `http://<IP-L1>/` | `http://<IP-PC1>/` | `http://localhost/` |
| Arrêter le worker (étape 9) | L5 appuie sur **Ctrl+C** | PC2 : **Ctrl+C** dans la fenêtre « Sehatii notification :8004 » | `docker compose -f infra\docker-compose.yml stop notification-worker` |
| Le relancer | L5 relance la même commande `run.ps1` | PC2 : `scripts\start-services.ps1 -InfraIp <IP-PC1> -Services notification` | `docker compose -f infra\docker-compose.yml start notification-worker` |
| Arrêter la réplique (étape 10) | L3 appuie sur **Ctrl+C dans sa deuxième fenêtre** | PC2 : **Ctrl+C** dans la fenêtre « Sehatii directory2 :8012 » | `docker compose -f infra\docker-compose.yml stop directory2` |
| La relancer | L3 relance `run.ps1 ... -Port 8012` | PC2 : `scripts\start-services.ps1 -InfraIp <IP-PC1> -Services directory2` | `docker compose -f infra\docker-compose.yml start directory2` |
| Vérification finale (étape 12) | `run_checks.ps1 -InfraIp <IP-L1>` → `DISTINCT HOSTS: 5` | `run_checks.ps1 -InfraIp <IP-PC1>` → `DISTINCT HOSTS: 2` | `run_checks.ps1 -InfraIp 127.0.0.1` → les adresses sont des noms de conteneurs : ne pas commenter `DISTINCT HOSTS` |

Dans tout le document, **SITE** veut dire `http://<IP-L1>` en mode A, `http://<IP-PC1>` en mode C et `http://localhost` en mode B. Toujours ouvrir le site avec exactement cette adresse : la protection CSRF la vérifie, une autre adresse donne une erreur 403 sur les formulaires.

En mode B, dites-le honnêtement au jury : « Nous montrons le mode une seule machine : chaque service est un conteneur séparé, avec sa propre base, enregistré dans Consul et routé par Traefik. Le déploiement multi-serveurs utilise les mêmes services, lancés sur des portables séparés ; la preuve est dans `docs/deployment-proof/`. »

## Les rôles

- **Le présentateur** parle et pilote le navigateur du portable projeté (L1 en mode A, PC1 en mode C).
- **En mode C, l'opérateur de PC2** fait les étapes 9 et 10 sur PC2, quand le présentateur l'appelle.
- **Les opérateurs de L3 et L5** (mode A) agissent seulement quand le présentateur les appelle par leur nom. Les autres opérateurs lèvent la main quand leur service est cité à l'étape 2.
- **Une personne chronomètre** pendant la répétition.

## Préparation (avant l'arrivée du jury)

1. **Tout tourne.**
   - Mode A : les six portables sont sur le même point d'accès, les services sont lancés dans l'ordre des fiches, et `run_checks.ps1 -InfraIp <IP-L1> -Seed` a affiché `15 passed, 0 failed`, `ALL PASSING: yes` et `DISTINCT HOSTS: 5`.
   - Mode C : les deux PC sont sur le même point d'accès, les services sont lancés comme dans [TWO_PC_SETUP.fr.md](TWO_PC_SETUP.fr.md), et `run_checks.ps1 -InfraIp <IP-PC1> -Seed` a affiché `15 passed, 0 failed`, `ALL PASSING: yes` et `DISTINCT HOSTS: 2`.
   - Mode B : `docker compose -f infra\docker-compose.yml ps` montre 10 conteneurs `Up`, et `run_checks.ps1 -InfraIp 127.0.0.1` a affiché `15 passed, 0 failed`. Ajouter `-Seed` seulement si les volumes ont été effacés.
2. **Les onglets, dans cet ordre, dans le navigateur projeté :**
   1. le site : `SITE/` ;
   2. Consul : `SITE:8500/ui/dc1/services` ;
   3. Traefik : `SITE:8080/dashboard/` ;
   4. RabbitMQ : `SITE:15672/`, connecté en `sehatii` (mot de passe de la feuille), **déjà ouvert sur la page de la file** : onglet *Queues and Streams*, puis clic sur `notifications.appointments`.
3. **Une fenêtre privée** (Ctrl+Maj+N) sur `SITE/`, pour le deuxième patient. Ne pas encore s'y connecter.
4. **Les slides** ouvertes en plein écran, sur la slide 1 : `docs/presentation/presentation_fr.pptx` (modes A et B) ou `presentation_2pc_fr.pptx` (mode C), ou leur PDF.
5. **Une fenêtre PowerShell** ouverte dans le dossier du dépôt, pour les commandes des étapes 9, 10 et 12.
6. **Les comptes** (la feuille) :
   - patient 1 : `patient1@sehatii.demo` / `Patient2026` ;
   - patient 2 : `patient2@sehatii.demo` / `Patient2026` ;
   - médecin : `dr.amine.benali@sehatii.demo` / `Docteur2026` ;
   - administrateur : l'e-mail et le mot de passe de la feuille.
7. **La date de la démo :** le prochain jour ouvrable (dimanche à jeudi), **pas aujourd'hui**, pour qu'aucun créneau ne soit déjà passé. La garder pendant toute la démo.
8. **Après une répétition :** `patient1` a déjà des rendez-vous à certaines heures. Pendant la vraie démo, choisir **d'autres heures** que pendant la répétition (ou annuler les anciens rendez-vous depuis *Mes rendez-vous*).

## Le minutage

| Temps | Quoi |
|---|---|
| 0:00 à 2:30 | Slides 1 à 5 |
| 2:30 | Aller à la slide 12 (taper `12` puis Entrée), passer au navigateur |
| 2:30 à 12:30 | Étapes 2 à 12 de la démo |
| 12:30 à 13:30 | Slides 13 et 14, puis les questions |

Les slides 6 à 11 ne sont pas présentées une par une : la démo montre chacun de ces points en direct. Elles servent pendant les questions : taper leur numéro puis Entrée. **Si le temps manque,** sauter d'abord l'étape 11 (administrateur), puis l'étape 8 (annulation par le médecin).

---

## Partie 1 : les slides (2 minutes 30)

**Slide 1, titre.** « Bonjour. Nous sommes le groupe ING4 GL ; notre projet s'appelle Sehatii. » Citer les membres.

**Slide 2, contexte.** « En Algérie, prendre rendez-vous chez un médecin privé passe surtout par le téléphone ou la file d'attente. Le patient ne sait pas quels créneaux sont libres. Sehatii permet de trouver un médecin par spécialité et par wilaya, de voir ses créneaux libres et de réserver en ligne. »

**Slide 3, ce que fait l'application.** « Trois profils : le patient cherche et réserve ; le médecin gère son agenda et ses disponibilités ; l'administrateur gère les médecins et voit l'état du système. »

**Slide 4, architecture.** « Nous l'avons découpé en cinq microservices Django. Devant eux, Traefik, le point d'entrée unique. Consul est le registre de services. RabbitMQ transporte les événements. Les services communiquent en REST et, pour les notifications, de façon asynchrone. »

**Slide 5, les services.** « Chaque service possède sa propre base de données : auth pour les comptes et les jetons, directory pour les médecins et leurs horaires, booking pour les rendez-vous, notification pour les notifications, et l'interface web, qui n'a aucune donnée métier. Aucun service ne lit la base d'un autre. »

Puis : « Passons à la démonstration. » Taper `12`, Entrée, et passer au navigateur.

---

## Partie 2 : la démonstration

### Étape 2 : Consul, le registre (1 minute)

- **Où :** onglet Consul, page *Services*.
- **Montrer :** six services, tous avec une coche verte : `auth`, `booking`, `consul`, `directory`, `notification`, `ui`. Cliquer sur **`directory`** : **deux instances**, avec leur adresse (en mode A, l'IP du portable L3 ; en mode C, celle de PC2 ; ports 8002 et 8012). Revenir en arrière.
- **Dire :** « Chaque service s'est enregistré dans Consul au démarrage, avec l'adresse de sa machine et un health check : Consul appelle `/health/` toutes les dix secondes. Une instance qui ne répond plus est retirée. » En mode A : « Chaque service tourne sur son propre portable » ; chaque opérateur lève la main quand son service est cité. En mode C : « Les services sont répartis sur deux machines : auth et l'interface sur celle-ci, les services métier sur l'autre » (montrer l'IP de PC2 dans `directory`).

### Étape 3 : Traefik, le point d'entrée (1 minute)

- **Où :** onglet Traefik.
- **Faire :** cliquer sur **HTTP** en haut, puis *Routers*.
- **Montrer :** les routes `PathPrefix(/api/auth)`, `/api/directory`, `/api/booking`, `/api/notifications`, et `/` pour l'interface. Puis *Services*, cliquer sur **`directory@consulcatalog`** : **deux serveurs**.
- **Dire :** « Traefik est le point d'entrée unique. Il lit ses routes dans Consul : chaque service y déclare sa route avec des tags, on ne touche à aucun fichier de configuration, rien ne redémarre. Il répartit la charge entre les deux instances de directory, en round robin. »

### Étape 4 : le site, recherche et créneaux (1 minute)

- **Où :** onglet du site, page d'accueil (*Trouver un médecin*).
- **Faire :** choisir la spécialité **Cardiologie** et la wilaya **Alger**, puis **Rechercher**. Cliquer sur la carte **Dr Amine Benali**. Dans le champ de date, choisir **la date de la démo**, puis **Voir**.
- **Montrer :** les horaires de la semaine, puis la liste des créneaux libres du jour.
- **Dire :** « L'interface est une application Django classique, avec des templates. Elle n'a pas de base de données métier : elle appelle les API à travers Traefik. Les créneaux sont calculés par booking, à partir des horaires publiés par le médecin dans directory, moins les créneaux déjà pris. »

### Étape 5 : la réservation et la notification (1 minute)

- **Faire :** cliquer sur **Connexion** en haut, se connecter en `patient1`. Revenir sur Dr Amine Benali, la date de la démo, cliquer sur un créneau (par exemple **10:00**). Sur la page *Confirmer le rendez-vous*, cliquer **Confirmer**.
- **Montrer :** le message vert « Rendez-vous confirmé. Vous recevrez une notification. » Quelques secondes après, dans le menu, **Notifications** porte un badge **1**. Cliquer dessus : « Rendez-vous confirmé avec Dr Amine Benali le … à 10:00. »
- **Dire :** « La réservation est synchrone : booking vérifie le créneau et l'enregistre. La notification est asynchrone : booking publie un événement dans RabbitMQ, et le worker de notification-service le consomme et crée la notification. Booking n'attend pas notification. »

### Étape 6 : RabbitMQ (30 secondes)

- **Où :** onglet RabbitMQ, déjà sur la page de la file `notifications.appointments`.
- **Montrer :**
  - en haut : **Ready 0**, **Unacked 0** (rien n'attend, tout a été traité) ;
  - plus bas, la section **Consumers** : **un** consommateur, avec *Prefetch count* **1** et *Ack required* coché ;
  - puis l'onglet **Exchanges**, cliquer sur **`sehatii.events`** : *Type* **topic** ; en bas, *Bindings* : vers `notifications.appointments` avec la clé **`appointment.*`**. Revenir sur la page de la file (onglet *Queues and Streams*, clic sur `notifications.appointments`) et **y rester** pour l'étape 9.
- **Dire :** « booking publie dans un exchange de type topic, avec la clé `appointment.booked` ou `appointment.cancelled`. La file est durable, les messages sont persistants, et le worker prend un message à la fois et l'acquitte manuellement, après avoir enregistré les notifications. S'il plante avant, RabbitMQ relivre le message, et comme le consommateur est idempotent, il n'y a pas de doublon. »

### Étape 7 : la double réservation (1 minute)

- **Faire :**
  1. Dans la **fenêtre privée** : **Connexion** en `patient2`.
  2. Dans **les deux fenêtres** : ouvrir Dr Amine Benali, la date de la démo, et cliquer sur **le même créneau libre** (par exemple **11:00**), jusqu'à la page *Confirmer le rendez-vous*. Ne pas encore confirmer.
  3. Dans la fenêtre normale (`patient1`) : **Confirmer**. Succès.
  4. Dans la fenêtre privée (`patient2`) : **Confirmer**.
- **Montrer :** dans la fenêtre privée, le message rouge « Ce créneau vient d'être réservé. Choisissez-en un autre. »
- **Dire :** « Les deux patients voyaient le créneau libre au même moment. La garantie est dans la base de données de booking : une contrainte d'unicité sur le médecin et l'heure de début, pour les rendez-vous actifs. Le deuxième reçoit un 409. Notre test lance dix réservations simultanées du même créneau : une seule réussit, les neuf autres reçoivent 409. » Fermer la fenêtre privée.

### Étape 8 : le médecin annule (1 minute)

- **Faire :** dans la fenêtre normale, **Déconnexion**, puis **Connexion** en médecin (`dr.amine.benali@sehatii.demo`). Menu **Agenda**, choisir la date de la démo, **Aller**.
- **Montrer :** les rendez-vous du jour (10:00 et 11:00 de `patient1`). Sur celui de **10:00**, taper un motif (par exemple « Imprévu ») dans *Motif (obligatoire)*, puis **Annuler**.
- **Puis :** **Déconnexion**, **Connexion** en `patient1`, menu **Notifications** : « Rendez-vous du … à 10:00 annulé par le médecin. Motif : Imprévu »
- **Dire :** « Les rôles viennent du jeton JWT, signé en RS256 par auth. Chaque service vérifie le jeton lui-même, avec la clé publique d'auth. Un médecin ne voit que son agenda ; un patient qui appelle une API de médecin reçoit 403 ; un patient qui demande le rendez-vous d'un autre reçoit 404. L'annulation passe elle aussi par RabbitMQ. »

### Étape 9 : le worker tombe, rien n'est perdu (1 minute 30)

- **Avant :** onglet RabbitMQ sur la page de la file `notifications.appointments`. Rester connecté en `patient1` sur le site.
- **Faire :**
  1. Mode A : « L5, arrête ton service » (L5 : Ctrl+C). Mode C : « PC2, arrête notification » (Ctrl+C dans la fenêtre « Sehatii notification :8004 »). Mode B : `docker compose -f infra\docker-compose.yml stop notification-worker`.
  2. RabbitMQ : la section *Consumers* est vide (**0 consommateur**).
  3. Sur le site, en `patient1` : réserver un autre créneau (par exemple **14:00**). **La réservation réussit.**
  4. RabbitMQ : **Ready passe à 1** (la page se met à jour toutes les 5 secondes ; F5 si besoin).
  5. Mode A : « L5, relance » (L5 relance la même commande). Mode C : « PC2, relance » (`powershell -ExecutionPolicy Bypass -File .\scripts\start-services.ps1 -InfraIp <IP-PC1> -Services notification`, dans le dossier du dépôt sur PC2). Mode B : `docker compose -f infra\docker-compose.yml start notification-worker`.
  6. RabbitMQ : le consommateur revient, **Ready repasse à 0**. Sur le site, le badge **Notifications** augmente : la confirmation de 14:00 est là.
- **Dire :** pendant que Ready est à 1 : « Le service de notification est arrêté, et pourtant la réservation a marché : booking n'attend pas notification, c'est le couplage faible. Le message attend ici, en sécurité, dans une file durable. » Après la relance : « Le worker est revenu et l'a consommé. Rien n'est perdu. Et si RabbitMQ lui-même était arrêté, booking garde l'événement dans une table outbox, dans la même transaction que le rendez-vous, et le publie plus tard. »

### Étape 10 : une instance de directory tombe (1 minute)

- **Avant :** onglet Consul, page *Services*, cliquer sur `directory`.
- **Faire :**
  1. Mode A : « L3, arrête la réplique » (L3 : Ctrl+C **dans la deuxième fenêtre**, celle du port 8012). Mode C : « PC2, arrête la réplique » (Ctrl+C dans la fenêtre « Sehatii directory2 :8012 »). Mode B : `docker compose -f infra\docker-compose.yml stop directory2`.
  2. Attendre 10 à 20 secondes : dans Consul, une instance de directory passe **au rouge**.
  3. Sur le site : *Trouver un médecin*, faire une recherche. **Ça marche toujours.**
  4. Mode A : « L3, relance » (`run.ps1 ... -Port 8012`). Mode C : « PC2, relance » (`start-services.ps1 -InfraIp <IP-PC1> -Services directory2`). Mode B : `docker compose -f infra\docker-compose.yml start directory2`. L'instance repasse au vert.
- **Dire :** « Le health check de Consul a marqué l'instance comme critique. Traefik et booking n'utilisent que les instances saines, donc le trafic va sur l'autre. C'est la résilience par la redondance, sans rien reconfigurer. »

### Étape 11 : l'administrateur (45 secondes, à sauter si le temps manque)

- **Faire :** **Déconnexion**, puis **Connexion** avec le compte administrateur (la feuille). Menu **Système**.
- **Montrer :** l'état du système en direct : chaque service, chaque instance, son adresse et sa santé, lus dans Consul ; RabbitMQ qui répond. Puis le menu **Médecins** : la liste, avec la création d'un médecin et la désactivation.
- **Dire :** « La page d'administration lit le registre Consul en direct. L'administrateur crée les comptes des médecins ; un patient ne peut créer qu'un compte patient. »

### Étape 12 : toutes les vérifications en direct (1 minute)

- **Où :** la fenêtre PowerShell, au projecteur.
- **Faire :**
  - Mode A : `powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp <IP-L1>`
  - Mode C : `powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp <IP-PC1>`
  - Mode B : `powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp 127.0.0.1`
- **Dire pendant qu'il tourne (environ 30 secondes, il affiche tout à la fin) :** « Ce script rejoue tout ce qu'on vient de voir, à travers Traefik : inscription, connexion, 401 et 403, recherche, créneaux, réservation, dix réservations simultanées, notification par RabbitMQ, annulation, répartition de charge, et l'état de Consul. »
- **Montrer :** `SMOKE SUMMARY: 15 passed, 0 failed`, puis `ALL PASSING: yes`. Mode A : le tableau des instances, chacune avec l'IP de son portable, et `DISTINCT HOSTS: 5` : « cinq machines distinctes ». Mode C : les IP des deux PC, et `DISTINCT HOSTS: 2` : « deux machines distinctes ».

---

## Partie 3 : la conclusion (1 minute)

Revenir aux slides : taper `13`, Entrée.

**Slide 13, limites et perspectives.** « Nos limites, assumées : HTTP sur le réseau local, un seul serveur Consul, SQLite par service. En production : HTTPS avec Traefik, un cluster de trois serveurs Consul pour le quorum Raft, PostgreSQL par service, et de la supervision avec Prometheus et Grafana. »

**Slide 14.** « Merci. Nous sommes prêts pour vos questions. »

Pour les questions : [TEAM_GUIDE.fr.md](TEAM_GUIDE.fr.md), section 9. Pour illustrer une réponse, aller sur la slide qui correspond : 6 sécurité, 7 réservation, 8 RabbitMQ, 9 Consul et Traefik, 10 déploiement, 11 tests.

---

## Si quelque chose coince

| Problème | Que faire |
|---|---|
| Un service est rouge dans Consul | Mode A : l'opérateur regarde sa fenêtre ; si elle est fermée, il relance la même commande. Mode C : relancer `start-services.ps1` sur le bon PC avec ce service. Mode B : `docker compose -f infra\docker-compose.yml start <service>`. Continuer les autres étapes pendant ce temps |
| La notification n'apparaît pas | Montrer la file RabbitMQ (le message y est, *Ready* 1) ; vérifier que le worker tourne ; recharger la page des notifications |
| Le site affiche « Service momentanément indisponible » | C'est la page d'erreur prévue par l'interface : le dire, et montrer dans Consul quel service est rouge |
| Un formulaire donne 403 | Le site n'a pas été ouvert avec exactement l'adresse SITE : le rouvrir avec elle |
| Aucun créneau libre | La date choisie est aujourd'hui ou un vendredi ou samedi : prendre le prochain jour de dimanche à jeudi |
| « Ce créneau vient d'être réservé » à l'étape 5 | Le créneau a été pris pendant la répétition : en choisir un autre |
| Le réseau tombe complètement (mode A ou C) | Passer en mode B sur L1 (ou PC1) : `docker compose -f infra\docker-compose.infra.yml down`, puis `docker compose -f infra\docker-compose.yml up -d`, attendre une minute, et reprendre la démo à l'étape 2 en le disant honnêtement |

## Après la démo

- Mode A : chaque opérateur appuie sur Ctrl+C ; sur L1, `docker compose -f infra\docker-compose.infra.yml down`.
- Mode C : Ctrl+C dans chaque fenêtre de service, sur les deux PC ; sur PC1, `docker compose -f infra\docker-compose.infra.yml down`.
- Mode B : `docker compose -f infra\docker-compose.yml down`.

Les données restent sur chaque machine (ou dans les volumes Docker) ; rien n'est perdu.
