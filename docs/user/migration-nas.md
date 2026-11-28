# Migration vers un NAS Synology

Ce guide décrit la migration d'une stack `docker-lmelp` fonctionnant en local sur un
laptop (chemins relatifs `./data/...`) vers un NAS Synology, en conservant les données
existantes (MongoDB, audios, backups, cache Babelio).

!!! info "Déploiement neuf, sans données à migrer ?"
    Ce guide couvre une **migration** (données existantes à transférer). Pour un
    déploiement neuf sur Synology, voir la section "Déploiement sur NAS Synology" de
    [Déploiement Portainer](portainer.md).

## Prérequis

- **Container Manager** installé depuis le Package Center Synology (fournit le moteur
  Docker) et **Portainer** déployé dedans (voir [Déploiement Portainer](portainer.md)).
- **SSH activé** sur le NAS : Panneau de configuration → Terminal & SNMP.
- **Compatibilité des images** : les images `ghcr.io/castorfou/*` utilisées par cette
  stack sont publiées en `amd64` uniquement — vérifier que le NAS est bien un modèle
  x86_64 (`docker manifest inspect <image>` pour confirmer une image donnée).
- **Espace disque** : prévoir l'équivalent du volume actuel de `data/` sur le laptop
  (`du -sh data/*` pour le mesurer — typiquement quelques Go, essentiellement les
  fichiers audio).

## Étape 1 — Préparer l'arborescence sur le NAS

```bash
en tant qu'utilisateur simple (pour moi guillaume uid 1027)

créer depuis DSM (le chemin `/volume1` n'apparait pas) l'arborescence suivante:

- `/docker/lmelp`
- `/docker/{mongodb,backups,audios,logs/lmelp-export,logs/lmelp-export-state,mongodb-logs,cache/babelio,pgx-keys-backend}`
```

