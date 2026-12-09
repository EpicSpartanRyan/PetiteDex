# Auth — JWT + login social (Google, Facebook)

PetiteDex usa login social (OAuth2, Authorization Code) + JWT propio. No
hay registro con contraseña ni login con contraseña: las cuentas se crean
al entrar con un proveedor, y el JWT es solo la sesión.

## Qué necesita el usuario para entrar de verdad

Todo son variables de entorno (ver `.env.template`). Ningún secreto va al
repo.

1. **Secreto JWT** (obligatorio para que `/auth/*` funcione):
   `PETITEDEX_JWT_SECRET`, generado con `openssl rand -hex 32`. Sin él, la
   app arranca igual pero las rutas de auth responden 503.
2. **Google**: en console.cloud.google.com → APIs & Services → Credentials
   → crear "OAuth client ID" (tipo Web application). Authorized redirect
   URI (local): `http://localhost:8000/auth/callback/google`; en
   producción, `https://<dominio>/auth/callback/google`. Copiar el client
   ID y el client secret a `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`.
3. **Facebook**: en developers.facebook.com → crear app → añadir el
   producto "Facebook Login" → en "Valid OAuth Redirect URIs" poner
   `http://localhost:8000/auth/callback/facebook` (y la de producción).
   Copiar el App ID y el App secret a `FACEBOOK_CLIENT_ID` /
   `FACEBOOK_CLIENT_SECRET`.
   - El login básico (`public_profile`) no necesita revisión. El **email
     necesita el permiso `email` + App Review** para usuarios que no sean
     admin/desarrollador/tester de la app: sin él, Facebook no devuelve
     email y el callback responde 400. Para probar en local, añadir la
     cuenta como tester de la app.
   - `FACEBOOK_GRAPH_VERSION` (default `v25.0`): Meta retira cada versión
     en ~2 años; si el login empieza a fallar con error de versión, subir
     este valor al vigente en developers.facebook.com/docs/graph-api/.

## El flujo

- `GET /auth/login/{provider}` → redirige al proveedor (con `state`
  anti-CSRF en cookie httpOnly de 10 minutos).
- `GET /auth/callback/{provider}` → intercambia el código, pide el perfil
  al proveedor, enlaza o crea el usuario, emite el JWT en cookie httpOnly
  y redirige a `/`.
- `GET /auth/me` → el usuario logueado (o 401). Acepta la cookie de sesión
  o el header `Authorization: Bearer <token>`.
- `POST /auth/logout` → borra la cookie de sesión.

Access token: HS256, 60 minutos (`PETITEDEX_JWT_EXPIRY_MINUTES`). **No
hay refresh tokens en v1**: al expirar, el usuario vuelve a entrar por el
proveedor.

Una cuenta por email verificado: si ya existe un usuario con el email del
proveedor (una cuenta demo, o de otro proveedor), el login social se enlaza
a esa cuenta en vez de crear un duplicado. El username de una cuenta nueva
sale del nombre del perfil y se uniquifica (`ada`, `ada-2`, ...).

## Dónde vive cada pieza (FCIS + inyección de dependencias)

- **Core puro** (`app/core/auth.py`): claims, expiración, mapeo del perfil
  del proveedor a identidad, verificación del `state`, sugerencia de
  username. Sin I/O, sin reloj, sin secretos. También define los puertos
  (interfaces): `TokenService` y `OAuthProvider`.
- **Shell** (`app/services/`): `JoseTokenService` (firma/verifica con
  python-jose; el secreto entra por constructor), `AuthlibOAuthProvider`
  (el cliente Authlib se construye nuevo en cada llamada desde la config
  recibida; nunca se comparte entre peticiones porque guarda el token),
  `find_or_create_user` (una transacción).
- **Composition root** (`app/services/auth_graph.py`, ensamblado en
  `app/main.py` al importar): lee el entorno una vez y construye el grafo
  (`AuthGraph`: token service + proveedores configurados). Se construye al
  importar — no en `lifespan` — porque el entrypoint de Vercel corre con
  `lifespan="off"`.
- **Seams de inyección** (`app/dependencies/auth.py`): `TokenServiceDep`,
  `ProvidersDep`, `CurrentUserDep` (alias `Annotated[..., Depends(...)]`,
  como el `SessionDep` del repo). Los tests inyectan fakes por
  `app.dependency_overrides` con el mismo mecanismo.
- **Rutas** (`app/routes/auth.py`): solo juntan, parsean en el borde y
  actúan. Ninguna ruta construye un cliente ni lee el entorno.

## Añadir otro proveedor

1. Una entrada en el registro (`_provider_configs` en
   `app/services/auth_graph.py` + su constructor en
   `app/services/oauth_providers.py`): authorize/token/userinfo URLs,
   scope y los nombres de campo del perfil (`subject_field`,
   `email_field`, `name_field`).
2. Sus `*_CLIENT_ID` / `*_CLIENT_SECRET` en el entorno.
3. Su redirect URI en el panel del proveedor:
   `http://localhost:8000/auth/callback/<nombre>`.

El core y las rutas no cambian.

## Límites conocidos (v1)

- El `id_token` no se valida: el perfil viene del endpoint userinfo del
  proveedor, pedido con el access token obtenido por code exchange sobre
  TLS. Validar el `id_token` es un endurecimiento futuro, no un agujero:
  no se confía en ningún claim del `id_token`.
- Facebook sin email (falta el permiso o la App Review) → 400 en el
  callback. Google siempre devuelve email con el scope `openid email`.
- La cookie de sesión lleva `secure` según `PETITEDEX_COOKIE_SECURE`
  (default `false` para desarrollo local por http; en `true` en
  producción con https).
