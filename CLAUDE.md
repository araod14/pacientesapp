# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A single-file Flask + SQLite web app for registering rescued patients ("pacientes rescatados") at a hospital, organized by category, with optional photos, search, and duplicate control. It is designed to be run by non-technical staff (double-click `INICIAR.bat` on Windows) and shared over a local network so multiple machines edit the same patient list. All user-facing text and most identifiers are in Spanish.

## Run / develop

Local (no Docker):

```bash
pip install flask          # only dependency (requirements.txt)
python app.py              # serves on http://0.0.0.0:5000
```

Docker (data persists via host-mounted volumes):

```bash
make up      # docker compose up -d --build  → http://localhost:5000
make down    # stop and remove the container
make logs    # follow container logs
```

The `Makefile` is the command entry point (`make` / `make help` lists everything: `run`, `install`, `up`/`down`/`restart`/`logs`/`ps`/`shell`, `backup`, `clean`). `docker-compose.yml` bind-mounts `pacientes.db` and `fotos/` into the container so data lives on the host. There is no build step for the code itself, no test suite, and no linter configured.

On startup `app.py` prints both `localhost` and the detected LAN IP; the LAN URL is the one shared with other machines on the same wifi. `INICIAR.bat` is the Windows one-click launcher (installs flask, then runs `app.py`).

To reset to an empty database, delete `pacientes.db` — it is recreated by `init_db()` on next start. `make backup` snapshots `pacientes.db` to a timestamped `pacientes_respaldo_*.db`.

The UI is mobile-first responsive (the database holds hundreds of patients loaded from external hospital lists, and families browse it from phones): 16px inputs to avoid iOS zoom, 44px tap targets, horizontally scrolling category tabs, a full-screen add/edit form on small screens. Keep these when touching the CSS media queries in `HTML_TPL`.

## Architecture

Everything lives in `app.py` (~430 lines). There are no templates, static files, or modules — HTML, CSS, and JS are all inline in `app.py`.

- **Database**: SQLite at `pacientes.db`. Single table `pacientes` (id, hospital, categoria, nombre, apellido, cedula, rescate, foto, **edad, telefono, rep_nombre, rep_cedula, rep_telefono**). `db()` lazily opens a per-request connection stored on Flask's `g` and closed in `teardown_appcontext`. `init_db()` runs once at startup under `__main__`, so importing the module without running it will not create the schema. `init_db()` also runs a lightweight migration: it reads `PRAGMA table_info` and `ALTER TABLE ... ADD COLUMN` for any missing column — this is how new fields (edad, telefono, reporter fields) were added without dropping existing data. **Add new columns here, and to that migration list.**
- **Rendering**: One big `HTML_TPL` string formatted with `.format()`. Because it's a `.format` template, every literal `{` / `}` in the inline CSS/JS is doubled (`{{` / `}}`) — keep that escaping when editing the template. `pagina()` builds the tabs, cards, and notices and fills the template.
- **Escaping**: User input is HTML-escaped manually via `esc()` before interpolation (there is no Jinja autoescaping). When adding any field that gets rendered, pass it through `esc()`. `sql_to_js()` separately escapes patient data for the inline edit-form JS object.
- **Categories**: The `CATS` dict (ninos / mujeres / hombres / mayores) is the single source of truth for the four category tabs, their labels, and emoji. Add or change a category here.
- **Photos**: Uploaded to `fotos/` with a random UUID filename via `guardar_foto()` (only png/jpg/jpeg, max 5 MB enforced by `MAX_CONTENT_LENGTH`). Served by the `/fotos/<nombre>` route. `_borrar_foto()` removes the file on edit-with-new-photo or delete.
- **Per-record fields**: `hospital`, the patient's `edad` and `telefono`, the patient's location of rescue (`rescate`), and reporter info (`rep_nombre`/`rep_cedula`/`rep_telefono`) are all per-patient form fields. (Earlier versions stored the acting hospital in a browser cookie via a `/hospital` route — that route and cookie were removed; hospital is now a required field on the add/edit form.) When adding a field, it must be threaded through five places: the `init_db` schema + migration, the `HTML_TPL` form, the card markup in `pagina()`, the `/guardar` INSERT/UPDATE, and `sql_to_js()` + the `abrirNuevo`/`abrirEditar` JS.

## Routes

- `GET /` — main page; `cat` selects the active category tab, `q` triggers a cross-category search, `err=dup` shows the duplicate notice.
- `POST /guardar` — create or update a patient (presence of hidden `id` field switches between insert and update). Enforces required fields (nombre, apellido, rescate, hospital, rep_nombre, rep_telefono) and the anti-duplicate check below.
- `POST /eliminar/<pid>` — delete a patient and its photo.
- `GET /fotos/<nombre>` — serve a photo file.

## Behaviors to preserve when editing

- **Search vs. tabs**: when `q` is non-empty, results come from *all* categories (the "find your family member" mode); when empty, only the active category's patients are shown. This branching is in `pagina()`.
- **Anti-duplicate rule** (in `/guardar`): a patient is considered a duplicate if the `cedula` matches (when provided) OR, when there is no cedula, the `nombre`+`apellido` match (case-insensitive), excluding the record's own id. Duplicates are rejected with `err=dup`.
