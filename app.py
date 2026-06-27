"""
Portal de Registro de Pacientes Rescatados
-------------------------------------------
Servidor web en Flask + SQLite. Un solo archivo.

EJECUTAR:
    pip install flask
    python app.py

Luego abrir en el navegador:  http://localhost:5000

COMPARTIR EN RED LOCAL (otros hospitales/equipos en la misma red wifi):
    El servidor muestra tu IP al arrancar, p.ej. http://192.168.1.50:5000
    Comparte ese enlace; los demas lo abren desde su navegador.

Los datos se guardan en  pacientes.db  y las fotos en la carpeta  fotos/
"""

import os
import sqlite3
import socket
import uuid
from flask import Flask, request, redirect, url_for, send_from_directory, g, Response

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
DB_PATH    = os.path.join(BASE_DIR, "pacientes.db")
FOTOS_DIR  = os.path.join(BASE_DIR, "fotos")
EXT_OK     = {"png", "jpg", "jpeg"}
MAX_MB     = 5

os.makedirs(FOTOS_DIR, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_MB * 1024 * 1024

CATS = {
    "ninos":   ("Niños y niñas", "\U0001F9D2"),
    "mujeres": ("Mujeres",       "\U0001F469"),
    "hombres": ("Hombres",       "\U0001F468"),
    "mayores": ("Adultos mayores","\U0001F9D3"),
}

# ---------------- base de datos ----------------
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def cerrar_db(exc):
    d = g.pop("db", None)
    if d is not None:
        d.close()

def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute("""
        CREATE TABLE IF NOT EXISTS pacientes (
            id            TEXT PRIMARY KEY,
            hospital      TEXT NOT NULL,
            categoria     TEXT NOT NULL,
            nombre        TEXT NOT NULL,
            apellido      TEXT NOT NULL,
            cedula        TEXT,
            rescate       TEXT NOT NULL,
            foto          TEXT,
            edad          TEXT,
            telefono      TEXT,
            rep_nombre    TEXT,
            rep_cedula    TEXT,
            rep_telefono  TEXT
        )
    """)
    # migracion: agregar columnas nuevas a bases ya existentes
    cols = {r[1] for r in con.execute("PRAGMA table_info(pacientes)").fetchall()}
    for col in ("edad", "telefono", "rep_nombre", "rep_cedula", "rep_telefono"):
        if col not in cols:
            con.execute(f"ALTER TABLE pacientes ADD COLUMN {col} TEXT")
    con.commit()
    con.close()

# ---------------- utilidades ----------------
def esc(s):
    s = s or ""
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;").replace("'", "&#39;"))

def ip_local():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def guardar_foto(file):
    if not file or file.filename == "":
        return None
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in EXT_OK:
        return None
    nombre = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(FOTOS_DIR, nombre))
    return nombre

