# Configuration de la Stack LMELP

Ce guide détaille toutes les variables de configuration disponibles pour personnaliser votre déploiement LMELP.

## Fichier de configuration

Toutes les variables de configuration sont définies dans le fichier `.env` à la racine du projet.

```bash
# Créer votre fichier de configuration depuis le template
cp .env.example .env

# Éditer avec votre éditeur préféré
nano .env
# ou
vim .env
```

## Variables MongoDB

### Configuration réseau

La stack utilise un **réseau Docker bridge** nommé `lmelp-network`. Les services communiquent entre eux via les noms de services Docker (ex: `mongo`, `backend`).

### Configuration de base

```bash
# Port exposé sur l'hôte (27018 par défaut pour éviter conflit avec instance existante)
MONGO_PORT=27018

# Nom de la base de données
MONGO_DATABASE=masque_et_la_plume
```

**Note sur le port** : Le port par défaut est **27018** (au lieu de 27017 standard) pour permettre de faire tourner cette stack en parallèle d'une instance MongoDB existante. Une fois la migration terminée, vous pouvez revenir au port 27017 en modifiant `MONGO_PORT=27017` dans `.env`.

**Accès à MongoDB** :
- **Depuis les containers** : `mongodb://mongo:27017/masque_et_la_plume` (port interne 27017)
- **Depuis l'hôte** : `mongodb://localhost:27018/masque_et_la_plume` (port mappé via MONGO_PORT)

## Variables applicatives

### API Keys LLM (Large Language Models)

LMELP supporte plusieurs fournisseurs de LLM. **Au moins une clé API doit être configurée** pour utiliser l'application.

#### Google Gemini (recommandé)

```bash
GEMINI_API_KEY=your_gemini_api_key_here
```

**Obtenir une clé** :

