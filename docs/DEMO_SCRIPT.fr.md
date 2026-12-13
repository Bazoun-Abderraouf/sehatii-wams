# Script de la démonstration en direct (environ 12 minutes)

*English version: [DEMO_SCRIPT.en.md](DEMO_SCRIPT.en.md).*

La démo tourne sur le vrai déploiement multi-serveurs : six portables, un service chacun (voir [LAPTOP_CARDS.fr.md](LAPTOP_CARDS.fr.md)). Le **présentateur** pilote un navigateur sur le portable projeté. **L1** (infrastructure) et les **opérateurs de L3 et L5** agissent quand le présentateur les appelle.

## Avant l'arrivée du jury (check-list)

- Les six portables sont sur le point d'accès. Sur L1, `run_checks.ps1 -Seed` a affiché `15 passed, 0 failed` et `DISTINCT HOSTS: 5`.
- **Le smoke test crée un patient de test et quelques rendez-vous.** Ce n'est pas gênant, mais relancez le seed **après** toute répétition, pour que les médecins existent.
- **Onglets ouverts sur le portable projeté :**
  1. `http://<IP-L1>/` (le site) ;
  2. Consul `http://<IP-L1>:8500/ui/dc1/services` ;
  3. Traefik `http://<IP-L1>:8080/dashboard/` ;
  4. RabbitMQ `http://<IP-L1>:15672/#/queues` (connecté en `sehatii`) ;
  5. une **fenêtre privée** sur `http://<IP-L1>/` (le deuxième patient).
- **Comptes :**
  - patient `patient1@sehatii.demo` / `Patient2026` ;
  - deuxième patient `patient2@sehatii.demo` / `Patient2026` ;
  - médecin `dr.amine.benali@sehatii.demo` / `Docteur2026` ;
  - l'administrateur, celui de la feuille.
- **Choisir la date de réservation la veille :** un jour ouvrable (dimanche à jeudi), pas aujourd'hui, pour qu'aucun créneau ne soit passé. Utiliser la même date pendant toute la démo.

## Comment les slides s'insèrent (environ 14 minutes au total)

Les slides sont dans `docs/presentation/` (`presentation_fr.pptx` / `.pdf`, anglais : `presentation_en`). La démo est la présentation ; les slides l'encadrent.

| Quand | Slides | Quoi |
|---|---|---|
| 0:00 à 2:30 | 1 à 5 | Titre et équipe, le problème, ce que fait l'application, l'architecture, les cinq services. Cela remplace l'étape 1 du déroulé |
| 2:30 à 12:30 | aller à la 12 | Dans PowerPoint, taper `12` puis Entrée. Puis dérouler les étapes 2 à 12, chacune environ 1 minute 30 plus tard que l'heure du tableau |
| 12:30 à 13:30 | 13, 14 | Les limites et perspectives, puis « Questions ? » |

Les slides 6 à 11 (sécurité, réservation, flux asynchrone, découverte, déploiement, tests) ne sont pas présentées une par une : la démo montre chacun de ces points en direct. Gardez-les pour les questions : quand le jury pose une question sur l'un d'eux, tapez son numéro puis Entrée. Si le temps manque, sautez d'abord l'étape 11 (les pages admin), puis l'étape 8 (l'annulation).

## Le déroulé