# ---------------- HTML ----------------
def pagina(cat_activa, busqueda, err=""):
    rows = db().execute("SELECT * FROM pacientes ORDER BY apellido, nombre").fetchall()

    # contadores por categoria
    cont = {k: 0 for k in CATS}
    for r in rows:
        if r["categoria"] in cont:
            cont[r["categoria"]] += 1

    q = (busqueda or "").lower().strip()
    # Si hay busqueda -> buscar en TODAS las categorias (modo "encuentra a tu familiar").
    # Si no hay busqueda -> mostrar solo la categoria activa.
    visibles = []
    for r in rows:
        if q:
            blob = f"{r['nombre']} {r['apellido']} {r['cedula'] or ''}".lower()
            if q in blob:
                visibles.append(r)
        elif r["categoria"] == cat_activa:
            visibles.append(r)

    # tabs
    tabs = ""
    for k, (nom, icon) in CATS.items():
        activo = " activo" if k == cat_activa else ""
        tabs += (f'<a class="tab{activo}" href="?cat={k}&q={esc(q)}">'
                 f'{icon} {nom} <span class="cont">{cont[k]}</span></a>')

    # tarjetas
    cards = ""
    for r in visibles:
        if r["foto"]:
            foto = f'<img class="foto" src="/fotos/{r["foto"]}" alt="foto">'
        else:
            foto = '<div class="foto-ph">\U0001F464</div>'
        ced = esc(r["cedula"]) if r["cedula"] else "No tiene"
        cat_nom, cat_ic = CATS.get(r["categoria"], ("", ""))
        edad_html = (f'<div class="dato"><b>Edad:</b> {esc(r["edad"])}</div>'
                     if r["edad"] else "")
        tel_html = (f'<div class="dato"><b>Teléfono:</b> {esc(r["telefono"])}</div>'
                    if r["telefono"] else "")
        rep_ced = f" (C.I. {esc(r['rep_cedula'])})" if r["rep_cedula"] else ""
        reporta = ""
        if r["rep_nombre"] or r["rep_telefono"]:
            reporta = (f'<div class="dato"><b>Reportado por:</b> '
                       f'{esc(r["rep_nombre"]) or "—"}{rep_ced} '
                       f'&mdash; Tel: {esc(r["rep_telefono"]) or "—"}</div>')
        cards += f"""
        <div class="card">
          {foto}
          <div class="body">
            <div class="badge">{cat_ic} {cat_nom}</div>
            <div class="nombre">{esc(r['nombre'])} {esc(r['apellido'])}</div>
            {edad_html}
            <div class="dato"><b>Cédula:</b> {ced}</div>
            <div class="dato"><b>Rescatado en:</b> {esc(r['rescate'])}</div>
            <div class="dato"><b>Hospital:</b> {esc(r['hospital'])}</div>
            {tel_html}
            {reporta}
          </div>
        </div>"""
    if not cards:
        extra = " para esa búsqueda" if q else ""
        cards = f'<div class="vacio">No hay pacientes en esta categoría{extra}.</div>'

    opciones_cat = "".join(
        f'<option value="{k}">{nom}</option>' for k, (nom, _ic) in CATS.items()
    )

    # aviso de duplicado y encabezado de resultados de busqueda
    aviso = ""
    if err == "dup":
        aviso = ('<div class="aviso aviso-err">Esa persona ya está registrada '
                 '(coincide la cédula o el nombre y apellido). No se agregó de nuevo.</div>')
    if q:
        aviso += (f'<div class="aviso aviso-info">Resultados de búsqueda para '
                  f'"<b>{esc(q)}</b>" en todas las categorías: '
                  f'{len(visibles)} encontrado(s). '
                  f'<a href="/">Limpiar búsqueda</a></div>')

    return HTML_TPL.format(
        tabs=tabs, cards=cards, cat_activa=cat_activa,
        busqueda=esc(q), opciones_cat=opciones_cat, aviso=aviso,
    )

def sql_to_js(r):
    """Genera un objeto JS con los datos del paciente para precargar el form de edicion."""
    def j(s):
        s = (s or "")
        return s.replace("\\", "\\\\").replace("'", "\\'").replace("\n", " ")
    return ("{"
            f"id:'{r['id']}',categoria:'{r['categoria']}',"
            f"nombre:'{j(r['nombre'])}',apellido:'{j(r['apellido'])}',"
            f"cedula:'{j(r['cedula'])}',rescate:'{j(r['rescate'])}',"
            f"edad:'{j(r['edad'])}',telefono:'{j(r['telefono'])}',"
            f"hospital:'{j(r['hospital'])}',rep_nombre:'{j(r['rep_nombre'])}',"
            f"rep_cedula:'{j(r['rep_cedula'])}',rep_telefono:'{j(r['rep_telefono'])}'"
            "}")

# ---------------- rutas ----------------
@app.route("/")
def index():
    cat = request.args.get("cat", "ninos")
    if cat not in CATS:
        cat = "ninos"
    q = request.args.get("q", "")
    err = request.args.get("err", "")
    return pagina(cat, q, err)

