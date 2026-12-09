# FastVercel

Un FastAPI mínimo con SQLite, listo para desplegar en Vercel como serverless function y para correr en local con uvicorn. Nació como una poda del stack Mix: fuera todo lo de IA, workers, brokers y servicios externos. Queda solo la API.

## Qué hay

- `GET /` — saludo.
- CRUD de usuarios en `/users` (crear, listar, leer, actualizar, borrar), con esquemas Pydantic como frontera de parseo y SQLModel para la persistencia.

## Correr en local

```bash
uv sync --extra dev
cd app
uvicorn main:app --reload
```

Abrir http://127.0.0.1:8000/docs para la documentación interactiva.

Los tests van con `pytest` desde la raíz del repo.

## Desplegar en Vercel

El repo ya trae `api/index.py` (adaptador Mangum), `vercel.json` y `requirements.txt`. Solo hay que importar el repo en Vercel y poner la variable de entorno:

```
DATABASE_URL=sqlite:////tmp/fastvercel.db
```

## Nota sobre SQLite

En local la base vive en `./fastvercel.db`. En Vercel el sistema de archivos es de solo lectura salvo `/tmp`, así que el archivo vive ahí y los datos son efímeros: se resetean con cada cold start. Para empezar y probar está bien; cuando se quiera persistencia, el paso es Turso (SQLite en la nube), que solo exige cambiar `DATABASE_URL` y el driver, no el código.

## Estructura

```
fastvercel/
├── api/index.py            # Adaptador Mangum para Vercel
├── app/
│   ├── main.py             # App FastAPI
│   ├── models/user.py
│   ├── routes/users.py
│   └── dependencies/
│       └── database.py     # SQLite por DATABASE_URL
├── tests/test_users_api.py
├── pyproject.toml
├── requirements.txt
├── vercel.json
├── .env.template
└── README.md
```