1. Aller sur [Google AI Studio](https://console.cloud.google.com/apis/credentials)
2. Créer un projet ou sélectionner un projet existant
3. Activer l'API Gemini
4. Créer une clé API
5. Copier la clé dans `.env`

#### Google Vertex AI

```bash
GOOGLE_PROJECT_ID=your-gcp-project-id
GOOGLE_AUTH_FILE=/path/to/service-account.json
```

**Configuration** :

1. Créer un projet sur [Google Cloud Console](https://console.cloud.google.com)
2. Activer l'API Vertex AI
3. Créer un compte de service
4. Télécharger le fichier JSON d'authentification
5. Placer le fichier dans un volume accessible au container
6. Configurer `GOOGLE_AUTH_FILE` avec le chemin dans le container

#### OpenAI

```bash
OPENAI_API_KEY=sk-...your-openai-key
```

**Obtenir une clé** :

1. Créer un compte sur [OpenAI](https://platform.openai.com)
2. Aller dans [API Keys](https://platform.openai.com/api-keys)
3. Créer une nouvelle clé secrète
4. Copier la clé dans `.env`

#### Azure OpenAI

```bash
AZURE_API_KEY=your-azure-key
AZURE_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_API_VERSION=2024-02-15-preview
AZURE_DEPLOYMENT_NAME=gpt-4o
```

**Configuration** :

1. Créer une ressource Azure OpenAI
2. Obtenir la clé et l'endpoint depuis le portail Azure
3. Copier les valeurs dans `.env`

#### LiteLLM (modèles locaux)

```bash
LITELLM_API_KEY=your-litellm-key
```

Pour utiliser des modèles locaux (Ollama, LlamaCPP, etc.) via LiteLLM.

### Google Custom Search (recherche web)

```bash
GOOGLE_CUSTOM_SEARCH_API_KEY=your-search-api-key
SEARCH_ENGINE_ID=your-search-engine-id
```

**Configuration** :

1. Créer un projet sur [Google Cloud Console](https://console.cloud.google.com)
2. Activer l'API Custom Search
3. Créer des identifiants API
4. Créer un moteur de recherche sur [Programmable Search Engine](https://programmablesearchengine.google.com/)
5. Copier l'ID du moteur de recherche

Voir le [guide Google Search](https://github.com/castorfou/lmelp/blob/main/docs/readme_google.md) pour plus de détails.

### Variables PGX (transcription automatisée)

Le **backend** (back-office) peut transcrire automatiquement les épisodes audio en
s'appuyant sur une station GPU dédiée sur le réseau local (PGX), accessible en SSH —
piloté depuis la page `/transcription-pgx` du back-office. Cette fonctionnalité est
optionnelle : sans ces variables, l'application démarre normalement mais le pipeline de
transcription PGX n'est pas utilisable.

```bash
PGX_HOST=192.168.x.x
PGX_HOST_KEY=ssh-ed25519 AAAA...
PGX_HOST_CANDIDATES=192.168.1.0/24,10.8.0.0/24
PGX_USER=votre_utilisateur_ssh
PGX_REMOTE_AUDIO_ROOT=/chemin/distant/audios
PGX_REMOTE_TRANSCRIPTION_ROOT=/chemin/distant/transcriptions
```

Ces variables sont lues par le service `backend`.

Le backend reconnaît PGX par sa **clé d'hôte SSH**, pas par son adresse :

- `PGX_HOST_KEY` (obligatoire) : clé publique d'hôte ED25519 de PGX, sur une seule
  ligne `ssh-ed25519 AAAA…`. Elle se lit **sur PGX même** :
  `cat /etc/ssh/ssh_host_ed25519_key.pub` (empreinte :
  `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`). Sans elle, les actions PGX sont
  désactivées dans `/transcription-pgx`.
- `PGX_HOST` : première adresse essayée, toujours en IP directe.
- `PGX_HOST_CANDIDATES` (facultative) : plages CIDR séparées par des virgules. Si PGX
  ne répond pas à `PGX_HOST` avec sa clé d'hôte, le backend la cherche dans ces
  plages. Une adresse qui change (DHCP, VPN, autre réseau) ne demande alors aucune
  correction à la main.

!!! warning "PGX_HOST doit être une IP directe, jamais un nom `.local` ou un nom court"
    Un nom mDNS (`thinkstationpgx-d7ba.local`) ou un nom court (`pgx`) peut fonctionner
    depuis un laptop et pourtant échouer silencieusement depuis un conteneur `backend`
    déployé ailleurs (NAS, autre PC) — cas vécu sur déploiement NAS Synology (issue #60) :
    le diagnostic de connexion affichait *"Machine joignable —
    thinkstationpgx-d7ba.local ne répond pas sur le port 22"* alors qu'un `ping` du même
    nom depuis le laptop fonctionnait.

    Le check de connectivité utilise la résolution DNS standard du système (pas de
    mDNS/avahi dans le conteneur), qui hérite du serveur DNS configuré sur la machine hôte
    via `/etc/resolv.conf`. Ce résolveur diffère souvent entre un laptop (DNS du routeur
    LAN, qui connaît les baux DHCP locaux et peut résoudre les noms `.local`) et un NAS
    (DNS configuré dans DSM, souvent un résolveur public qui ignore ces noms). Un nom qui
    fonctionne sur un poste de développement n'est donc pas garanti ailleurs.

    **Toujours utiliser l'IP directe** de PGX pour `PGX_HOST`. Si cette IP peut changer,
    renseigner `PGX_HOST_CANDIDATES` avec les plages où PGX peut se trouver.

La clé SSH dédiée du backend (distincte de toute clé personnelle) est générée
automatiquement au premier démarrage du conteneur `backend` et persistée sur le volume
`PGX_BACKEND_KEYS_PATH` (voir [Chemins des volumes](#chemins-des-volumes)) — jamais
intégrée à l'image Docker. La page `/transcription-pgx` du back-office affiche la clé
publique générée et la commande à exécuter sur PGX pour l'autoriser, ainsi qu'un
diagnostic de connexion.

!!! info "Clé historique `pgx_lmelp_ed25519`"
    Le volume `PGX_KEYS_PATH` conserve la clé SSH de l'ancienne application Streamlit
    (`pgx_lmelp_ed25519`). Aucun service ne l'utilise pour transcrire : elle reste
    uniquement surveillée par `pgx-keys-watchdog`. Toute transcription passe par
    `/transcription-pgx` et la clé du `backend`.

!!! warning "Watchdog de permissions sur les clés privées (issues #61, #66)"
    Les clés privées sont générées avec les droits corrects (`600`, lecture/écriture par
    leur seul propriétaire) — mais sur certains NAS, un mécanisme externe au conteneur
    (très probablement la synchronisation ACL Btrfs/Windows ACL de Synology sur le
    dossier partagé) a été observé réinitialisant ces droits à `755` après coup, exposant
    la clé en lecture à d'autres utilisateurs du NAS.

    Un service `pgx-keys-watchdog` (image `alpine`, sans build) tourne en permanence à
    côté du `backend` : il réapplique `600` sur chaque clé privée (et `644` sur la clé
    publique correspondante — `pgx_ed25519` **et** la clé historique `pgx_lmelp_ed25519`) toutes
    les `PGX_KEYS_WATCHDOG_INTERVAL` secondes (défaut `300`, à ajuster seulement en cas de
    besoin particulier). Ce watchdog suit le même principe que celui déjà utilisé pour les
    logs MongoDB (`CHOWN_WATCHDOG_INTERVAL`, issue #51) : corriger le symptôme de façon
    fiable sans dépendre de la cause exacte côté NAS.

Guide complet (variables optionnelles, dépannage) :
[transcription-pgx](https://castorfou.github.io/back-office-lmelp/user/transcription-pgx/).

## Variables Back-Office

### Backend API

```bash
# Port de l'API backend
BACKEND_PORT=8000

# URL de connexion MongoDB
MONGODB_URL=mongodb://localhost:27017/masque_et_la_plume
```

La variable `MONGODB_URL` doit correspondre à la configuration MongoDB (même hôte que `DB_HOST`).

### Cache Babelio

Le backend utilise un cache disque pour les requêtes Babelio, avec un mécanisme de fair-use et un circuit breaker.

```bash
# Délai minimum entre les requêtes Babelio (secondes)
BABELIO_FAIR_SEC=2.0

# Durée de validité du cache Babelio (jours)
BABELIO_CACHE_DAY=30
```

Le chemin du cache sur l'hôte est configuré via `BABELIO_CACHE_PATH` (voir section [Chemins des volumes](#chemins-des-volumes)).

!!! warning "Le répertoire de cache reste vide après ajout du volume ?"
    Si `data/cache/babelio` (ou le chemin défini par `BABELIO_CACHE_PATH`) reste vide alors
    que la page de contrôle Babelio du back-office affiche des entrées, c'est presque toujours
    parce que le conteneur `backend` **n'a pas été recréé** depuis l'ajout de ce volume et de ces
    variables d'environnement dans `docker-compose.yml`.

    **Watchtower ne suffit pas** : il se contente de mettre à jour l'image du conteneur avec la
    configuration Docker déjà en place (mêmes volumes, mêmes variables d'env) — il ne relit jamais
    `docker-compose.yml`. Tant que le conteneur n'a pas été explicitement recréé,
    `BABELIO_CACHE_DIR` n'existe pas dans son environnement, et l'application retombe sur un
    chemin de cache interne
    (`data/processed/babelio_cache`), non persisté et invisible côté hôte.

    **Vérifier** :
    ```bash
    docker exec lmelp-backoffice-backend env | grep BABELIO_CACHE_DIR
    docker inspect lmelp-backoffice-backend --format '{{json .Mounts}}'
    ```
    Si `BABELIO_CACHE_DIR` est absent ou que le mount `/cache/babelio` n'apparaît pas, il faut
    recréer le conteneur `backend` :

    - **Portainer** : "Update the stack" (en cochant le re-pull de l'image).
    - **Si la stack apparaît en statut "Limited" ("created outside of Portainer")** : le bouton
      "Update the stack" ne réapplique pas la config. Passer par la CLI, directement sur
      l'hôte/NAS, depuis le dossier du repo :
      ```bash
      # 1. Retrouver le nom du projet Compose utilisé par Portainer pour cette stack
      docker inspect lmelp-mongo --format '{{index .Config.Labels "com.docker.compose.project"}}'

      # 2. Recréer uniquement le backend avec ce nom de projet (⚠️ sans -p, Compose utilise
      #    par défaut le nom du dossier courant, différent du nom de projet Portainer — ce qui
      #    provoque un conflit sur les noms de conteneurs fixes de mongo/lmelp/frontend)
      docker compose -p <nom-du-projet> up -d --force-recreate backend
      ```

### Synchronisation RSS automatisée

Le backend expose `POST /api/rss/sync`, qui synchronise le flux RSS "Le Masque et la
Plume" et télécharge le fichier audio de chaque nouvel épisode "livres". Cet endpoint
peut être déclenché manuellement (bouton "Rafraîchir Episodes" sur la page
`/rss-monitoring`) ou automatiquement via un workflow Automatisch (voir
[Étape 10 — Automatiser la synchronisation RSS](migration-nas.md#etape-10-automatiser-la-synchronisation-rss-via-automatisch)).

```bash
# Chemin interne au conteneur backend où stocker l'audio téléchargé (valeur fixe,
# doit correspondre au point de montage du volume AUDIO_PATH)
AUDIO_STORAGE_PATH=/app/audios

# URL du flux RSS France Inter
RSS_MASQUE_ET_LA_PLUME_URL=https://radiofrance-podcast.net/podcast09/rss_14007.xml

# Seuil de durée minimale (minutes) pour retenir un épisode
RSS_DUREE_MINI_MINUTES=15

# Notifications ntfy.sh (optionnel, no-op si vide)
NTFY_SERVER_URL=
NTFY_TOPIC=
```

`NTFY_SERVER_URL` et `NTFY_TOPIC` servent aussi au service `lmelp-export`, qui publie
sur le même topic (titres préfixés `lmelp-mobile - `) : voir
[De Calibre à l'app mobile](calibre-vers-app-mobile.md).

Le backend stocke les fichiers audio téléchargés dans le volume `AUDIO_PATH` (voir
[Chemins des volumes](#chemins-des-volumes)).

### Frontend

```bash
# Port d'accès à l'interface web
FRONTEND_PORT=8080
```

## Variables de l'appli pap

Le service `pap` exécute l'image `ghcr.io/castorfou/lmelp-pap` (usage détaillé :
[L'appli pap en conteneur et sur le NAS](https://castorfou.github.io/lmelp-pap/user/appli-docker-nas/)).

```bash
# Port exposé sur l'hôte (l'appli écoute sur 8090 dans le conteneur)
PAP_PORT=8090

# Dossier des données de pap, monté sur /data du conteneur
PAP_PATH_HOTE=./data/pap
```

`PAP_PATH_HOTE` contient tout ce qu'écrit l'appli : `cache/` (cache des sources),
`processed/` (CSV de la liste et arbitrages), `audios/` (enregistrements rapatriés) et
`logs/`. Le conteneur tourne sous `PUID`/`PGID`, les mêmes que le backend, et reprend la
propriété de tout ce dossier à chaque démarrage : ne pas l'imbriquer dans le volume d'un
autre service, ni y placer un autre volume. Les variables internes de l'image
(`PAP_HOTE=0.0.0.0`, `PAP_PORT=8090`, `PAP_CACHE=/data/cache`,
`PAP_DONNEES=/data/processed`) gardent leurs valeurs par défaut.

pap monte aussi le dossier audio du back-office, `AUDIO_PATH` (celui que `backend` monte
sur `/app/audios`), sur `/audios-lmelp`, et le compose lui passe
`PAP_AUDIOS_LMELP=/audios-lmelp`. Quand un enregistrement est mis à disposition de lmelp,
pap le copie de `PAP_PATH_HOTE/audios/<année>/<nom>` vers `AUDIO_PATH/<année>/<nom>`,
sous le même nom, et refuse si un fichier de ce nom existe déjà. pap ne reprend pas la
propriété de ce dossier : il appartient au back-office et doit seulement être inscriptible
par `PUID`/`PGID`, les mêmes pour les deux services. `PAP_PATH_HOTE` et `AUDIO_PATH`
restent deux dossiers frères, jamais l'un dans l'autre.

Le compose fixe aussi l'accès de pap à MongoDB, sans variable à renseigner dans `.env` :

| Variable du conteneur | Valeur | Rôle |
| --- | --- | --- |
| `MONGO_URI` | `mongodb://mongo:27017` | Service `mongo` de la stack |
| `MONGO_DB` | `${MONGO_DATABASE:-masque_et_la_plume}` | Même base que le back-office |

L'appli y range son travail dans les collections `pap_*` (maturité des enregistrements,
vérification des URL des intégraux). Sans `MONGO_URI`, elle démarre quand même mais sans
maturité : pas de badge ni de filtre, et `POST /api/verifications` répond 503
`MONGO_URI absent`. `GET /api/donnees` indique `maturite_active` quand l'accès à Mongo
est en place.

pap lit aussi l'API Radio France (GraphQL, en-tête `X-Token`) avec une clé à renseigner
dans `.env` :

```bash
# Clé du compte développeur https://developers.radiofrance.fr/ (1 000 requêtes par jour)
RADIOFRANCE_API_TOKEN=
```

Avec la clé, le panneau d'écoute affiche le présentateur, les critiques et les invités de
la diffusion, et la description d'un enregistrement mis à disposition de lmelp est
composée à partir de ces données. Sans clé, pap fonctionne sans elles. Les conditions
d'utilisation de l'API interdisent de conserver ses réponses : pap ne les écrit nulle
part. La clé est un secret : elle reste dans `.env` (ou les variables de la stack
Portainer), jamais dans un fichier commité.

Le bouton **Publier** de pap commite les CSV de la liste dans un clone git, `/data/depot`
du conteneur (`PAP_DEPOT_GIT`, fixé dans l'image), soit `PAP_PATH_HOTE/depot` sur l'hôte,
puis les pousse sur la branche `main` de `castorfou/lmelp-pap`. Le push utilise un jeton
GitHub propre à pap, à renseigner dans `.env` :

```bash
# Jeton GitHub à granularité fine (contents:write sur castorfou/lmelp-pap seul)
PAP_GH_TOKEN=
```

Le compose le transmet au conteneur sous le nom `GH_TOKEN`. Pour le créer : GitHub →
*Settings* → *Developer settings* → *Fine-grained tokens* → *Generate new token* ;
*Repository access* : *Only select repositories* → `castorfou/lmelp-pap` ;
*Permissions* → *Contents* : *Read and write*, rien d'autre. Le `GH_TOKEN` de
`lmelp-export`, limité à `castorfou/lmelp-mobile`, ne convient pas. Sans jeton, l'aperçu
de la publication fonctionne mais le push est refusé. Le jeton est un secret : il reste
dans `.env` (ou les variables de la stack Portainer), jamais dans un fichier commité.

pap notifie le résultat de chaque publication (titres `pap - …`) sur le même topic ntfy
que le back-office et `lmelp-export` : le compose lui passe `NTFY_SERVER_URL` et
`NTFY_TOPIC` (section [Variables Back-Office](#variables-back-office)). Au démarrage, `docker logs
lmelp-pap` affiche une ligne `publication : vers https://github.com/castorfou/lmelp-pap.git
(main), clone /data/depot, GH_TOKEN présent, ntfy …` qui résume cette configuration sans
afficher le jeton.

Ces variables font partie de la configuration du conteneur : Watchtower ne les applique
pas. Après une mise à jour du compose, redéployer le service (`docker compose up -d pap`,
ou « Update the stack » dans Portainer).

## Variables de lmelp-streaming

Le service `streaming` exécute l'image `ghcr.io/castorfou/lmelp-streaming` (nginx). Il sert
l'audio des émissions à lmelp-mobile, sur Internet, à qui présente la clé d'écoute
(en-tête `X-Lmelp-Cle`). C'est le seul service de la stack exposé sur Internet ; la
décision est décrite dans l'ADR 0003 de back-office-lmelp.

```bash
# Port publié sur 127.0.0.1 de l'hôte (nginx écoute sur 80 dans le conteneur)
STREAMING_PORT=8082
```

- **Port** : publié sur `127.0.0.1` seulement. On n'y entre que par le reverse proxy
  (DSM sur le NAS, voir [Migration vers le NAS](migration-nas.md), étape 8), qui pose
  l'en-tête `X-Real-IP` ; le débit est limité par IP réelle.
- **Audio** : le dossier `AUDIO_PATH` du back-office (celui que `backend` monte sur
  `/app/audios`) est monté en lecture seule sur `/srv/audios`. Aucune variable
  supplémentaire.
- **Backend** : nginx joint le backend sous le nom de service `backend` (port 8000),
  résolu à chaque requête par le DNS de Docker, d'où le réseau `lmelp-network`. Seules
  deux routes y mènent : `GET /api/cle-ecoute/verifier` (vérification de la clé) et
  `POST /api/signalements`. Toute autre route `/api/…` répond `404`.
- **Réseau Docker** : lmelp-streaming ne croit `X-Real-IP` que venant de
  `172.16.0.0/12`, la plage des réseaux bridge de Docker. Si `lmelp-network` était hors
  de cette plage (`docker network inspect <projet>_lmelp-network`), la limite de débit
  s'appliquerait à tous les auditeurs ensemble, comme à une seule IP.

La page « Configuration mobile » de lmelp met dans son QR code l'adresse de
lmelp-streaming, déduite de sa propre adresse (`lmelp.` → `lmelp-streaming.`) : le nom
d'hôte du reverse proxy doit suivre cette règle.

## Chemins des volumes

Ces variables définissent où les données sont stockées sur l'hôte.

```bash
# Répertoire racine des données
DATA_PATH=./data

# Données MongoDB
MONGO_DATA_PATH=./data/mongodb

# Backups MongoDB
BACKUP_PATH=./data/backups

# Fichiers audio LMELP (téléchargés par le backend)
AUDIO_PATH=./data/audios

# Logs MongoDB (mongod.log, backup.log, logrotate.log)
MONGO_LOG_PATH=./data/mongodb-logs

# Cache Babelio (persisté entre redéploiements)
BABELIO_CACHE_PATH=./data/cache/babelio

# Données de l'appli pap (cache, processed, audios, logs)
PAP_PATH_HOTE=./data/pap

# Clé SSH PGX historique (ancienne application Streamlit, surveillée par le watchdog)
PGX_KEYS_PATH=./data/pgx-keys

# Clé SSH dédiée PGX du backend (persistée entre redéploiements)
PGX_BACKEND_KEYS_PATH=./data/pgx-keys-backend

# Log de la boucle de publication de lmelp-export (publish-data-release.log)
LMELP_EXPORT_LOG_PATH=./data/logs/lmelp-export

# État ok/échec de la boucle de publication de lmelp-export (last_status)
LMELP_EXPORT_STATE_PATH=./data/logs/lmelp-export-state
```

**Note sur les logs** :
- `LMELP_EXPORT_LOG_PATH` est monté sur `/var/log` du container `lmelp-export`
- `LMELP_EXPORT_STATE_PATH` est monté sur `/var/lib/lmelp-export` du container `lmelp-export`
- `MONGO_LOG_PATH` est monté dans le container MongoDB pour tous les logs MongoDB (serveur, backup, rotation)
- Les logs Docker (stdout/stderr) sont gérés par Docker et accessibles via `docker compose logs`
- Configuration de rotation : 10MB max par fichier, 3 fichiers conservés
- ⚠️ `MONGO_LOG_PATH` ne doit **jamais** être imbriqué dans le volume d'un autre
  service (ni l'inverse) : un service qui chowne récursivement son propre volume au
  démarrage (utilisateur non-root configurable) écraserait l'ownership `mongodb` des
  logs MongoDB

**⚠️ Important pour Portainer** : Sur Portainer, utilisez **toujours des chemins absolus** pour les volumes. Les chemins relatifs sont interprétés depuis le répertoire de travail de Portainer (`/data/compose/X/`) et non depuis votre repository Git.

**Chemins personnalisés** :

Vous pouvez utiliser des chemins absolus pour stocker les données ailleurs :

```bash
# Exemple : stocker sur un disque dédié
MONGO_DATA_PATH=/mnt/storage/lmelp/mongodb
BACKUP_PATH=/mnt/storage/lmelp/backups
AUDIO_PATH=/mnt/storage/lmelp/audios
MONGO_LOG_PATH=/mnt/storage/lmelp/mongodb-logs
BABELIO_CACHE_PATH=/mnt/storage/lmelp/cache/babelio
PGX_KEYS_PATH=/mnt/storage/lmelp/pgx-keys
PGX_BACKEND_KEYS_PATH=/mnt/storage/lmelp/pgx-keys-backend
LMELP_EXPORT_LOG_PATH=/mnt/storage/lmelp/logs/lmelp-export
PAP_PATH_HOTE=/mnt/storage/lmelp/pap
```

**Important** : Créer les répertoires avant de démarrer la stack :

```bash
mkdir -p /mnt/storage/lmelp/{mongodb,backups,audios,logs/lmelp-export,mongodb-logs,cache/babelio,pgx-keys,pgx-keys-backend,pap}
chmod -R 755 /mnt/storage/lmelp
```

Le conteneur MongoDB chowne automatiquement `mongodb-logs` et `backups` vers l'utilisateur
`mongodb` (UID 999) à chaque démarrage — aucune commande `chown` manuelle n'est nécessaire pour
ces deux répertoires.

## Configuration des backups

### Rétention des backups

```bash
# Nombre de semaines de rétention des backups
BACKUP_RETENTION_WEEKS=7
```

Les backups plus anciens que cette durée seront automatiquement supprimés lors de chaque nouveau backup.

### Planification des backups

La planification est gérée automatiquement par le conteneur MongoDB (via anacron) et le script de backup.

- **Vérification** : Quotidienne (et à chaque démarrage)
- **Exécution** : Uniquement si le dernier backup a plus de 7 jours

Pour plus de détails sur le fonctionnement et comment forcer un backup, voir la [documentation Backups & Restauration](backup-restore.md).


## Validation de la configuration

Après modification du fichier `.env`, valider la configuration :

```bash
# Vérifier que toutes les variables sont définies
docker compose config

# Tester la syntaxe YAML
docker compose config --quiet && echo "Configuration OK" || echo "Erreur de configuration"
```

## Appliquer les modifications

Pour appliquer les changements de configuration :

```bash
# Redémarrer les services affectés
docker compose up -d

# Ou forcer la recréation de tous les containers
docker compose up -d --force-recreate
```

## Sécurité

### Protection du fichier .env

Le fichier `.env` contient des informations sensibles (clés API). **Ne jamais le committer dans Git**.

```bash
# Vérifier que .env est dans .gitignore
cat .gitignore | grep .env

# S'assurer que les permissions sont restrictives
chmod 600 .env
```

### Rotation des clés API

Changer régulièrement vos clés API et mettre à jour le fichier `.env` :

```bash
# Éditer .env avec les nouvelles clés
nano .env

# Redémarrer les services pour prendre en compte les nouvelles clés
docker compose up -d backend
```

## Exemples de configurations

### Configuration minimale (développement local)

```bash
# MongoDB
MONGO_PORT=27018
MONGO_DATABASE=masque_et_la_plume

# LLM (une seule clé suffit pour tester)
GEMINI_API_KEY=your_key_here

# Chemins par défaut (optionnel, valeurs par défaut dans docker-compose.yml)
MONGO_DATA_PATH=./data/mongodb
BACKUP_PATH=./data/backups
AUDIO_PATH=./data/audios
MONGO_LOG_PATH=./data/mongodb-logs
```

### Configuration production (NAS)

```bash
# MongoDB
MONGO_PORT=27018
MONGO_DATABASE=masque_et_la_plume

# LLM (plusieurs clés pour redondance)
GEMINI_API_KEY=your_gemini_key
OPENAI_API_KEY=your_openai_key

# Chemins sur volumes dédiés (absolus requis pour Portainer)
MONGO_DATA_PATH=/volume1/lmelp/mongodb
BACKUP_PATH=/volume1/lmelp/backups
AUDIO_PATH=/volume1/lmelp/audios
MONGO_LOG_PATH=/volume1/lmelp/mongodb-logs

# Backup avec rétention longue
BACKUP_RETENTION_WEEKS=12
```

## Prochaines étapes

- [Gestion des backups](backup-restore.md) : Sauvegarder et restaurer vos données
- [Déploiement Portainer](portainer.md) : Utiliser l'interface graphique
