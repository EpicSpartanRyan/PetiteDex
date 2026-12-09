# AGENTS.md — FastVercel

FastAPI + SQLite, listo para Vercel. Minimal: the app is one service, one
database file, and nothing the user did not ask for.

## Environment

- VS Code in the devcontainer (Python 3.12, uv, Node 22, Starship).
- Cline (`saoudrizwan.claude-dev`) is the coding agent.
- Cline talks to local Ollama at `http://host.docker.internal:11434` inside
  the container, not `localhost`.
- Plan model: `qwen4` (Qwen4-35B-A3B), chosen by the user; whether it works
  as an interactive Plan model is still the user's open decision. Act model:
  `mellum-cline`.
- Node 22 is installed as a devcontainer feature: `npx skills install` and
  the Blackbox MCP server need it.

## Agent skills

- Skills live in `./.agents/skills/`, installed from the committed
  `skills-lock.json` (25 skills). `.agents/` is gitignored. Restore with
  `npx skills install`, or the "Skills and MCP Servers: Install" task.
- The 25 skills: `functional-core-imperative-shell` (the architecture skill,
  see below); `tdd`, `diagnosing-bugs`, `code-review`, `implement`;
  `verification-before-completion`, `writing-plans`; `investigate-first`,
  `safe-refactor`, `surgical-patch`, `caveman-commit`, `caveman-review`;
  the frontend animation skills `gsap-core`, `gsap-timeline`,
  `gsap-scrolltrigger`, `gsap-plugins`, `gsap-utils`, `gsap-react`,
  `gsap-performance`, `gsap-frameworks`, `animejs`, `motion-framer`,
  `lottie-animations`, `motion-director`, `web-motion-auditor`.
- Read a skill's `SKILL.md` before using it. The skill file is the
  instruction.

## Architecture: functional core, imperative shell

- The pure core computes the next state as a pure value; the shell performs
  effects and commits atomically.
- Parse at the boundary: Pydantic models validate every input; the core
  never sees raw dicts.
- SQLite access, HTTP, and the filesystem live in the shell, never in the
  core.
- Atomicity lives in the shell: one atomic step covers one value;
  multi-value changes need a transaction.
- See the skill: `skills/functional-core-imperative-shell/SKILL.md`
  (67 concepts).

## Templates

- Jinja2 renders the pages, from `app/templates/`; the routes live in
  `app/routes/pages.py`.
- `GET /` is the welcome page: it shows the stack (backend and frontend
  libraries) Django-style, with the frontend libraries loaded from
  their CDNs and each driving one visible effect.
- The welcome page has light and dark palettes as CSS variables in
  `app/templates/index.html` (light: rose `#FAF6F6` / `#EFE0E3` /
  `#9D4E5E` / `#C98A96` / `#332326`; dark: violet `#0B0A14` / `#1C1A2E` /
  `#8B7CF6` / `#5B5BD6` / `#EDEDF7`), a toggle in the top bar that shows
  the active mode and persists it in `localStorage`, and FastAPI Cloud /
  Vercel deploy buttons below the stack. Backend and Frontend sit side
  by side in two columns (one column on narrow screens); every stack
  card links to its library's GitHub repo (the `repo` field in
  `app/routes/pages.py`); the Lottie check is recolored to the active
  theme (greens to primary, orange stars to secondary) and plays once,
  replaying on theme change.
- The frontend versions are pinned in `app/routes/pages.py`; the backend
  versions are read from the installed packages at runtime.
- htmx (2.0.11, CDN) drives the interactive users demo at `GET /usuarios`:
  the page and its row fragments live in `app/routes/users_pages.py` and
  `app/templates/usuarios.html` plus the `_user_row*.html` partials. The
  JSON API at `/users` is a separate presentation over the same store.

## Recipes

- Phase 1 of the PetiteDex reskin: the recipe book lives in
  `app/models/recipe.py` (recipes, slots, ingredients, pools, neighbors),
  `app/core/recipes.py` (pure: seed parsing, slug/level normalization,
  list filtering, facet counts), `app/services/seed_recipes.py` (shell:
  reads `app/data/recipes_seed.json` once and inserts it in one
  transaction), and `app/routes/recipes.py` (shell: `GET /recipes` with
  `q` / `quality` / `category` / `method`, `GET /recipes/{slug}`).
- The seed holds 153 recipes, 463 ingredients, 107 pools, 421 slots and
  151 neighbor reactions, all game facts from the public inline data of
  the original guide. No prose, images or models were copied, and no
  disallowed fragment was fetched.
- New seams: `GET /recipes` and `GET /recipes/{slug}` (404 page when the
  slug is unknown). Test at the public endpoint, never at internals.
