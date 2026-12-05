# Backend

Django 5 + Django REST Framework, PostgreSQL, Celery + Redis pentru procesare asincronă,
InsightFace pentru detecția și recunoașterea facială. Totul rulează local, fără servicii externe.

```
backend/
  config/           settings, urls, celery
  accounts/         conturi și autentificare
  weddings/         domeniul aplicației
    models.py       schema (vezi docs/database.md)
    views.py        endpointuri REST
    serializers.py  validare și forma răspunsurilor
    permissions.py  izolarea între fotografi
    tasks.py        procesare asincronă (Celery)
    face_engine.py  InsightFace + semnale de calitate
    clustering.py   gruparea fețelor în persoane
    utils.py        citirea arhivelor zip/tar
```

## Autentificare și roluri

Sesiuni pe cookie (`httpOnly`, `SameSite=Lax`) + CSRF. Nu se folosesc token-uri în localStorage.

Două roluri, ambele cu aceleași unelte:

| | Administrator | Fotograf |
|---|---|---|
| Vede galeriile | toate | doar ale lui |
| Editează, încarcă, organizează | da | da, pe ale lui |
| Creează o galerie nouă | oricâte | doar cât are plătit |
| Schimbă fotograful unei galerii | da | nu |
| Schimbă data de expirare | da | nu |
| Șterge o galerie | da | nu |
| Gestionează conturi și plăți | da | nu |

Parolele sunt hash-uite cu Argon2. Nu există reguli de complexitate — conturile sunt create manual de
administrator pentru câțiva fotografi cunoscuți, nu prin înregistrare publică, așa că regulile doar
încurcau. `django-axes` blochează contul după 5 încercări eșuate.

## Plata: câte galerii poate crea un fotograf

Crearea unei galerii e singura acțiune plătită. Restul — upload, foldere, persoane, setări,
editarea galeriilor existente — rămâne liber, inclusiv după ce plata expiră: un abonament care
lapsează nu trebuie să blocheze livrarea unei nunți deja începute.

Două metode, ținute pe cont, în `accounts.AdminUser`:

| Câmp | Metodă | Ce înseamnă |
|---|---|---|
| `wedding_credits` | per nuntă | câte galerii mai poate crea; una se consumă la fiecare creare |
| `subscription_until` | abonament | până la ce dată poate crea nelimitat (inclusiv ziua respectivă) |

Nu se exclud: un fotograf poate avea credite rămase *și* abonament. Cât timp abonamentul e activ nu
se consumă nimic; când expiră, se cade automat pe credite. Starea rezultată (`billing_status`) se
**deduce**, nu se stochează — un câmp „e pe abonament" ar fi greșit chiar din ziua expirării.

Administratorul e mereu peste reguli: nu i se cere și nu i se consumă nimic.

**Consumul e sub lock.** `AdminUser.consume_wedding_credit()` citește contul cu `select_for_update`
și scade în aceeași tranzacție cu inserarea galeriei. Altfel două cereri simultane cu un singur
credit ar crea două galerii; iar dacă salvarea galeriei eșuează, tranzacția se derulează înapoi și
creditul rămâne la fotograf. **Ștergerea unei galerii nu dă creditul înapoi** — fotograful a
plătit livrarea, nu rândul din bază.

Un fotograf fără plată primește **402 Payment Required** la `POST /api/admin/weddings/`, cu starea
lui de plată în corp, ca pagina de plată din panou să-i poată spune exact ce-i lipsește.

Nu există procesator de plăți în aplicație. Banii se încasează în afara ei, iar administratorul
acordă accesul din panou (`POST /api/auth/photographers/<id>/billing/`): `add_credits` și
`add_months` sunt gesturile de după o plată, `wedding_credits` și `subscription_until` sunt pentru
corecturi. Prelungirea pornește de la data de expirare dacă abonamentul e încă activ, ca o
reînnoire timpurie să nu arunce zilele rămase.

`BILLING_CONTACT_EMAIL` din `.env` e adresa arătată fotografului blocat.

## Izolarea între fotografi