| # | Temps | Qui | Ce qu'on fait et montre | Ce qu'on dit |
|---|---|---|---|---|
| 1 | 0:00 | Présentateur | Le schéma d'architecture (rapport, chapitre 2, ou `docs/diagrams/architecture.png`) | « Sehatii permet aux patients en Algérie de trouver un médecin et de prendre rendez-vous. Nous l'avons découpé en cinq services Django : auth, directory, booking, notification et l'interface web. Chacun possède sa propre base de données, et ils communiquent par REST et par RabbitMQ, derrière Traefik, avec Consul comme registre. » |
| 2 | 1:00 | Présentateur, opérateurs | Onglet Consul, Services : cinq services, tous verts, chacun avec **l'IP de son portable** ; `directory` montre 2 instances | « Chaque service tourne sur son propre portable. Chacun s'est enregistré dans Consul au démarrage, avec un health check sur `/health/`. » Chaque opérateur lève la main quand son service est cité. |
| 3 | 2:00 | Présentateur | Onglet Traefik, HTTP Routers (`/api/auth`, `/api/directory`, ...), puis HTTP Services, `directory@consulcatalog` : deux serveurs | « Traefik est le point d'entrée unique. Il lit ses routes dans Consul, sans fichier de configuration à modifier, et répartit la charge entre les deux instances de directory en round robin. » |
| 4 | 3:00 | Présentateur | Le site : recherche par spécialité et wilaya, ouvrir un médecin, choisir la date, montrer les créneaux libres | « L'interface est une application Django classique. Elle appelle les API à travers Traefik ; elle ne touche jamais la base d'un autre service. » |
| 5 | 4:00 | Présentateur | Se connecter en `patient1`, choisir un créneau, **Confirmer le rendez-vous**, puis le badge de notification apparaît | « La réservation est synchrone. La notification de confirmation est asynchrone : booking-service publie un événement dans RabbitMQ, et le worker de notification-service le consomme. » |
| 6 | 5:00 | Présentateur | Onglet RabbitMQ : l'exchange `sehatii.events` (topic) et la file `notifications.appointments` (durable, 0 en attente) | « Un exchange de type topic, une file durable, des messages persistants, et un acquittement manuel après traitement. » |
| 7 | 5:30 | Présentateur | **Double réservation :** dans la fenêtre privée, se connecter en `patient2`, ouvrir le **même médecin, la même date**, et tenter **le même créneau** (ouvrir sa page de confirmation dans les deux fenêtres d'abord, puis confirmer dans la fenêtre 1, puis dans la fenêtre 2) | La fenêtre 2 affiche « Ce créneau vient d'être réservé. » « La garantie est dans la base de données : une contrainte d'unicité sur le médecin et l'heure de début pour les rendez-vous actifs. Notre test lance 10 réservations simultanées du même créneau : une seule réussit, neuf reçoivent 409. » |
| 8 | 6:30 | Présentateur | Se déconnecter, se connecter en médecin : **Agenda** à cette date, le rendez-vous ; l'annuler avec un motif | Le patient reçoit une notification d'annulation avec le motif. « Les rôles viennent du JWT : un médecin ne voit que son propre agenda ; un patient reçoit 403 sur les endpoints du médecin. » |
| 9 | 7:30 | Présentateur, **L5** | « L5, arrête ton service » → L5 appuie sur Ctrl+C. Réserver un autre créneau en `patient1` : **ça marche toujours**. L'onglet RabbitMQ montre **1 message Ready**. « L5, relance » → le message est consommé et la notification apparaît | « C'est le couplage faible : booking n'attend pas notification. Le message attend en sécurité dans la file. Et si RabbitMQ lui-même était arrêté, booking garde l'événement dans une table outbox et le publie plus tard. » |
| 10 | 9:00 | Présentateur, **L3** | « L3, arrête la réplique » → Ctrl+C dans la deuxième fenêtre de L3. Consul : une instance de directory passe au rouge. Recherche sur le site : **ça marche toujours** | « Le health check de Consul retire l'instance morte, et Traefik et booking n'utilisent que les instances saines. C'est la résilience par la redondance. » L3 la relance ensuite. |
| 11 | 10:00 | Présentateur | Se connecter en administrateur : page **Système** (la vue en direct de Consul), puis **Médecins** (créer un médecin, s'il reste du temps) | « La page d'administration lit le registre en direct. » |
| 12 | 10:45 | L1 | Lancer les vérifications en direct, au projecteur : `powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp <IP-L1>` (smoke test + vérification du déploiement, environ 30 secondes) | `15 passed, 0 failed` et `DISTINCT HOSTS: 5` : « Toutes les vérifications en un seul passage, sur cinq machines distinctes. » |
| 13 | 11:30 | Présentateur | Conclusion : ce qui est réalisé, les limites (HTTP sur le réseau local, un seul serveur Consul, SQLite par service) et les perspectives | Questions. |

## Si quelque chose échoue pendant la démo

| Problème | Que faire |
|---|---|
| Un service est rouge dans Consul | L'opérateur regarde sa fenêtre ; si elle est fermée, il relance la même commande `run`. Continuer les autres étapes pendant ce temps |
| La notification n'apparaît pas | Montrer la file RabbitMQ (le message y est), vérifier la fenêtre de L5 (« worker ready »), et continuer |
| Le site affiche « Service momentanément indisponible » | C'est la page d'erreur prévue par l'interface. Le dire, et montrer dans Consul quel service est rouge |
| Un POST donne 403 CSRF | La page n'a pas été ouverte en `http://<IP-L1>/` : la rouvrir avec exactement cette adresse |
| Le réseau tombe complètement | Tout lancer sur L1 avec `docker compose -f infra\docker-compose.yml up -d --build` (DEPLOYMENT.md partie A ; il faut les images des services, donc les construire une fois la veille), et montrer `docs/deployment-proof/` comme preuve du déploiement multi-serveurs |
