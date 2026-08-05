# Galerie foto de nuntă

Aplicație web pentru fotografi/organizatori de nunți: partajează pozele unei nunți cu invitații
printr-un link unic, cu detecție + grupare facială automată ("Persoane") și foldere de evenimente
(ex. Cununie, Petrecere). Panou admin separat pentru gestionarea nunților.

Detalii funcționale: [task-app-nunti.md](task-app-nunti.md). Brief de design: [brief-design-nunti.md](brief-design-nunti.md).

## Stack

- **Backend**: Django 5 + Django REST Framework, PostgreSQL, Celery + Redis pentru procesare async.
- **Detecție/recunoaștere facială**: [InsightFace](https://github.com/deepinsight/insightface) (`buffalo_l`, CPU, 100% local — fără servicii externe).
- **Frontend**: React + Vite, React Router, Tailwind CSS, `@dnd-kit` (drag & drop), `react-dropzone`.
- **Infra dev**: Docker Compose (`db`, `redis`, `backend`, `worker`, `frontend`).

## Pornire rapidă

Necesită [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```bash
cp .env.example .env
# editează .env: setează DJANGO_SECRET_KEY, ADMIN_EMAIL, ADMIN_INITIAL_PASSWORD

docker compose up --build
```

La primul `up`, containerul `backend` rulează automat migrațiile și creează contul de admin
din `ADMIN_EMAIL` / `ADMIN_INITIAL_PASSWORD` (vezi `entrypoint.sh` / `seed_admin`).

La prima detecție facială, InsightFace descarcă modelul `buffalo_l` (~300MB, o singură dată,
persistat în volumul `insightface_models`) — necesită conexiune la internet pe worker.

- Site public: http://localhost:5173/nunta/&lt;slug&gt;
- Panou admin: http://localhost:5173/studio/login
- API: http://localhost:8000/api/
- Django admin (debug/DB direct): http://localhost:8000/django-admin/

## Structură

```
backend/    Django (config = settings/urls/celery, accounts = auth admin, weddings = domeniu)
frontend/   React + Vite (src/public = site invitați, src/admin = panou admin)
```

## Note

- Fiecare nuntă e complet izolată: persoanele/folderele unei nunți nu se amestecă cu alta.
- Procesarea facială e async (Celery) — uploadul nu așteaptă detecția; UI-ul admin arată
  starea per poză (`pending` / `done` / `failed`) și face polling automat cât timp sunt poze
  în curs de procesare.
- Pragul de potrivire facială (`FACE_MATCH_COSINE_THRESHOLD`, implicit 0.5) e calibrabil din `.env`
  dacă observi grupări prea agresive (persoane diferite unite) sau prea fragmentate (aceeași
  persoană împărțită în mai multe profile).