Partea cea mai sensibilă. Endpointurile de admin **nu** caută obiecte direct după cheie primară — asta
ar permite unui fotograf să ghicească id-ul unui folder de la alt studio. Toate trec prin
`weddings/permissions.py`:

```python
visible_weddings(user)              # superadmin → tot; fotograf → doar ale lui
get_wedding_or_404(user, id)
get_folder_or_404(user, id)         # join prin wedding
get_person_or_404(user, id)
get_photo_or_404(user, id)
```

Lipsa accesului se raportează ca **404, nu 403** — un 403 ar confirma că id-ul există la alt studio.
Excepție: ștergerea unei galerii răspunde 403 pe rol *înainte* de a căuta galeria, deci răspunsul e
identic pentru orice id și nu divulgă nimic.

## Pipeline-ul facial

Rulează asincron după upload, ca încărcarea să nu aștepte procesarea.

```
upload → Photo(pending) → Celery: process_photo
                              ↓
                     decodare (max 2560px)
                              ↓
                     thumbnail + detecție fețe
                              ↓
                     per față: crop 320px + embedding + semnale calitate
                              ↓
                     grupare incrementală → Person
                              ↓
                     Photo(done)
```

### Detecția
`face_engine.py` încarcă doar submodulele `detection` și `recognition` din pachetul `buffalo_l`.
Pachetul mai conține trei modele pe care InsightFace le-ar rula pentru *fiecare* față — nu le citim
nicăieri, iar renunțarea la ele e o accelerare gratuită considerabilă.

Detecțiile sunt filtrate pe scor și dimensiune **înainte** de calculul embedding-ului. Embedding-ul e
pasul scump (~0.5s per față, față de ~0.25s detecția unei poze întregi), deci o poză de grup plină de
fețe minuscule în fundal nu mai costă mai mult decât grupul din față.

### Semnalele de calitate
Fiecare față primește: `sharpness` (claritate, măsurată pe pixelii nativi), `frontality` (cât e de
frontală, din cele 5 puncte-cheie), `truncation` (cât din față iese din cadru), `relative_size`.
Din ele se compune `quality_score`.

Detaliu important, descoperit pe date reale: **claritatea nu poate fi folosită ca prag independent**.
Metrica răspunde și la textură, nu doar la focalizare — pielea netedă într-un portret profesionist,
cu lumină difuză, dă un scor la fel de mic ca o față chiar neclară. Un prag dur pe ea ascundea portrete
perfecte ale mirilor. Funcționează doar ca termen ponderat între celelalte.

### Gruparea
`clustering.py` compară embedding-ul fiecărei fețe noi cu centroidul fiecărei persoane cunoscute din
aceeași nuntă (similaritate cosinus, o singură înmulțire de matrice numpy). Peste prag → se alătură
persoanei și actualizează centroidul. Sub prag → poate semăna o persoană nouă, dar numai dacă trece
pragurile de calitate.

**Nicio detecție nu se aruncă.** Cele care nu trec pragul rămân stocate, fără persoană — pot fi
oricând regrupate cu alte praguri, fără re-upload.

### Ce se arată public
O persoană e ascunsă automat dacă apare în prea puține poze sau dacă cea mai bună față a ei e sub
prag. Pragul e mai permisiv pentru cei care apar în multe poze: un invitat fotografiat de 60 de ori
e evident real, chiar dacă n-a nimerit niciun cadru perfect frontal.

Fotograful vede persoanele ascunse în panou și le poate readuce cu un click. `visibility` (decizia
umană) și `auto_hidden` (verdictul algoritmului) sunt câmpuri separate, tocmai ca o recalculare să nu
suprascrie o alegere manuală.

Toate pragurile sunt în `.env` (`FACE_*`) și se pot reaplica retroactiv:

```bash
docker compose exec backend python manage.py recluster_wedding <id>
```

## Import de arhive

`.zip`, `.tar`, `.tar.gz`, `.tar.bz2`, `.tar.xz` — detectate după conținut, nu doar după extensie.

