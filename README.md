# Galerie foto de nuntă

Aplicație web pentru fotografi/organizatori de nunți: partajează pozele unei nunți cu invitații
printr-un link unic, cu detecție + grupare facială automată ("Persoane") și foldere de evenimente
(ex. Cununie, Petrecere). Panou admin separat pentru gestionarea nunților.

Documentație tehnică suplimentară: [backend](docs/backend.md), [frontend](docs/frontend.md),
[baza de date](docs/database.md) și [securitate și limite](docs/securitate-si-limite.md).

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

## Încărcarea pozelor

Poți trage poze individuale sau o arhivă întreagă (`.zip`, `.tar`, `.tar.gz`). Arhivele sunt
extrase în fundal, o intrare pe rând, iar fiecare poză intră la detecție imediat ce e scrisă —
extragerea și procesarea se suprapun. Progresul apare în panoul admin în două faze
(extragere, apoi procesare facială).

## Conturi și plată

Administratorul creează conturile de fotograf din `/studio/fotografi`. Fiecare fotograf vede și
editează doar galeriile lui.

Crearea unei galerii e acțiunea plătită, în două variante, acordate manual din același panou
(„Acces și plată”):

- **per nuntă** — contul primește un număr de nunți disponibile; fiecare galerie creată consumă una
- **abonament** — galerii nelimitate până la o dată

Un fotograf fără plată e trimis la `/studio/plata`, care îi arată starea, cele două variante și
adresa din `BILLING_CONTACT_EMAIL`. Blocarea privește doar crearea: galeriile existente rămân
online și editabile.

## Calitatea „Persoanelor"

Toate fețele detectate se salvează, dar nu toate merită un cerc în galeria publică. Fiecare față
primește semnale de calitate (claritate, frontalitate, cât de tăiată e de marginea cadrului,
mărime relativă), iar o persoană nouă se creează doar dintr-o față care le trece pe toate.
Persoana rezultată e afișată public doar dacă cea mai bună față a ei e suficient de bună și apare
în cel puțin `FACE_MIN_PHOTOS_FOR_PUBLIC` poze — restul rămân **ascunse automat** și pot fi
readuse cu un click din panoul admin.

Nimic nu se aruncă, deci pragurile din `.env` se pot regla oricând și re-aplica fără re-upload:

```bash
docker compose exec backend python manage.py recluster_wedding <id>
```

Dacă s-a schimbat pipeline-ul de detecție în sine (nu doar pragurile), re-rulează detecția din
pozele originale:

```bash
docker compose exec backend python manage.py reprocess_wedding <id>
```

## Performanță

Detecția facială e limitată de CPU. Reglajele din `.env`:

- `CELERY_CONCURRENCY` — câte poze se procesează în paralel (implicit 10)
- `FACE_ENGINE_THREADS` — fire per worker (implicit 2)

Cele două se înmulțesc: ține produsul aproape de numărul de nuclee. Mai multe procese cu puține
fire fiecare merge mai bine decât invers, pentru că modelele nu scalează bine pe fire.
`INSIGHTFACE_USE_GPU=true` folosește placa video dacă e disponibilă în container (revine automat
pe CPU dacă nu e).

Măsurat pe 20 de nuclee: ~2.7 poze/s, adică ~9 minute pentru 1400 de poze.

## Note

- Panoul are temă deschisă / închisă (butonul din bara de sus, pentru administrator și pentru
  fotograf). Implicit e cea deschisă, iar alegerea se salvează **pe cont**, deci te urmărește de pe
  un dispozitiv pe altul. Galeria publică rămâne pe paleta ei, indiferent de ce alege fotograful.
- Fiecare nuntă e complet izolată: persoanele/folderele unei nunți nu se amestecă cu alta.
- Procesarea facială e async (Celery) — uploadul nu așteaptă detecția; UI-ul admin arată
  starea per poză (`pending` / `done` / `failed`) și face polling automat cât timp sunt poze
  în curs de procesare.
- Pragul de potrivire facială (`FACE_MATCH_COSINE_THRESHOLD`, implicit 0.5) e calibrabil din `.env`
  dacă observi grupări prea agresive (persoane diferite unite) sau prea fragmentate (aceeași
  persoană împărțită în mai multe profile).
