# calendint-mcp

Serveur **Model Context Protocol (MCP)** en Python (géré avec `uv`) pour **Calend'INT** (`https://cal.minet.net/`).

Le projet est **100 % portable** : aucun chemin absolu codé en dur, aucune dépendance locale — vous pouvez copier le dossier ou cloner le dépôt sur n'importe quelle machine et le lancer directement avec `uv`.

## Modes de fonctionnement (connecté / non connecté)

Le serveur fonctionne immédiatement **sans compte** et bascule automatiquement en mode authentifié dès qu'une session ou des identifiants sont fournis.

### Mode public (non connecté, par défaut)

Aucune configuration requise. Accès en lecture seule aux endpoints publics :
- Événements publics : `list_events`, `get_event`
- Organisations publiques : `list_organizations`, `get_organization`, `get_organization_events`, `get_organization_members`, `get_organization_links`, `can_edit_organization`
- Liens publics d'utilisateur : `list_user_links`
- Liens courts / ICS / système : `visit_short_link`, `export_user_calendar_ics`, `get_vapid_public_key`, `get_api_info`, `get_api_status`

Les outils réservés aux utilisateurs connectés renvoient une erreur claire (`HTTP 401`) tant que vous n'êtes pas authentifié.

### Mode connecté (authentifié CAMPUS CAS / JWT)

Trois méthodes au choix (aucun mot de passe n'est jamais écrit sur le disque) :

1. **Fenêtre locale sécurisée (recommandé)** — le mot de passe est saisi directement dans une fenêtre locale (`tkinter`) ou dans le terminal et envoyé au CAS sans jamais passer par l'IA. Seul le JWT est enregistré localement dans `.calendint_session.json` :
   ```bash
   uv run calendint-mcp login            # fenêtre graphique
   uv run calendint-mcp login --console  # dans le terminal
   uv run calendint-mcp status           # vérifier la session locale
   uv run calendint-mcp logout           # supprimer la session locale
   ```
   Ou à chaud depuis un client MCP via l'outil `auth_login_window()`.

2. **Variables d'environnement / fichier `.env`** (copiez `.env.example` en `.env`) :
   - `CALENDINT_TOKEN` : JWT récupéré dans le navigateur (`localStorage.getItem('auth_token')`), **ou**
   - `CALENDINT_USERNAME` + `CALENDINT_PASSWORD` (accepte aussi `CAS_USERNAME`/`CAS_PASSWORD` ou `LOGIN`/`PASSWORD`).

3. **Outils MCP d'authentification à chaud** :
   - `auth_status()` : état de la session sans jamais exposer le token ni le mot de passe
   - `auth_login(username, password, save_session=True)` : connexion CAMPUS CAS
   - `auth_set_token(token, save_session=True)` : connexion par JWT direct
   - `auth_logout(clear_saved_session=True)` : retour au mode public

> Si un token sauvegardé expire, le serveur ré-authentifie automatiquement si les identifiants CAS sont en mémoire ; sinon il nettoie la session expirée et repasse en mode public pour les endpoints publics.

## Installation et utilisation locale

Prérequis : Python 3.11+ et [`uv`](https://docs.astral.sh/uv/).

```bash
cd calendintMCP
uv sync

# Optionnel : copier .env.example vers .env si vous voulez configurer des variables
cp .env.example .env

# Lancer le serveur (stdio par défaut)
uv run calendint-mcp
```

Autres transports disponibles :

```bash
uv run calendint-mcp --transport stdio
uv run calendint-mcp --transport streamable-http
uv run calendint-mcp --transport sse
```

Ou directement via `uvx` depuis le dépôt Git :

```bash
uvx --from git+https://github.com/Flotealy/calendintMCP.git calendint-mcp
```

## Configuration dans un client MCP

Remplacez `/path/to/calendintMCP` par le dossier où vous avez copié ou cloné le projet sur la machine cible.

### Mode public (non connecté)

```json
{
  "mcpServers": {
    "calendint": {
      "command": "uv",
      "args": [
        "--directory",
        "/path/to/calendintMCP",
        "run",
        "calendint-mcp"
      ]
    }
  }
}
```

### Mode connecté (via variables d'environnement ou JWT)

```json
{
  "mcpServers": {
    "calendint": {
      "command": "uv",
      "args": [
        "--directory",
        "/path/to/calendintMCP",
        "run",
        "calendint-mcp"
      ],
      "env": {
        "CALENDINT_BASE_URL": "https://cal.minet.net",
        "CALENDINT_TOKEN": "votre_jwt_optionnel"
      }
    }
  }
}
```

*(Vous pouvez également remplacer `CALENDINT_TOKEN` par `CALENDINT_USERNAME` / `CALENDINT_PASSWORD`, ou laisser `env` vide et lancer `uv run calendint-mcp login` dans le dossier du projet.)*

## Catégories d'outils MCP (126 outils)

- **Auth & Système (12)** : `auth_status`, `auth_login`, `auth_set_token`, `auth_login_window`, `auth_logout`, `get_api_info`, `get_api_status`, `get_me`, `update_my_contact`, `list_changelogs`, `list_unseen_changelogs`, `mark_changelog_seen`
- **Événements (18)** : listing, détails, création, modification, suppression, mes événements, brouillons, export, détection de chevauchements, modération (`approve`/`reject`/`reset-status`), réactions
- **Organisations (24)** : listing, détails, événements, membres, liens, `can_edit`, création/édition/suppression, gestion des membres, visibilité par année, passation, images
- **Groupes & Tags (13)** : CRUD complet des groupes/membres et des tags + auto-approbation
- **Abonnements, Calendrier ICS, Liens courts, Uploads & Notifications (17)** : abonnements org/tag/all, clé ICS sécurisée et export `.ics`, liens courts, upload image/vidéo, clé VAPID publique
- **Utilisateurs (14)** : profils, organisations/groupes/adhésions, liens personnels et publics, recherche, invitation
- **HelloAsso (28)** : formulaires de paiement, billetteries, entrées, validation de billets, recherche/résolution de participants, entrées manuelles, exports

Les endpoints destructifs de super-administration, le cron interne et l'écriture de secrets HelloAsso (`PUT /helloasso/credentials/{org_id}`, `POST /admin/housekeeping`, `POST /admin/ldap/sync`, `DELETE /users/{user_id}`, `PUT /users/{user_id}/superadmin`, `GET /notifications/cron`) sont volontairement exclus.

## Développement et tests

```bash
uv sync
uv run ruff check src/ tests/
uv run pytest -v
```

Les tests unitaires utilisent `httpx.MockTransport` et ne modifient jamais le serveur distant. Les tests d'intégration (`tests/test_live_integration.py`) sont strictement en lecture seule.