O arhivă nu se extrage în request. Se salvează, se creează un `ZipImportJob` și se răspunde imediat;
Celery extrage intrare cu intrare, direct în storage, fără a încărca arhiva în memorie. Fiecare poză
extrasă intră imediat în coada de procesare, deci detecția începe înainte ca extragerea să se termine.

Măsurat pe arhiva reală de test: **1492 de poze procesate în 8,6 minute** (2,89 poze/secundă), fără
eșecuri.

## Endpointuri

### Autentificare — `/api/auth/`
| Metodă | Rută | Cine |
|---|---|---|
| GET | `csrf/` | oricine |
| POST | `login/` | oricine |
| POST | `logout/` | autentificat |
| GET | `me/` | autentificat |
| POST | `password/` | autentificat (parola proprie) |
| POST | `theme/` | autentificat (tema proprie) |
| GET, POST | `photographers/` | administrator |
| PATCH, DELETE | `photographers/<id>/` | administrator |
| POST | `photographers/<id>/password/` | administrator |
| POST | `photographers/<id>/billing/` | administrator |

### Admin — `/api/admin/`
| Metodă | Rută |
|---|---|
| GET, POST | `weddings/` (POST → **402** dacă fotograful nu are plată) |
| GET, PATCH, DELETE | `weddings/<id>/` |
| GET, POST | `weddings/<id>/photos/` |
| GET | `weddings/<id>/photos/status/` |
| GET | `weddings/<id>/zip-imports/` |
| GET | `weddings/<id>/reviews/` |
| DELETE | `reviews/<id>/` |
| GET | `weddings/<id>/people/` |
| PATCH | `weddings/<id>/people/reorder/` |
| POST | `weddings/<id>/people/manual/` |
| GET, PATCH, DELETE | `people/<id>/` |
| GET, PATCH | `people/<id>/photos/` |
| GET, POST | `weddings/<id>/folders/` |
| PATCH | `weddings/<id>/folders/reorder/` |
| GET, PATCH, DELETE | `folders/<id>/` |
| GET | `folders/<id>/photos/` |
| PATCH | `folders/<id>/photos/reorder/` |
| POST, DELETE | `folders/<id>/photos/<photo_id>/` |

### Public — `/api/public/` (fără autentificare)
| Metodă | Rută |
|---|---|
| GET | `weddings/<slug>/` |
| GET | `weddings/<slug>/photos/` |
| GET | `weddings/<slug>/photos/zip/` |
| GET | `weddings/<slug>/folders/<id>/photos/` |
| GET | `weddings/<slug>/folders/<id>/photos/zip/` |
| GET | `weddings/<slug>/people/<id>/photos/` |
| GET | `weddings/<slug>/people/<id>/photos/zip/` |
| POST | `weddings/<slug>/reviews/` |

Toate rutele publice trec prin `get_public_wedding_or_404`, care întoarce **410 Gone** dacă galeria a
expirat. Expirarea blochează accesul, dar **nu șterge nimic** — pozele rămân, iar prelungirea datei
redeschide galeria instant.

Endpointul de recenzii e singurul public care scrie, deci e limitat la 10 cereri pe oră.

## Comenzi de management

```bash
seed_admin                    # creează contul inițial din .env
warmup_face_model             # descarcă modelul la pornirea worker-ului
recluster_wedding <id>        # regrupează cu pragurile curente
reprocess_wedding <id>        # reia detecția de la zero
```

## Configurare

Tot ce e reglabil stă în `.env` (`.env.example` are lista completă cu explicații): credențiale,
pragurile `FACE_*`, concurența worker-ului, limitele de upload.

## Teste

```bash
docker compose run --rm backend python manage.py test
```

109 de teste. Acoperă izolarea între fotografi (inclusiv că un fotograf primește 404 pe obiectele
altuia), permisiunile pe roluri, expirarea galeriilor, importul de arhive, semnalele de calitate,
regulile de vizibilitate a persoanelor, recenziile, plus regulile de plată: consumul creditelor,
abonamentul care acoperă oricâte galerii, căderea pe credite după expirare, acordarea accesului
din panou și tema salvată pe cont.
