# Securitate și limite

Ce protejează aplicația, cum, și unde sunt marginile reale ale arhitecturii. Cifrele de mai jos sunt
fie citite din cod, fie măsurate pe arhiva reală de test (1492 de poze).

---

# Partea 1 — Parole și autentificare

## Cum e stocată parola

Parola **nu e salvată niciodată**, nici în clar, nici criptat reversibil. Se salvează doar un hash
**Argon2** (`PASSWORD_HASHERS` în `config/settings.py`), câștigătorul competiției Password Hashing
Competition și recomandarea curentă OWASP.

În baza de date, câmpul `password` arată așa:

```
argon2$argon2id$v=19$m=102400,t=2,p=8$c29tZXNhbHQ$hash...
```

- `argon2id` — varianta rezistentă atât la atacuri GPU, cât și la side-channel
- `m=102400` — 100 MB de memorie per verificare; asta face atacurile pe GPU scumpe, pentru că memoria
  nu se paralelizează la fel de ieftin ca puterea de calcul
- fiecare parolă are **salt propriu**, generat aleator — două conturi cu aceeași parolă au hash-uri
  complet diferite, deci nu se pot ataca „în lot"

Consecința practică: **parola nu poate fi recuperată, nici de tine ca administrator.** Poți doar seta
una nouă. Asta e comportamentul corect — dacă un sistem îți poate arăta parola veche, înseamnă că nu
o stochează în siguranță.

## Cum se verifică la login

```
utilizatorul trimite email + parolă (peste conexiune)
        ↓
Django caută contul după email
        ↓
hash-uiește parola primită cu ACELAȘI salt ca hash-ul stocat
        ↓
compară cele două hash-uri în timp constant
        ↓
dacă se potrivește → creează sesiune, pune cookie
```

Comparația în **timp constant** contează: o comparație obișnuită se oprește la primul caracter diferit,
iar diferența de câteva microsecunde poate fi măsurată de un atacator ca să ghicească hash-ul caracter
cu caracter. Django folosește o comparație care durează la fel indiferent de unde apare diferența.

Dacă emailul nu există, Django tot execută o verificare de hash „în gol", ca timpul de răspuns să nu
divulge dacă un cont există sau nu.

## Sesiunea

După autentificare nu se mai trimite parola niciodată. Se folosește un cookie de sesiune:

| Proprietate | Valoare | De ce |
|---|---|---|
| `httpOnly` | da | JavaScript nu-l poate citi, deci un XSS nu poate fura sesiunea |
| `SameSite` | `Lax` | browserul nu-l trimite la cereri venite de pe alte site-uri |
| `secure` | da în producție | doar peste HTTPS |

Cookie-ul conține un identificator aleator, nu date despre utilizator. Rolul și permisiunile se citesc
de fiecare dată din baza de date, la fiecare cerere.

**CSRF**: fiecare cerere care modifică ceva trebuie să poarte antetul `X-CSRFToken`, verificat de
server. Fără el, un site străin ar putea trimite cereri în numele tău folosind cookie-ul tău.

## Protecție la ghicire

`django-axes`: **5 încercări eșuate** blochează combinația (email + IP) pentru **1 oră**. Blocarea nu
se resetează la încercări noi în timpul pauzei — altfel un atacator ar putea-o amâna la infinit.

## Reguli de parolă — și de ce lipsesc

Nu există cerințe de lungime minimă, complexitate sau „parolă prea comună". A fost o decizie
deliberată: conturile sunt create manual de tine pentru câțiva fotografi cunoscuți, nu prin
înregistrare publică. Regulile standard produceau erori enervante fără să adauge protecție reală
într-un sistem închis.

Se păstrează: parola e **obligatorie** și limitată la **128 de caractere** (o limită tehnică — un text
uriaș ar putea fi folosit ca să încarce serverul la fiecare verificare).

**Dacă vreodată deschizi înregistrarea publică, aceste reguli trebuie reactivate.** Se face dintr-o
singură linie în `AUTH_PASSWORD_VALIDATORS`.

## Cine poate crea galerii

Crearea unei galerii e plătită: fie contul are galerii rămase (`wedding_credits`), fie un abonament
activ (`subscription_until`). Regula se aplică **pe server**, la `POST /api/admin/weddings/`, care
răspunde `402 Payment Required`; ascunderea butonului în interfață e doar comoditate. Verificarea
și scăderea se fac sub `select_for_update`, în aceeași tranzacție cu inserarea, deci un fotograf nu
poate crea două galerii cu un singur credit trimițând două cereri simultan.

Doar administratorul acordă acces (`POST /api/auth/photographers/<id>/billing/`, protejat de
`IsSuperAdmin`). Un fotograf care încearcă să-și acorde singur credite primește 403.

Blocarea privește **doar crearea**. Galeriile existente rămân online și editabile după ce plata
expiră — expirarea accesului public e o setare separată (`Wedding.expires_at`).

## Ce protejează galeriile publice

Galeriile **nu au parolă** — accesul e prin link. Ce le protejează:

- **Slug greu de ghicit** — invitații primesc linkul de la miri
- **Expirare** — implicit un an de la creare; după, orice rută publică răspunde `410 Gone`
- **Izolare pe server** — un fotograf nu poate accesa galeriile altuia, verificat la fiecare cerere,
  nu doar ascuns în interfață

Ce **nu** e protejat, ca să fie clar: cine are linkul intră. Nu există PIN și nici urmărire a cui a
deschis galeria.

---

