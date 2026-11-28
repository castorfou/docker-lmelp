# Issue #105 : mise en service de lmelp-streaming

## Contexte

back-office-lmelp#427 (tranche 8, #438) et ADR 0003 de back-office-lmelp : un conteneur
nginx, `ghcr.io/castorfou/lmelp-streaming`, sert l'audio des émissions à lmelp-mobile sur
Internet, derrière la clé d'écoute (`X-Lmelp-Cle`). L'image est publiée et ajoutée à
Watchtower par la CI de back-office-lmelp.

## Modifications

- `docker-compose.yml` : service `streaming` (`lmelp-streaming`), port
  `127.0.0.1:${STREAMING_PORT:-8082}:80`, `AUDIO_PATH` en lecture seule sur
  `/srv/audios`, `depends_on: backend`, `lmelp-network`, label Watchtower.
- `.env.example`, `.env.nas.example` : `STREAMING_PORT=8082` (8000, 8081, 8085, 8090
  pris sur le NAS).
- Docs : `configuration.md` (« Variables de lmelp-streaming »), `migration-nas.md`
  (étape 8 : règle DSM profil Internet + `X-Real-IP = $remote_addr` ; étape 9 :
  vérifications réseau et curl), README, `installation.md`.
- Tests : `TestStreamingService`, `TestStreamingDocumentation`.

## Points saillants

- Seul service exposé sur Internet ; publié sur loopback pour forcer le passage par le
  reverse proxy, qui fournit l'IP réelle (limite de débit par IP).
- lmelp-streaming ne croit `X-Real-IP` que depuis `172.16.0.0/12` : vérifier le
  `Subnet` de `lmelp-network` sur le NAS.
- Le nom d'hôte DSM doit être `lmelp-streaming.` + domaine de lmelp : la page
  « Configuration mobile » en déduit l'URL du QR code.
- Volume `AUDIO_PATH` en `:ro`, aucun chown : pas de risque d'imbrication (règle #51).
- Écosystème : la page de lmelp-mobile est à mettre à jour (lmelp-mobile#196).