@app.route("/guardar", methods=["POST"])
def guardar():
    f = request.form
    pid      = f.get("id", "").strip()
    categoria= f.get("categoria", "ninos")
    nombre   = f.get("nombre", "").strip()
    apellido = f.get("apellido", "").strip()
    rescate  = f.get("rescate", "").strip()
    edad     = f.get("edad", "").strip()
    telefono = f.get("telefono", "").strip()
    hospital = f.get("hospital", "").strip()
    rep_nombre   = f.get("rep_nombre", "").strip()
    rep_cedula   = f.get("rep_cedula", "").strip()
    rep_telefono = f.get("rep_telefono", "").strip()
    sin_ced  = f.get("sin_cedula") == "on"
    cedula   = "" if sin_ced else f.get("cedula", "").strip()

    if (categoria not in CATS or not nombre or not apellido or not rescate
            or not hospital or not rep_nombre or not rep_telefono):
        return redirect(url_for("index", cat=categoria))

    con = db()

    # --- anti-duplicado: no permitir cargar 2 veces a la misma persona ---
    # Coincidencia por cedula (si tiene) o por nombre+apellido (sin distinguir mayusculas).
    if cedula:
        dup = con.execute(
            "SELECT id FROM pacientes WHERE LOWER(cedula)=LOWER(?) AND cedula<>'' AND id<>?",
            (cedula, pid or ""),
        ).fetchone()
    else:
        dup = con.execute(
            "SELECT id FROM pacientes WHERE LOWER(nombre)=LOWER(?) AND LOWER(apellido)=LOWER(?) AND id<>?",
            (nombre, apellido, pid or ""),
        ).fetchone()
    if dup:
        return redirect(url_for("index", cat=categoria, err="dup"))

    foto_nueva = guardar_foto(request.files.get("foto"))

    if pid:  # editar
        prev = con.execute("SELECT foto FROM pacientes WHERE id=?", (pid,)).fetchone()
        foto = foto_nueva if foto_nueva else (prev["foto"] if prev else None)
        if foto_nueva and prev and prev["foto"]:
            _borrar_foto(prev["foto"])
        con.execute("""UPDATE pacientes SET hospital=?,categoria=?,nombre=?,apellido=?,
                       cedula=?,rescate=?,foto=?,edad=?,telefono=?,rep_nombre=?,rep_cedula=?,rep_telefono=?
                       WHERE id=?""",
                    (hospital, categoria, nombre, apellido, cedula, rescate, foto,
                     edad, telefono, rep_nombre, rep_cedula, rep_telefono, pid))
    else:    # nuevo
        nid = uuid.uuid4().hex
        con.execute("""INSERT INTO pacientes
                       (id,hospital,categoria,nombre,apellido,cedula,rescate,foto,
                        edad,telefono,rep_nombre,rep_cedula,rep_telefono)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (nid, hospital, categoria, nombre, apellido, cedula, rescate,
                     foto_nueva, edad, telefono, rep_nombre, rep_cedula, rep_telefono))
    con.commit()
    return redirect(url_for("index", cat=categoria))

@app.route("/eliminar/<pid>", methods=["POST"])
def eliminar(pid):
    con = db()
    r = con.execute("SELECT foto,categoria FROM pacientes WHERE id=?", (pid,)).fetchone()
    cat = "ninos"
    if r:
        cat = r["categoria"]
        if r["foto"]:
            _borrar_foto(r["foto"])
        con.execute("DELETE FROM pacientes WHERE id=?", (pid,))
        con.commit()
    return redirect(url_for("index", cat=cat))

def _borrar_foto(nombre):
    try:
        os.remove(os.path.join(FOTOS_DIR, nombre))
    except OSError:
        pass

@app.route("/fotos/<path:nombre>")
def fotos(nombre):
    return send_from_directory(FOTOS_DIR, nombre)

# ---------------- plantilla ----------------
HTML_TPL = """<!DOCTYPE html>
<html lang="es"><head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<meta name="theme-color" content="#3f5f80">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<title>Pacientes afectaciones terremoto 24 de junio</title>
<style>
:root{{--azul:#5b7fa6;--azul-osc:#3f5f80;--gris:#eef2f6;--gris2:#dfe7ee;--texto:#28323d;
--suave:#6b7a89;--rojo:#c07c7a;--borde:#cdd8e2;--radio:14px;--sombra:0 2px 10px rgba(0,0,0,.06);}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:system-ui,Segoe UI,Roboto,sans-serif;color:var(--texto);min-height:100vh;
background:
  url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 56'%3E%3Ctext x='18' y='34' font-size='13' fill='%237e9ab8' text-anchor='middle'%3E★%3C/text%3E%3Ctext x='42' y='26' font-size='13' fill='%237e9ab8' text-anchor='middle'%3E★%3C/text%3E%3Ctext x='68' y='20' font-size='13' fill='%237e9ab8' text-anchor='middle'%3E★%3C/text%3E%3Ctext x='92' y='16' font-size='13' fill='%237e9ab8' text-anchor='middle'%3E★%3C/text%3E%3Ctext x='108' y='16' font-size='13' fill='%237e9ab8' text-anchor='middle'%3E★%3C/text%3E%3Ctext x='132' y='20' font-size='13' fill='%237e9ab8' text-anchor='middle'%3E★%3C/text%3E%3Ctext x='158' y='26' font-size='13' fill='%237e9ab8' text-anchor='middle'%3E★%3C/text%3E%3Ctext x='182' y='34' font-size='13' fill='%237e9ab8' text-anchor='middle'%3E★%3C/text%3E%3C/svg%3E") center / 260px auto no-repeat,
  linear-gradient(rgba(255,255,255,.74),rgba(255,255,255,.74)),
  linear-gradient(to bottom,#f3d27a 0 33.33%,#5b7fa6 33.33% 66.66%,#cf8a8a 66.66% 100%);
background-attachment:fixed;min-height:100vh}}
header{{background:linear-gradient(135deg,var(--azul),var(--azul-osc));color:#fff;padding:16px 20px;box-shadow:var(--sombra);position:sticky;top:0;z-index:50}}
header .top{{display:flex;align-items:center;gap:14px;flex-wrap:wrap}}
header h1{{font-size:1.25rem;line-height:1.25}}
header .marca{{display:flex;align-items:center;gap:14px;flex-wrap:wrap}}
header .sub{{font-size:.82rem;font-weight:500;opacity:.9;display:block;margin-top:2px}}
.bandera{{width:66px;height:44px;border-radius:6px;box-shadow:0 2px 6px rgba(0,0,0,.35);flex-shrink:0;border:1px solid rgba(255,255,255,.5)}}
.hospital-box{{display:flex;align-items:center;gap:8px;background:rgba(255,255,255,.15);padding:6px 12px;border-radius:var(--radio);font-size:.9rem}}
.btn{{cursor:pointer;border:none;border-radius:10px;padding:10px 16px;font-size:.9rem;font-weight:600;transition:.15s;min-height:44px;display:inline-flex;align-items:center;justify-content:center;gap:6px;-webkit-tap-highlight-color:transparent}}
.btn:hover{{transform:translateY(-1px)}}
.btn:active{{transform:translateY(1px)}}
.btn-primario{{background:var(--azul);color:#fff}}.btn-claro{{background:#fff;color:var(--azul)}}
.btn-peligro{{background:var(--rojo);color:#fff}}.btn-gris{{background:var(--gris2);color:var(--texto)}}
.btn-sm{{padding:6px 10px;font-size:.8rem}}
main{{max-width:1200px;margin:0 auto;padding:20px}}
.barra{{display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin-bottom:20px}}
.buscador{{flex:1;min-width:200px;padding:12px 14px;border:1px solid var(--borde);border-radius:10px;font-size:16px;background:#fff;min-height:44px}}
.tabs{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:20px}}
.tab{{text-decoration:none;color:var(--texto);padding:10px 16px;border-radius:999px;border:1px solid var(--borde);background:#fff;font-weight:600;font-size:.9rem;display:flex;align-items:center;gap:8px;min-height:44px;-webkit-tap-highlight-color:transparent}}
.tab.activo{{background:var(--azul);color:#fff;border-color:var(--azul)}}
.tab .cont{{background:rgba(0,0,0,.12);border-radius:999px;padding:1px 9px;font-size:.78rem}}
.tab.activo .cont{{background:rgba(255,255,255,.25)}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px}}
.card{{background:#fff;border-radius:var(--radio);box-shadow:var(--sombra);overflow:hidden;display:flex;flex-direction:column}}
.card .foto{{width:100%;height:170px;object-fit:cover;background:var(--gris2)}}
.card .foto-ph{{width:100%;height:170px;display:flex;align-items:center;justify-content:center;background:var(--gris2);color:var(--suave);font-size:3rem}}
.card .body{{padding:14px;flex:1;display:flex;flex-direction:column;gap:6px}}
.card .badge{{align-self:flex-start;background:var(--gris2);color:var(--suave);font-size:.72rem;font-weight:600;padding:2px 9px;border-radius:999px}}
.card .nombre{{font-weight:700;font-size:1.05rem}}
.aviso{{padding:12px 16px;border-radius:10px;margin-bottom:16px;font-size:.9rem}}
.aviso a{{color:inherit;font-weight:700}}
.aviso-err{{background:#fee2e2;color:#991b1b;border:1px solid #fca5a5}}
.aviso-info{{background:#dbeafe;color:#1e3a8a;border:1px solid #93c5fd}}
.card .dato{{font-size:.85rem;color:var(--suave)}}
.card .dato b{{color:var(--texto)}}
.card .acciones{{display:flex;gap:8px;padding:0 14px 14px}}
.card .acciones .btn,.card .acciones form{{flex:1}}
.card .acciones form{{margin:0}}.card .acciones form .btn{{width:100%}}
.vacio{{text-align:center;color:var(--suave);padding:50px 20px;grid-column:1/-1}}
.overlay{{position:fixed;inset:0;background:rgba(15,23,42,.55);display:none;align-items:center;justify-content:center;z-index:100;padding:16px}}
.overlay.abierto{{display:flex}}
.modal{{background:#fff;border-radius:var(--radio);width:100%;max-width:480px;max-height:92vh;overflow-y:auto;padding:24px}}
.modal h2{{font-size:1.2rem;margin-bottom:16px}}
.campo{{margin-bottom:14px}}
.campo label{{display:block;font-size:.85rem;font-weight:600;margin-bottom:5px}}
.campo input,.campo select{{width:100%;padding:12px;border:1px solid var(--borde);border-radius:10px;font-size:16px;min-height:46px}}
.req{{color:var(--rojo)}}
.rep-titulo{{font-weight:700;font-size:.9rem;color:var(--azul-osc);margin:6px 0 10px;padding-top:10px;border-top:1px solid var(--borde)}}
.check{{display:flex;align-items:center;gap:8px;font-size:.85rem;color:var(--suave);margin-top:6px}}
.check input{{width:auto}}
.modal-acciones{{display:flex;gap:10px;margin-top:8px}}.modal-acciones .btn{{flex:1}}
@media(max-width:600px){{
  body{{background-attachment:scroll}}
  header{{padding:11px 13px}}
  header h1{{font-size:1.02rem}}
  header .sub{{font-size:.74rem}}
  header .marca{{gap:10px}}
  .bandera{{width:50px;height:34px}}
  main{{padding:12px}}
  .barra{{gap:8px}}
  .buscador{{flex:1 1 100%;min-width:0}}
  .barra .btn{{flex:1}}
  .tabs{{flex-wrap:nowrap;overflow-x:auto;-webkit-overflow-scrolling:touch;margin-bottom:14px;padding-bottom:4px;scrollbar-width:none}}
  .tabs::-webkit-scrollbar{{display:none}}
  .tab{{flex:0 0 auto;white-space:nowrap}}
  .grid{{grid-template-columns:repeat(2,1fr);gap:10px}}
  .card .foto,.card .foto-ph{{height:128px}}
  .card .body{{padding:11px;gap:5px}}
  .card .nombre{{font-size:.98rem}}
  .card .dato{{font-size:.8rem}}
  .overlay{{padding:0;align-items:stretch}}
  .modal{{max-width:none;width:100%;max-height:100dvh;border-radius:0;padding:18px 16px calc(18px + env(safe-area-inset-bottom))}}
  .modal-acciones{{position:sticky;bottom:0;background:#fff;padding-top:12px;border-top:1px solid var(--borde)}}
}}
@media(max-width:360px){{.grid{{grid-template-columns:1fr}}.card .foto,.card .foto-ph{{height:150px}}}}
</style></head><body>
<header><div class="top">
  <div class="marca">
    <svg class="bandera" viewBox="0 0 90 60" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Bandera de Venezuela">
      <rect width="90" height="20" y="0" fill="#FFCC00"/>
      <rect width="90" height="20" y="20" fill="#00247D"/>
      <rect width="90" height="20" y="40" fill="#CF142B"/>
      <g fill="#fff" font-size="5" text-anchor="middle" font-family="serif">
        <text x="21" y="32.5">&#9733;</text>
        <text x="27.9" y="31.3">&#9733;</text>
        <text x="34.7" y="30.5">&#9733;</text>
        <text x="41.6" y="30.1">&#9733;</text>
        <text x="48.4" y="30.1">&#9733;</text>
        <text x="55.3" y="30.5">&#9733;</text>
        <text x="62.1" y="31.3">&#9733;</text>
        <text x="69" y="32.5">&#9733;</text>
      </g>
    </svg>
    <h1>&#127973; Pacientes &mdash; Afectaciones Terremoto 24 de Junio
      <span class="sub">Registro de personas rescatadas</span>
    </h1>
  </div>
</div></header>
<main>
  {aviso}
  <form class="barra" method="get">
    <input type="hidden" name="cat" value="{cat_activa}">
    <input type="text" name="q" value="{busqueda}" class="buscador" placeholder="Encuentra a tu familiar o conocido: nombre, apellido o cédula...">
    <button class="btn btn-gris" type="submit">Buscar</button>
    <button class="btn btn-primario" type="button" onclick="abrirNuevo()">+ Agregar paciente</button>
  </form>
  <div class="tabs">{tabs}</div>
  <div class="grid">{cards}</div>
</main>

<div class="overlay" id="overlay">
  <div class="modal">
    <h2 id="modalTitulo">Agregar paciente</h2>
    <form method="post" action="/guardar" enctype="multipart/form-data">
      <input type="hidden" name="id" id="f_id">
      <div class="campo"><label>Categoría <span class="req">*</span></label>
        <select name="categoria" id="f_categoria" required>{opciones_cat}</select></div>
      <div class="campo"><label>Nombre <span class="req">*</span></label>
        <input type="text" name="nombre" id="f_nombre" required></div>
      <div class="campo"><label>Apellido <span class="req">*</span></label>
        <input type="text" name="apellido" id="f_apellido" required></div>
      <div class="campo"><label>Edad</label>
        <input type="text" name="edad" id="f_edad" placeholder="p. ej. 23 años"></div>
      <div class="campo"><label>Teléfono del paciente</label>
        <input type="tel" name="telefono" id="f_telefono"></div>
      <div class="campo"><label>Cédula / Documento</label>
        <input type="text" name="cedula" id="f_cedula">
        <label class="check"><input type="checkbox" name="sin_cedula" id="f_sin"
          onchange="document.getElementById('f_cedula').disabled=this.checked"> No tiene documento</label></div>
      <div class="campo"><label>Lugar de rescate <span class="req">*</span></label>
        <input type="text" name="rescate" id="f_rescate" required></div>
      <div class="campo"><label>Hospital donde se encuentra <span class="req">*</span></label>
        <input type="text" name="hospital" id="f_hospital" required></div>
      <div class="campo"><label>Foto (opcional, JPG/PNG, max 5 MB)</label>
        <input type="file" name="foto" accept="image/png,image/jpeg"></div>
      <div class="rep-titulo">Datos de quien reporta</div>
      <div class="campo"><label>Nombre de quien reporta <span class="req">*</span></label>
        <input type="text" name="rep_nombre" id="f_rep_nombre" required></div>
      <div class="campo"><label>Cédula de quien reporta</label>
        <input type="text" name="rep_cedula" id="f_rep_cedula"></div>
      <div class="campo"><label>Teléfono de contacto <span class="req">*</span></label>
        <input type="tel" name="rep_telefono" id="f_rep_telefono" required></div>
      <div class="modal-acciones">
        <button type="button" class="btn btn-gris" onclick="cerrar()">Cancelar</button>
        <button type="submit" class="btn btn-primario">Guardar</button>
      </div>
    </form>
  </div>
</div>

<script>
var ov=document.getElementById('overlay');
function abrirNuevo(){{
  document.getElementById('modalTitulo').textContent='Agregar paciente';
  document.getElementById('f_id').value='';
  document.getElementById('f_categoria').value='{cat_activa}';
  document.getElementById('f_nombre').value='';
  document.getElementById('f_apellido').value='';
  document.getElementById('f_cedula').value='';document.getElementById('f_cedula').disabled=false;
  document.getElementById('f_sin').checked=false;
  document.getElementById('f_edad').value='';
  document.getElementById('f_telefono').value='';
  document.getElementById('f_rescate').value='';
  document.getElementById('f_hospital').value='';
  document.getElementById('f_rep_nombre').value='';
  document.getElementById('f_rep_cedula').value='';
  document.getElementById('f_rep_telefono').value='';
  ov.classList.add('abierto');
}}
function abrirEditar(p){{
  document.getElementById('modalTitulo').textContent='Editar paciente';
  document.getElementById('f_id').value=p.id;
  document.getElementById('f_categoria').value=p.categoria;
  document.getElementById('f_nombre').value=p.nombre;
  document.getElementById('f_apellido').value=p.apellido;
  document.getElementById('f_cedula').value=p.cedula;
  document.getElementById('f_sin').checked=(p.cedula==='');
  document.getElementById('f_cedula').disabled=(p.cedula==='');
  document.getElementById('f_edad').value=p.edad;
  document.getElementById('f_telefono').value=p.telefono;
  document.getElementById('f_rescate').value=p.rescate;
  document.getElementById('f_hospital').value=p.hospital;
  document.getElementById('f_rep_nombre').value=p.rep_nombre;
  document.getElementById('f_rep_cedula').value=p.rep_cedula;
  document.getElementById('f_rep_telefono').value=p.rep_telefono;
  ov.classList.add('abierto');
}}
function cerrar(){{ov.classList.remove('abierto');}}
ov.addEventListener('click',function(e){{if(e.target===ov)cerrar();}});
</script>
</body></html>"""

# ---------------- arranque ----------------
if __name__ == "__main__":
    init_db()
    ip = ip_local()
    print("=" * 56)
    print("  Portal de Registro de Pacientes Rescatados")
    print("=" * 56)
    print(f"  En este equipo:   http://localhost:5000")
    print(f"  En la red local:  http://{ip}:5000   (compartir este)")
    print("=" * 56)
    print("  Detener: Ctrl + C")
    app.run(host="0.0.0.0", port=5000, debug=False)