# Partea 2 — Limitele arhitecturii

## Încărcare

| Limită | Valoare | Unde |
|---|---|---|
| Fișiere per cerere | **2000** | `MAX_UPLOAD_FILES_PER_REQUEST` |
| Imagini extrase dintr-o arhivă | **5000** | `MAX_ZIP_EXTRACT_IMAGES` |
| Formate arhivă | `.zip`, `.tar`, `.tar.gz`, `.tar.bz2`, `.tar.xz` | |
| Formate imagine | jpg, jpeg, png, webp, gif, bmp, tiff | |

Arhiva nu se încarcă în memorie — se citește intrare cu intrare, direct în storage. Mărimea arhivei nu
e limitată de aplicație, ci de proxy-ul din față (în producție, `client_max_body_size` din nginx;
implicit **1 MB**, deci trebuie crescut explicit).

## Viteza de procesare — măsurat, nu estimat

Pe arhiva reală de test, cu 2 workeri pe CPU:

| | Rezultat |
|---|---|
| Poze | 1492 |
| Timp total | **8 minute 36 secunde** |
| Debit | **2,89 poze/secundă** |
| Fețe detectate | 7026 |
| Eșecuri | 0 |
| Grupare (după detecție) | 9 secunde |

**Cum se scalează**: aproape liniar cu numărul de workeri, până la numărul de nuclee. Cu 4 workeri,
aceleași 1492 de poze ar dura ~4-5 minute. Se reglează din `FACE_ENGINE_THREADS` și concurența
Celery.

Estimare rapidă: **~1000 de poze la fiecare 6 minute** pe configurația actuală.

Încărcarea nu așteaptă procesarea — răspunsul vine imediat, iar detecția rulează în fundal cu progres
vizibil în panou.

## Persoane

| | Observat |
|---|---|
| Fețe per nuntă (1492 poze) | 7026 |
| Grupuri rezultate | 297 |
| Persoane afișate public | 122 |
| Timp de grupare | 9 secunde |

Nu există o limită impusă asupra numărului de persoane. Gruparea compară fiecare față nouă cu toate
persoanele cunoscute din nuntă — deci costul crește cu pătratul, dar operațiunea e o înmulțire de
matrice numpy și la scara asta durează secunde.

**Unde s-ar rupe**: peste ~50.000 de fețe într-o singură nuntă (adică ~10.000 de poze), gruparea ar
începe să conteze. Soluția ar fi pgvector cu index aproximativ. Nu e necesar acum.

## Descărcare — cea mai strânsă limită

| Limită | Valoare |
|---|---|
| Poze per arhivă descărcată | **150** (`MAX_ZIP_DOWNLOAD_PHOTOS`) |

**Aceasta e limitarea cea mai serioasă rămasă.** ZIP-ul se construiește în memorie, în timpul cererii,
și taie **tăcut** la 150 de poze. Un invitat care apasă „Descarcă toată galeria" la o nuntă cu 1500 de
poze primește 150 și nu află de ce.

Rezolvarea corectă: generarea ZIP-ului asincron (ca la import), scris pe disc, cu link când e gata.
E proiectată, dar **neimplementată**.

## Afișare

| Aspect | Situație |
|---|---|
| Poze încărcate în galeria publică | **toate deodată**, fără paginare |
| Poze în lightbox | se încarcă **originalul**, de câțiva MB |
| Thumbnail-uri | max 1600px |

La 1500 de poze, pagina publică cere întreaga listă într-o singură cerere. Merge, dar e greoi pe
conexiuni lente. Lipsesc paginarea și o dimensiune intermediară pentru lightbox.

## Stocare

Per poză se păstrează: originalul + un thumbnail + câte un crop de 320px pentru fiecare față. La ~5
fețe per poză, cropurile adaugă ~100-150 KB.

Estimare pentru 1500 de poze la 8 MB fiecare: **~13 GB per nuntă**.

Expirarea **nu eliberează spațiu** — blochează accesul, dar fișierele rămân. Nu există ștergere
automată; e o alegere deliberată (o ștergere automată ar putea distruge definitiv pozele unei nunți
dacă cineva uită să prelungească), dar înseamnă că spațiul se acumulează.

## Concurență

| Aspect | Situație |
|---|---|
| Workeri Celery | configurabil, implicit 2 |
| Reciclare worker | la 200 de task-uri (memoria detecției se acumulează) |
| Task-uri pierdute la restart | nu — se confirmă abia după finalizare și se reiau |
| Grupare simultană pe aceeași nuntă | serializată printr-un lock per nuntă |

Nunți diferite se procesează complet în paralel.

## Favorite

Salvate **doar în browserul invitatului** (localStorage). Nu trec pe alt dispozitiv, se pierd la
ștergerea datelor de navigare, iar **fotograful nu le vede**. Dacă mirii ar trebui să-și trimită
selecția pentru album, ar fi nevoie de stocare pe server.

## Recenzii

Limitate la **10 pe oră** per IP. Nu apar public — se citesc doar din panou.

---

## Rezumat: ce ar trebui rezolvat înainte de producție

1. **Descărcarea limitată la 150 de poze** — cea mai vizibilă pentru invitați
2. **Fără paginare** pe galeriile mari
3. **`client_max_body_size`** în nginx, altfel arhivele mari sunt respinse
4. **Fără backup automat** al bazei de date sau al fișierelor
5. **Fără flux de „am uitat parola"** — resetarea se face manual de administrator
6. Storage-ul crește la nesfârșit; nu există curățare după expirare
