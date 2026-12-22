# Guía de despliegue: bodega → GitHub + Supabase + Railway

## 1. Subir el proyecto a GitHub
Desde la carpeta `Proyecto-Bodega-Viviana`:

```bash
git init
git add .
git commit -m "Versión inicial bodega (Django + Supabase + Railway)"
git branch -M main
git remote add origin https://github.com/TU-USUARIO/TU-REPO.git
git push -u origin main
```

*(El archivo `.gitignore` ya evita subir `db.sqlite3`, `.env`, `__pycache__` y `staticfiles`.)*

---

## 2. Crear la base de datos en Supabase
1. Entra a [supabase.com](https://supabase.com) y crea un proyecto nuevo.
2. Ve a **Project Settings → Database → Connection string → URI**.
3. Selecciona **Session pooler** (puerto `5432`, recomendado para Django + `psycopg_pool`).
4. Copia la URI y reemplaza `[YOUR-PASSWORD]` por la contraseña real de tu base:
   ```
   postgresql://postgres.TU_REF:TU_PASSWORD@aws-0-REGION.pooler.supabase.com:5432/postgres?sslmode=require
   ```

---

## 3. Desplegar en Railway
1. En tu panel de Railway, pulsa **`+ New` → `GitHub Repo`** y selecciona tu repositorio.
2. Ve a la pestaña **Variables** del servicio y agrega:
   - `DJANGO_SECRET_KEY` = una clave aleatoria larga (puedes generarla con Python).
   - `DJANGO_DEBUG` = `False`
   - `DATABASE_URL` = la URI de Supabase del paso 2.
   - *(Opcional)* `BODEGA_NOMBRE`, `BODEGA_CIUDAD`, `BODEGA_TELEFONO`, `BODEGA_DIRECCION`.
3. En **Settings → Networking**, pulsa **Generate Domain** para obtener tu URL `https://...up.railway.app`.
   - `config/settings.py` lee automáticamente `RAILWAY_PUBLIC_DOMAIN` para `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS`.
4. Railway leerá automáticamente `railway.json` y `Procfile`:
   - Ejecuta `migrate --no-input`
   - Ejecuta `collectstatic --no-input` (servido con WhiteNoise)
   - Arranca Gunicorn con healthcheck en `/salud/`.

---

## 4. Cargar roles y usuarios iniciales en Supabase
Una vez desplegado, desde la **CLI de Railway** o en tu terminal apuntando a `DATABASE_URL`:

```bash
python manage.py cargar_demo
```

Esto crea los roles **Administrador** y **Vendedor**, los usuarios demo (`admin` / `admin123`, `vendedor` / `vendedor123`) y el catálogo inicial. **Cambia la contraseña de `admin` apenas entres en producción.**