!!! info "`pap` : données de l'appli pap (castorfou/lmelp-pap)"
    Créer aussi `/docker/lmelp/pap/{cache,processed,audios,logs}`. Ce dossier est monté
    tel quel sur `/data` du conteneur `pap` (`PAP_PATH_HOTE`) et n'est monté dans aucun
    autre service :

    - `cache/` : cache des sources ;
    - `processed/` : CSV de la liste et arbitrages ;
    - `audios/` : enregistrements rapatriés, de « rapatrié » à « valide ». Le dossier
      `/docker/lmelp/audios` du back-office reste réservé aux intégraux valides :
      `pap` le monte aussi, sur `/audios-lmelp`, pour y copier un enregistrement mis à
      disposition de lmelp, sans en reprendre la propriété ;
    - `logs/` : logs de l'appli.

    Amorçage depuis un clone de lmelp-pap, avant le premier démarrage de `pap` :
    uploader via **File Station** le contenu de `data/raw/cache/` dans
    `/docker/lmelp/pap/cache` et celui de `data/processed/` dans
    `/docker/lmelp/pap/processed`. Au démarrage, le conteneur reprend la propriété de
    tout `pap/` en `PUID:PGID` (`1027:1027` avec `.env.nas.example`). Usage détaillé de
    l'image : [L'appli pap en conteneur et sur le NAS](https://castorfou.github.io/lmelp-pap/user/appli-docker-nas/).

!!! info "`pgx-keys-backend` (optionnel, transcription PGX)"
    Répertoire destiné à la clé SSH dédiée à la transcription automatisée via PGX,
    pilotée depuis le back-office (page `/transcription-pgx`, générée et persistée
    automatiquement au premier démarrage du conteneur `backend`, voir
    [Variables PGX](configuration.md#variables-pgx-transcription-automatisee)). À créer
    même si la fonctionnalité n'est pas utilisée immédiatement : sans ce volume, une
    nouvelle clé serait régénérée à chaque recréation du conteneur, invalidant toute
    autorisation SSH déjà déployée côté PGX. Le répertoire `pgx-keys` (clé historique de
    l'ancienne application Streamlit) reste optionnel.

!!! warning "`PGX_HOST` : un nom `.local` qui marche sur laptop peut échouer sur NAS (issue #60)"
    Cas vécu : `PGX_HOST=thinkstationpgx-d7ba.local` fonctionnait depuis le laptop mais
    échouait depuis le conteneur `backend` sur le NAS (*"Machine joignable —
    thinkstationpgx-d7ba.local ne répond pas sur le port 22"*), alors qu'un
    `ping` du même nom depuis le laptop répondait normalement. Cause : le conteneur résout
    ce nom via le DNS système hérité de sa machine hôte — le routeur LAN côté laptop
    connaît les baux DHCP locaux et peut résoudre les noms `.local`, alors que le DNS
    configuré dans DSM sur le NAS ne les connaît généralement pas. Voir
    [Variables PGX](configuration.md#variables-pgx-transcription-automatisee) : toujours
    utiliser l'IP directe de PGX pour `PGX_HOST`, jamais un nom `.local` ou un nom court.

!!! warning "`mongodb-logs` ne doit pas être un sous-dossier de `logs` (issue #51)"
    Un service qui chowne récursivement son propre volume au démarrage (utilisateur
    non-root configurable) écraserait l'ownership `mongodb` des logs Mongo si
    `mongodb-logs` était imbriqué dedans, et casserait les jobs anacron
    (backup/rotation). D'où des dossiers frères distincts, jamais parent/enfant.

## Étape 2 — Arrêter la stack sur le laptop

Pour migrer un état cohérent des données, arrêter la stack avant le transfert :

Depuis portainer laptop, aller sur la stack lmelp-stack, selectionner tous les containers et cliquer sur Stop

![alt text](image.png)


## Étape 3 — Migrer MongoDB (mongodump / mongorestore)

!!! warning "Ne pas `rsync` le dossier `data/mongodb` brut"
    Les fichiers internes de MongoDB (WiredTiger) ne sont pas destinés à être copiés
    tels quels entre deux installations — utiliser `mongodump`/`mongorestore` évite
    tout problème de compatibilité ou de propriétaire de fichiers.

```bash
# Sur le laptop : redémarrer uniquement mongo le temps du dump

# depuis portainer start le container lmelp-mongo

docker exec lmelp-mongo mongodump --db=masque_et_la_plume --out=/backups/migration_nas
sudo chown -R guillaume:guillaume /home/guillaume/git/docker-lmelp/data/backups/migration_nas
# depuis portainer stop le container lmelp-mongo

# Transférer le dump vers le NAS

# depuis DSM, aller dans /docker/lmelp/backups
# creer le repertoire migration_nas/masque_et_la_plume
# upload (Upload - Overwrite) le contenu de /home/guillaume/git/docker-lmelp/data/backups/migration_nas/masque_et_la_plume vers /docker/lmelp/backups/migration_nas/masque_et_la_plume
```

## Étape 4 — Migrer le reste des données (audios, cache)

On passe par une archive zip et
l'interface DSM (File Station) :

```bash
# Depuis le laptop, stack arrêtée
cd /home/guillaume/git/docker-lmelp/data
zip -r audios_cache.zip audios cache
```

Puis, depuis DSM :

1. **File Station** → `/docker/lmelp` → **Upload** → `audios_cache.zip` (10 Go en aout 2026)
2. Clic droit sur `audios_cache.zip` → **Extraire vers...** → `/docker/lmelp` (avec
   écrasement si des fichiers existent déjà)
3. Vérifier l'arborescence obtenue : `/docker/lmelp/audios` et
   `/docker/lmelp/cache/babelio`
4. Supprimer `audios_cache.zip` une fois le contenu vérifié du Nas et du laptop

## Étape 5 — Configurer `.env.nas` pour le NAS

Le repository fournit un template pré-rempli avec les chemins NAS :

```bash
# Sur le laptop, dans le clone du repository
cd /home/guillaume/git/docker-lmelp
cp .env.nas.example .env.nas
nano .env.nas  # compléter les clés API (à recopier depuis le .env du laptop)
```

`.env.nas` est gitignoré au même titre que `.env` (il contient vos vraies clés API) —
seul `.env.nas.example` est versionné.

Points d'attention :

- **Chemins absolus obligatoires** pour Portainer (voir la note dans `CLAUDE.md` sur la
  résolution des chemins relatifs par Portainer) — déjà le cas dans `.env.nas.example`.
- `CALIBRE_HOST_PATH` pointe vers la copie de la bibliothèque Calibre tenue à jour en
  continu par Synology Drive
  (`/volume1/homes/guillaume/Backup/framework/home/guillaume/Calibre Library`), montée en
  lecture seule dans le back-office et dans `lmelp-export`. Ce dossier est sous
  `/volume1/homes` : vérifiez que les deux conteneurs le lisent après déploiement. La
  bibliothèque de Calibre-Web-Automated (`/volume1/docker/calibre-web-automated/books`),
  recopiée chaque nuit par `scripts/nas/nightly-sync.sh`, ne sert qu'à CWA : voir
  [De Calibre à l'app mobile](calibre-vers-app-mobile.md).
- `PUID`/`PGID` : câblés dans `docker-compose.yml` pour le service `backend`
  (utilisateur non-root configurable, castorfou/back-office-lmelp#258). Valeur `1027` déjà renseignée dans
  `.env.nas.example` (UID réel de `guillaume` sur ce NAS) — les fichiers audios/cache
  déjà `root:root` d'un précédent déploiement sont repris automatiquement au prochain
  redémarrage du conteneur, sans manipulation manuelle.

## Étape 6 — Déployer via Portainer

Suivre [Déploiement Portainer](portainer.md), en chargeant le `.env.nas` préparé à l'étape
précédente.


### Créer une nouvelle stack lmelp sur le NAS

1. Se connecter à Portainer
2. Aller dans **Stacks** dans le menu latéral
3. Cliquer sur **+ Add stack**

### Configurer la stack

[![](portainer-stack-small.png)](portainer-stack.png)
(cliquer pour zoomer)

**Name** : `lmelp-stack`

**Build method** : Sélectionner **Repository**

**Git Repository** :

```
Authentication: Ne Pas cocher
Repository URL: https://github.com/castorfou/docker-lmelp
Repository reference: refs/heads/main
Compose path: docker-compose.yml
```

**GitOps updates** : Cocher pour detecter les mises a jour de `docker-compose.yml`


**Environment Variables** : Cliquer sur Load variables from .env file et Selectionner le fichier `.env.nas`

### Déployer

1. Vérifier la configuration
2. Cliquer sur **Deploy the stack**

Une fois la stack démarrée, faire un `mongorestore`.



```bash
# Sur le NAS, depuis portainer entrer dans le container lmelp-mongo

mongorestore --db=masque_et_la_plume --drop /backups/migration_nas/masque_et_la_plume
```

### Tester chaque container

![alt text](image-1.png)

En naviguant sur chaque container :

- lmelp (frontend du back-office) : http://nas923:8081/
- API backend : http://nas923:8000/health

## Étape 7 — Autoriser la clé SSH PGX

Pour utiliser la transcription automatisée via PGX (voir
[Variables PGX](configuration.md#variables-pgx-transcription-automatisee)), le conteneur
`backend` génère automatiquement une clé SSH dédiée à son premier démarrage — cette clé
n'est cependant pas encore autorisée à se connecter sur PGX.

1. Ouvrir la page `/transcription-pgx` du back-office : elle affiche la clé publique
   générée (contenu de `pgx_ed25519.pub`) ainsi que la commande exacte à exécuter sur PGX
   pour l'autoriser (checklist de diagnostic, back-office-lmelp#302).
2. Sur PGX, ajouter cette clé publique au `authorized_keys` du compte `PGX_USER` :
   ```bash
   echo '<contenu de la clé publique affichée par /transcription-pgx>' >> ~/.ssh/authorized_keys
   ```
3. Rafraîchir la page `/transcription-pgx` (ou relancer les vérifications) : l'étape
   **Authentification SSH (clé dédiée)** doit passer au vert.

## Étape 8 — Reverse proxy DSM (accès intranet)

Pour un accès via un nom d'hôte sur le réseau local, configurer le reverse proxy natif
DSM : **Portail de connexion** → **Avancé** → **Proxy inversé**.

**lmelp**

- Reverse Proxy Name: lmelp
- Source
    - Protocol: HTTPS
    - Hostname: lmelp.ascot63.synology.me
    - Port: 443
    - Enable HSTS
    - Access control profile: reseau local
- Destination
    - Protocol: HTTP
    - Hostname: localhost
    - Port: 8081

Le port de destination est celui du frontend du back-office (`FRONTEND_PORT`, `8081` dans
`.env.nas.example`). L'application est servie en HTTP classique, sans en-tête WebSocket
particulier.

L'application s'installe comme PWA depuis cette URL. Une PWA installée depuis une autre
URL reste liée à celle-ci : la désinstaller, puis la réinstaller depuis
`https://lmelp.ascot63.synology.me`.

**pap**

- Reverse Proxy Name: pap
- Source
    - Protocol: HTTPS
    - Hostname: pap.lmelp.ascot63.synology.me
    - Port: 443
    - Enable HSTS
    - Access control profile: reseau local
- Destination
    - Protocol: HTTP
    - Hostname: localhost
    - Port: 8085

Le port de destination est celui de l'appli pap (`PAP_PORT`, `8085` dans
`.env.nas.example`). Dans le conteneur, l'appli écoute toujours sur 8090 ; le port
8090 du NAS est déjà occupé par un autre service.

**lmelp-streaming**

- Reverse Proxy Name: lmelp-streaming
- Source
    - Protocol: HTTPS
    - Hostname: lmelp-streaming.ascot63.synology.me
    - Port: 443
    - Enable HSTS
    - Access control profile: Internet
- Destination
    - Protocol: HTTP
    - Hostname: localhost
    - Port: 8082
- Custom Header: `X-Real-IP` = `$remote_addr`

C'est la seule règle ouverte sur Internet : lmelp et pap restent en réseau local. Le port
de destination est `STREAMING_PORT` (`8082` dans `.env.nas.example`), publié sur
`127.0.0.1` du NAS seulement. L'en-tête `X-Real-IP` porte l'IP de l'auditeur, sur
laquelle lmelp-streaming limite le débit. Le certificat doit couvrir
`lmelp-streaming.ascot63.synology.me` (`*.ascot63.synology.me`). Le nom compte : la page
« Configuration mobile » de lmelp déduit l'adresse du QR code de sa propre adresse
(`lmelp.` → `lmelp-streaming.`).


## Étape 9 — Valider le déploiement

- [:white_check_mark:] Tous les containers sont `healthy` (`docker compose ps` ou Portainer)
- [:white_check_mark:] L'application LMELP est accessible et affiche les données migrées
- [ ] Le conteneur `pap` est `healthy` et l'appli répond sur
  `https://pap.lmelp.ascot63.synology.me` depuis le réseau local ; les fichiers de
  `/docker/lmelp/pap` appartiennent à `1027:1027` (en SSH :
  `ls -ln /volume1/docker/lmelp/pap`)
- [ ] La maturité des enregistrements de pap est active :
  `curl http://<IP du NAS>:8085/api/donnees` contient `maturite_active`, et le bouton
  « Vérifier les URL des intégraux » de `/liste` aboutit (voir
  [Variables de l'appli pap](configuration.md#variables-de-lappli-pap))
- [ ] Les arbitrages existants de pap sont dans Mongo, une seule fois par
  installation : Portainer → *Containers* → `lmelp-pap` → *Console*, User `appuser`,
  Command `/bin/sh` → *Connect*, puis `lmelp-pap arbitrages importer`. Le relancer ne
  crée pas de doublon ; sans cet import, l'appli démarre sans arbitrage
- [ ] La publication de pap est configurée : `PAP_GH_TOKEN` est renseigné dans les
  variables de la stack Portainer, `docker logs lmelp-pap` affiche la ligne
  `publication : … GH_TOKEN présent, ntfy …` sans le jeton, et un clic sur
  **Publier** après un arbitrage crée un commit `chore(data): publication depuis le
  NAS` sur `main` de `castorfou/lmelp-pap` et une notification ntfy `pap - …` (voir
  [Variables de l'appli pap](configuration.md#variables-de-lappli-pap))
- [:white_check_mark:] `lmelp-network` est dans `172.16.0.0/12`, seule plage d'où lmelp-streaming croit
  `X-Real-IP` : `docker network inspect <projet>_lmelp-network` (champ `Subnet`).
  Sinon, la limite de débit s'appliquerait à tous les auditeurs comme à une seule IP
- [:white_check_mark:] lmelp-streaming répond depuis Internet, avec la clé lue sur la page
  « Configuration mobile » de lmelp :
    - `curl -I https://lmelp-streaming.ascot63.synology.me/health` répond `200` ;
    - `curl -I -H "X-Lmelp-Cle: <clé>" https://lmelp-streaming.ascot63.synology.me/audios/<audio_rel_filename>`
      répond `200`, et `206` avec en plus `-H "Range: bytes=0-99"` ;
    - sans clé, ou avec une fausse clé, la même requête répond `403` ;
    - `https://lmelp-streaming.ascot63.synology.me/api/cle-ecoute` répond `404`
- [:white_check_mark:] `docker exec lmelp-mongo mongosh masque_et_la_plume --eval "db.emissions.countDocuments()"` renvoie un nombre cohérent avec l'ancienne installation (fais en root depuis le container lmelp-mongo : `mongosh masque_et_la_plume --eval "db.emissions.countDocuments()"`)
- [:white_check_mark:] Un backup manuel fonctionne (`FORCE_BACKUP=1 /scripts/backup_mongodb.sh`, voir [Backups & Restauration](backup-restore.md))
- [:white_check_mark:] La bibliothèque Calibre est visible depuis le back-office (lecture seule)
- [:white_check_mark:] Le cache Babelio existant est bien pris en compte (pas de re-scraping à froid) :
      1. Vérifier via **File Station** que `/docker/lmelp/cache/babelio` contient bien
         des fichiers `.json` (non vide, cohérent avec ce qui a été zippé/uploadé à
         l'étape 4)
      2. Consulter dans le back-office une fiche livre/auteur déjà vue avant la
         migration : la réponse doit être quasi instantanée (un vrai scraping Babelio
         est ralenti par `BABELIO_FAIR_SEC`, ~2s)
- [:x:] (si utilisé) L'export Android fonctionne depuis le NAS — cf. limitations ci-dessous
- [:white_check_mark:] (si utilisé) La transcription PGX fonctionne : page
  `/transcription-pgx` du back-office, toutes les étapes de diagnostic au vert (clé SSH
  autorisée à l'étape 7, `PGX_HOST_KEY` renseignée avec la clé d'hôte lue sur PGX,
  `PGX_HOST` configuré en IP directe — voir
  [Variables PGX](configuration.md#variables-pgx-transcription-automatisee))

## Étape 10 — Automatiser la synchronisation RSS via Automatisch

Le backend expose `POST /api/rss/sync`, qui synchronise le flux RSS "Le Masque et la
Plume" et télécharge le fichier audio de chaque nouvel épisode "livres" détecté. Cette
étape ajoute une action "HTTP Request" dans un workflow Automatisch (hébergé sur le même
NAS) pour déclencher cette synchronisation automatiquement, sans intervention manuelle.

Dans le workflow Automatisch concerné, ajouter une nouvelle étape :

| Champ           | Valeur                                                                                                                                                                                                                |
| --------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| App             | `HTTP Request`                                                                                                                                                                                                        |
| Event           | `Custom request`                                                                                                                                                                                                      |
| Method          | `POST`                                                                                                                                                                                                                |
| URL             | `http://192.168.50.207:8000/api/rss/sync`                                                                                                                                                                             |
| Headers         | `Content-Type: application/json`                                                                                                                                                                                      |
| Data (raw JSON) | `{"trigger": "api"}` (optionnel — `"api"` est déjà la valeur par défaut côté serveur si le champ est omis, mais l'expliciter clarifie l'origine du déclenchement dans l'historique consultable sur `/rss-monitoring`) |

### Réponse attendue

```json
{
  "started_at": "...",
  "finished_at": "...",
  "trigger": "api",
  "status": "success",
  "feed_url": "...",
  "episodes": [...],
  "notification_sent": false,
  "error_message": null
}
```

Un `status: "success"` avec `episodes: []` est normal si aucun nouvel épisode n'est
disponible depuis le dernier connu en base (déduplication automatique). Chaque épisode
traité indique un `outcome` : `downloaded`, `skipped_not_book`, `already_exists`,
`skipped_too_short` ou `error`.

Cette étape Automatisch peut se substituer ou compléter le clic manuel sur "🔄 Rafraîchir
Episodes" de la page `/rss-monitoring` de back-office-lmelp — l'historique des
synchronisations, qu'elles soient déclenchées manuellement ou via Automatisch, reste
consultable sur cette même page.

## Étape 11 — Automatiser la transcription PGX via Automatisch

### Section Overview

Sur le modèle de l'étape 10 (synchronisation RSS), la transcription PGX peut
être déclenchée automatiquement par Automatisch via l'endpoint
`POST /api/pgx/transcription/start`. Contrairement à `/api/rss/sync`
(synchrone, faible volume), cet endpoint est **fire-and-forget** :
Automatisch appelle l'endpoint **une seule fois** (à sa fréquence propre,
par exemple une fois par jour), et le backend prend en charge tout le reste
— y compris un **retry automatique toutes les heures pendant 24h** si PGX
est éteinte au moment de l'appel. Pas besoin de programmer un cron répété
côté Automatisch.

### Configuration Details

**Ajout d'une étape dans le workflow Automatisch :**

| Champ           | Valeur                                                   |
| --------------- | -------------------------------------------------------- |
| App             | `HTTP Request`                                           |
| Event           | `Custom request`                                         |
| Method          | `POST`                                                   |
| URL             | `http://192.168.50.207:8000/api/pgx/transcription/start` |
| Headers         | `Content-Type: application/json`                         |
| Data (raw JSON) | `{"trigger": "api"}`                                     |

**Important** : ne pas omettre `"trigger": "api"` — sans ce paramètre (ou
avec `"trigger": "manual"`), le comportement reste celui du bouton UI :
échec immédiat et définitif si PGX est injoignable, sans retry.

### Expected Response

Réponse immédiate (l'endpoint ne bloque jamais jusqu'à la fin du
traitement, qui peut durer plusieurs minutes à plusieurs heures selon le
nombre d'épisodes et la disponibilité de PGX) :

```json
{"status": "started", "episode_count": 2}
```

Autres réponses possibles :

```json
{"status": "nothing_to_do"}
```
Aucun épisode en attente de transcription — normal si tout est déjà à jour.

```json
{"status": "already_running"}
```
Un cycle est déjà en cours (traitement actif, ou retry en attente d'une
prochaine tentative horaire) — évite les doublons si Automatisch se
redéclenche pendant qu'un cycle précédent tourne encore.

### Suivre le résultat

Le déclenchement étant asynchrone, consultez l'historique pour connaître
l'issue réelle du cycle :

```bash
curl http://192.168.50.207:8000/api/pgx/logs | jq
```

Chaque document représente un cycle complet (du déclenchement au succès ou
à l'abandon) :

```json
{
  "_id": "...",
  "started_at": "...",
  "finished_at": "...",
  "trigger": "api",
  "status": "success",
  "episode_ids": ["..."],
  "episodes": [
    {"episode_id": "...", "titre": "...", "success": true, "error": null}
  ],
  "retry_attempts": [],
  "notification_sent": true,
  "error_message": null
}
```

`status` peut valoir :

- `success` — tous les épisodes traités avec succès.
- `partial_error` — au moins un épisode a échoué, cycle terminé quand même.
- `error` — erreur inattendue ayant interrompu tout le pipeline.
- `pgx_unreachable_abandoned` — PGX est restée injoignable au-delà du
  délai maximal de retry (24h par défaut) ; `episodes` est vide dans ce
  cas, mais `episode_ids` conserve la liste des épisodes qui attendaient
  d'être traités, et `retry_attempts` détaille chaque tentative horaire.

L'historique complet (y compris les cycles déclenchés manuellement depuis
`/transcription-pgx`) est aussi consultable dans le back-office, section
"📋 Historique des transcriptions" de cette page.

### Notifications ntfy.sh

Si `NTFY_SERVER_URL`/`NTFY_TOPIC` sont configurés (mêmes variables que pour
RSS), deux notifications sont envoyées automatiquement, sans action
supplémentaire côté Automatisch :

- **Dès le premier échec de joignabilité** déclenchant le retry — pour
  savoir qu'il faut allumer PGX, sans attendre 24h en silence.
- **En fin de cycle** — succès, erreur partielle/totale, ou abandon
  définitif après épuisement du délai de retry.

Aucune notification n'est envoyée à chaque tentative de retry individuelle
(pas de bruit répété toutes les heures).

### Key Notes

- Cette étape Automatisch peut remplacer ou compléter le bouton
  "▶️ Lancer la transcription" du back-office `/transcription-pgx`.
- Le retry (jusqu'à 24 fois par défaut, à raison d'une tentative par
  heure) est entièrement géré côté backend — Automatisch n'a pas besoin de
  relancer l'appel tant que le cycle précédent n'est pas terminé.
- Les délais de retry sont configurables via `PGX_TRANSCRIPTION_RETRY_INTERVAL_HOURS`
  (défaut `1`) et `PGX_TRANSCRIPTION_RETRY_MAX_HOURS` (défaut `24`).
- Un appel Automatisch pendant qu'un cycle est déjà en cours (traitement
  actif ou retry en attente) renvoie simplement `{"status":
  "already_running"}` — sans effet indésirable, sans doublon.

## Mise à jour d'un déploiement existant — dossier `.mongodb` dans le volume MongoDB

L'image `lmelp-mongo` et le healthcheck du service `mongo` gardent les fichiers de session
de `mongosh` hors du volume de données (`MONGO_DATA_PATH`) : logs de session désactivés via
`/etc/mongosh.conf`, et `HOME` de `mongosh` hors de `/data/db`.

!!! warning "Symptôme sur un déploiement plus ancien : Hyper Backup en « partial success »"
    Une stack déployée avec une version antérieure de l'image et du `docker-compose.yml`
    écrit un fichier de log `mongosh` toutes les 10 s (à chaque healthcheck) dans
    `MONGO_DATA_PATH/.mongodb/mongosh/`, et mongosh supprime les plus anciens au fil de
    l'eau. Une sauvegarde au niveau fichiers du dossier `docker` (Hyper Backup, rsync) voit
    donc des fichiers disparaître en cours de copie (`rsync code 24 — file has vanished`
    dans `/var/log/rsync.error`) et se termine en « partial success ».

Les nouveaux déploiements ne sont pas concernés. Pour un déploiement existant :

1. **Redéployer la stack** depuis Portainer (**Pull and redeploy**, ou attendre la mise
   à jour GitOps) pour récupérer le nouveau `docker-compose.yml` et la nouvelle image
   `lmelp-mongo`. Vérifier ensuite que le conteneur a bien été recréé : sa date `Created`
   doit avoir changé.
2. **Vérifier** que `mongo` repasse `healthy`, puis qu'aucun nouveau log n'apparaît :
   ```bash
   # en SSH sur le NAS, attendre une minute
   sudo ls -la /volume1/docker/lmelp/mongodb/.mongodb/mongosh | tail -3
   ```
   Les horodatages ne doivent plus avancer.
3. **Supprimer le dossier hérité**. Il ne contient que des fichiers de session mongosh,
   aucune donnée de la base :
   ```bash
   sudo rm -rf /volume1/docker/lmelp/mongodb/.mongodb
   ```
   On peut aussi le supprimer depuis File Station, après avoir coché *Afficher les
   fichiers cachés*.
4. **Relancer la sauvegarde** : Hyper Backup → `rsync Docker` → **Back Up Now**. La
   tâche doit repasser en vert.

!!! note "Sauvegarde du volume MongoDB par Hyper Backup"
    Comme indiqué à l'étape 3, les fichiers WiredTiger copiés à chaud ne constituent pas
    une sauvegarde fiable de la base. La vraie sauvegarde est le `mongodump`
    hebdomadaire dans `BACKUP_PATH` (voir [Backups & Restauration](backup-restore.md)) :
    c'est ce dossier `backups` qu'Hyper Backup doit copier. Le dossier `mongodb` peut
    rester dans la tâche, mais il ne sert pas de source de restauration.

## Limitations connues

- **Export Android (ADB)** : `lmelp-export` se connecte à un serveur ADB en TCP — cela
  nécessite qu'un serveur ADB tourne quelque part joignable par le conteneur (NAS via
  SSH + `platform-tools`, ou conteneur ADB dédié). Le débogage sans fil Android peut être
  instable dans la durée ; réserver une IP DHCP fixe au téléphone est recommandé.
  À valider en conditions réelles sur le NAS. On a documenté cela dans [castorfou/lmelp-mobile#116 - Repenser la séparation mise à jour appli / mise à jour données pour l'export mobile](https://github.com/castorfou/lmelp-mobile/issues/116)
- **Pipeline de transcription PGX** : la transcription automatisée ne dépend plus d'un
  chemin local au laptop — elle passe désormais par SSH depuis le conteneur `backend`
  lui-même, pilotée depuis la page `/transcription-pgx` du back-office (voir
  [Variables PGX](configuration.md#variables-pgx-transcription-automatisee)), ce qui
  fonctionne aussi bien depuis le NAS. Reste à valider en conditions réelles une fois le
  `backend` déployé sur le NAS (station PGX joignable sur le même réseau local que le
  NAS, clé SSH dédiée à autoriser côté PGX).
- **Contournement réseau Babelio non transférable au NAS** : c'est le conteneur
  `backend` (pas le navigateur) qui interroge Babelio pour enrichir les métadonnées.
  Quand Babelio bloque/rate-limite ou exige une IP spécifique, la solution actuelle est
  de changer de réseau/VPN **au niveau OS du laptop** — un contournement propre à cette
  machine précise, qui ne s'applique plus une fois le `backend` déplacé sur le NAS. Pas
  de solution équivalente côté NAS pour l'instant (suivi dans
  [castorfou/back-office-lmelp#259 - Support d'un proxy HTTP sortant pour les requêtes vers Babelio](https://github.com/castorfou/back-office-lmelp/issues/259)).
- **Logs backup/logrotate mongo (anacron) absents ou mal ownés** : `/var/log/mongodb/backup.log`
  et `logrotate.log` n'apparaissent pas sur le NAS malgré des jobs anacron bien
  déclenchés (`chown -R mongodb:mongodb` manuel dans la console du conteneur débloque
  la situation en attendant). Même symptôme d'ownership incohérent (`ubuntu` au lieu de
  `mongodb`) reproduit sur le laptop — donc pas spécifique à la migration NAS. Root
  cause non tranchée (nécessite un accès Docker direct pour investiguer) : suivi dans
  [castorfou/docker-lmelp#51 - Logs backup/logrotate mongo (anacron) : ownership incohérent (ubuntu au lieu de mongodb), absents sur NAS](https://github.com/castorfou/docker-lmelp/issues/51).

## Sous-issues liées

| Sous-issue                                                                                   | Sujet                                                                   | Statut    |
| -------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- | --------- |
| [castorfou/docker-lmelp#48](https://github.com/castorfou/docker-lmelp/issues/48)             | Anacron mongo écrit les backups/logs en root                            | ✅ Fermée  |
| [castorfou/back-office-lmelp#258](https://github.com/castorfou/back-office-lmelp/issues/258) | Conteneur backend tourne en root (cache Babelio)                        | ✅ Fermée  |
| [castorfou/back-office-lmelp#259](https://github.com/castorfou/back-office-lmelp/issues/259) | Support proxy HTTP sortant pour Babelio                                 | 🔵 Ouverte |
| [castorfou/lmelp#105](https://github.com/castorfou/lmelp/issues/105)                         | Conteneur lmeSlp tourne en root (audios/transcriptions)                 | ✅ Fermée  |
| [castorfou/lmelp-mobile#116](https://github.com/castorfou/lmelp-mobile/issues/116)           | Repenser séparation appli/données + ADB NAS                             | 🔵 Ouverte |
| [castorfou/lmelp-mobile#117](https://github.com/castorfou/lmelp-mobile/issues/117)           | Adapter le pipeline Whisper/PGX au NAS                                  | 🔵 Ouverte |
| [castorfou/back-office-lmelp#261](https://github.com/castorfou/back-office-lmelp/issues/261) | Intégration Calibre échoue en lecture seule sur bibliothèque WAL active | ✅ Fermée  |
| [castorfou/docker-lmelp#51](https://github.com/castorfou/docker-lmelp/issues/51)             | Logs backup/logrotate mongo (anacron) : ownership incohérent            | 🔵 Ouverte |
| [castorfou/docker-lmelp#69](https://github.com/castorfou/docker-lmelp/issues/69)             | Logs mongosh du healthcheck écrits dans `/data/db` (Hyper Backup partial success) | ✅ Fermée  |


## Historique

Ce guide fait suite à l'investigation menée dans
[l'issue #47](https://github.com/castorfou/docker-lmelp/issues/47), qui documente les
décisions prises point par point.