- Dish art is original illustration, one per cooking method, in
  `app/static/img/method-<slug>.webp`, served at `/static`; each card
  shows the whole illustration in a rectangular frame. Per-dish art lives in
  `app/static/img/dish-<recipe-slug>.webp` and the card/detail `<img>`
  tries it first, falling back to the method image with `onerror` when
  the file does not exist yet. The sidebar nav items each carry a
  small original Lottie icon (`app/static/lottie/<name>.json`, local
  files, loaded with the lottie-web already in `FRONTEND`); the icon
  on the active item turns white via a CSS filter. Nav row styles are
  scoped to `.nav > li > span`, never a bare `.nav span`, so the nested
  `.nav-label` / `.nav-icon` spans keep their own sizing (a bare rule
  once squeezed the 24px icon to a 0px content box and hid it). The
  filter rows are collapsible: collapsed, the effect chips and the
  unlock segments show only the active control, and the selects show
  only the ones with a non-default value (`is-default` marks the
  rest); hovering —or focusing a control in— the row expands it with
  a 200ms transition (max-width, opacity, padding, gap), like the
  member list in the Discord theme. The 'Más filtros' button opens a second panel below the toolbar with a cooking-level select (Lv. 1-9, Free cooking), a sort select (catalog order, name A–Z, highest energy, lowest level) and a Reset button; the main filters row stays visible. The panel renders open when a level or a non-default sort is active. Reset clears only the level and the sort, keeps the other filters, and leaves the panel open (the form submits to `/recipes#more-filters`). Level "free" is the URL value for the "Free cooking" recipes; the lowest-level sort puts 1-9 first, then Free cooking, then the recipes without a level. The selects apply on change (the form submits when a select changes); the Filtrar button stays as a fallback. The pages are bilingual (es/en) via
  `app/core/i18n.py`; the sidebar language select stores the choice in
  the `petitedex-lang` cookie.

## Auth

- Social login (Google, Facebook) + JWT, in `app/core/auth.py` (pure:
  claims, expiry, profile mapping, state check; the `TokenService` and
  `OAuthProvider` ports), `app/services/tokens.py` (python-jose HS256),
  `app/services/oauth_providers.py` (Authlib adapter + provider registry),
  `app/services/auth_graph.py` (composition root, built in `main.py` at
  import time), `app/services/auth_users.py` (one-transaction link/create),
  `app/dependencies/auth.py` (the `TokenServiceDep` / `ProvidersDep` /
  `CurrentUserDep` seams) and `app/routes/auth.py` (`/auth/login`,
  `/auth/callback`, `/auth/me`, `/auth/logout`). Full setup in
  `AUTH_SETUP.md`.
- The token service receives its secret by constructor; the OAuth clients
  arrive injected and are never built inside a handler. A provider is a
  config entry, not code.
- Access tokens live 60 minutes; no refresh tokens in v1. The session
  travels in the httpOnly `petitedex_session` cookie, with the
  `Authorization: Bearer` header as fallback.
- The `users` table carries nullable `provider` and `provider_subject`;
  the startup wiring adds the columns to an existing dev database. Password
  handling is untouched: social accounts store a random placeholder
  password, and the app has no password-login route.
- Without `PETITEDEX_JWT_SECRET`, auth stays off and the auth routes
  answer 503/404; the rest of the app works as before.

- Four servers, in the versioned `.vscode/cline_mcp_settings.json`,
  installed by the "MCP: Install Servers" task (it copies the file to
  `~/.cline/data/settings/` only when the destination does not exist).
- `blackbox`: diagnostics and debugging. The extension
  (`akash-cx.blackbox-debug`) keeps a launcher at
  `~/.blackbox/blackbox-mcp.js` once it has run in a window — the MCP
  server needs that file, so open the workspace in VS Code first.
- `semgrep`: static analysis and security scanning.
- `code-review-graph`: the code graph — minimal context, callers, impact
  radius, change detection.
- `semble`: semantic code search.
- DebugMCP is deliberately absent: the user dropped it (it always reported
  errors). Blackbox covers diagnostics and debugging.

## Diagnostics and debugging

- `workspace_get_diagnostics` (blackbox) is the source for errors in the
  code. Call it before running code, running tests, or starting the server,
  and again after editing. See `.clinerules/diagnostics.md`.
- Debug logic errors under the debugger with Blackbox (`debug_start`,
  breakpoints, variables, expressions). See `.clinerules/debugging.md`.

## Testing

- Tests run with pytest: the "FastVercel: Test" task (`pytest tests/ -v`).
- Seams (public interfaces where tests observe behavior): `GET /` and the
  users CRUD endpoints (`POST /users`, `GET /users`, `GET /users/{id}`,
  `PATCH /users/{id}`, `DELETE /users/{id}`). Test at the public endpoint,
  never at internals. New public entry points become seams automatically.
- Before a build, test, or run task, call `workspace_get_diagnostics`
  first and fix what it reports.
- Verify a change against the live server: start it with the
  "FastVercel: Start Server" task (uvicorn on port 8000) and curl the
  endpoint — show the response. A passing test suite alone is not the
  verification; the running server is.

## Verification

- Before finishing work: `ty check` in `app/`, the test task, and a
  `semgrep_scan` of the changed files. Fix what they report; hand over
  work with no known errors.
- Measure before claiming: run the command and quote its output; label
  unmeasured numbers as estimates and say how to measure them.

## Tasks

- Work matching a VS Code task goes through the task (Terminal → Run
  Task), not by retyping the command. See `.clinerules/tasks.md`.
- Find code with the code graph (`get_minimal_context_tool`,
  `query_graph_tool`) and Semble (`search`) instead of grepping the tree
  by hand.

## Rules for rules

- Keep rules general; do not hardcode over-specific cases. When a rule
  fails, fix the rule; do not add a case-level patch.
- Use aggressive, positive wording; avoid "no" and negatives where
  possible.
- Write "the user", never a name.
