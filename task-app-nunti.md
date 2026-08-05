# Task: Aplicație web pentru nunți — Galerie foto cu detecție facială + foldere de evenimente + panou Admin

## Context general
Aplicație web folosită de fotografi/organizatori de nunți pentru a partaja pozele de la o nuntă
cu invitații. Fiecare invitat primește un link către nuntă, vede fețe detectate automat din
poze (crop rotund, zoom pe față), și dând click pe o față vede toate pozele din acea nuntă în
care persoana respectivă apare. În plus, adminul poate organiza pozele în **foldere de
evenimente** (ex: "Cununie", "Petrecere", "First Look"), iar o poză poate face parte din
oricâte foldere simultan.

Există un cont de **Admin** care gestionează mai multe nunți (creare, editare poze, reordonare
persoane, ștergere/adăugare persoane, creare și organizare foldere de evenimente).

## Design — IMPORTANT
Designul site-ului public și al panoului admin a fost deja creat separat (cu Claude Design) și
**va fi atașat ca imagini/mockup-uri în conversație**. Designul atașat este sursa de adevăr
pentru aspectul vizual final — layout, culori, tipografie, spațiere, componente — și trebuie
respectat fidel în implementare. Documentul de față descrie doar **logica funcțională și
structura de date**; nu improviza design nou acolo unde ai mockup-uri disponibile.

Pe scurt, stilul vizual țintă (deja stabilit în design) este: site elegant tip galerie foto
profesională pentru nuntă (inspirat din platforme precum Pixieset) — hero full-screen cu numele
mirilor, bară de navigare cu tab-uri (Persoane + câte un tab per folder de eveniment), grid tip
masonry pentru poze, lightbox cu share la click pe o poză, cropuri rotunde pentru persoane.

## Stack recomandat
- Frontend: React (Next.js recomandat pentru rutare simplă pe bază de link unic per nuntă).
- Backend: API simplu (Node/Express sau Next.js API routes) + bază de date (Postgres/SQLite).
- Stocare poze: storage de fișiere (local sau S3-compatible) — poze originale + thumbnails.
- Detecție facială: model de face detection + face recognition/embeddings (ex: `face-api.js`
  în JS, sau un serviciu Python separat cu `face_recognition`/`InsightFace` — alege ce se
  integrează mai simplu cu stack-ul ales) pentru:
  1. Detectarea fețelor din fiecare poză încărcată.
  2. Gruparea automată a fețelor aparținând aceleiași persoane (clustering pe embeddings),
     pe baza pozelor din **aceeași nuntă** (fiecare nuntă e independentă, nu se amestecă
     persoane între nunți).

## Rol Admin

### Autentificare — cerințe de securitate
Accesul la panoul de admin trebuie protejat printr-un **login cu parolă, implementat securizat**,
nu doar o verificare simplă pe frontend. Cerințe minime obligatorii:

- **Parolă hash-uită** în baza de date (bcrypt sau argon2 — niciodată parolă în clar sau
  criptare reversibilă).
- **Sesiune/token securizat** după login (ex: JWT sau sesiune server-side cu cookie
  `httpOnly`, `secure`, `sameSite`) — nu stoca starea de "logat" doar în localStorage
  fără verificare server-side.
- **Toate rutele de admin** (pagini + API-uri: creare/editare nuntă, upload poze,
  management persoane, management foldere) trebuie **protejate server-side** — verificare
  reală a sesiunii/token-ului la fiecare request, nu doar ascunderea butoanelor în UI.
- **Rate limiting / protecție la brute-force** pe formularul de login (ex: blocare
  temporară după N încercări eșuate).
- Login-ul poate fi simplu ca formă (un singur cont de admin, email + parolă), dar
  implementarea trebuie să respecte punctele de mai sus — nu e nevoie de sistem complex
  de roluri/permisiuni, doar de un singur nivel de acces "admin" bine protejat.
- Parola inițială a adminului se setează printr-o variabilă de mediu / seed la instalare
  (nu hardcodată în cod sursă).

### Panou "Adaugă nuntă nouă"
Formular cu:
- **Titlu nuntă** (obligatoriu)
- **Nume fotograf** (obligatoriu)
- **Link către site-ul/profilul fotografului** (opțional)
- **Upload poze** (multiplu, drag & drop recomandat)

După creare, admin este dus în ecranul de management al nunții respective.

### Panou de management al unei nunți (după creare)
- Vizualizare/editare titlu, fotograf, link fotograf.
- Adăugare de poze noi oricând ulterior (nu doar la creare).
- **Listă de persoane detectate**, afișate ca cropuri rotunde (zoom pe față), în ordinea în
  care apar pentru prima dată în poze (ordine cronologică de apariție, bazată pe ordinea
  pozelor încărcate/sortate).
- **Reordonare manuală a persoanelor**:
  - Admin poate trage și rearanja ordinea persoanelor (drag & drop).
  - Ordinea aleasă manual este **salvată și devine ordinea definitivă** afișată pe site-ul
    public (suprascrie ordinea automată de apariție).
- **Ștergere persoană**: elimină acea persoană din galeria de fețe (fără să șteargă pozele
  în sine din nuntă).
- **Adăugare persoană manuală**: admin poate încărca o poză/crop cu o față care nu a fost
  detectată automat (sau a fost detectată greșit), sistemul generează un nou profil de
  persoană pe baza acelei imagini și îl adaugă în listă.
- **Asociere/corectare poze per persoană** (opțional, dar util): posibilitate de a vedea și
  corecta manual în ce poze apare o persoană, în caz că detecția automată greșește.

### Management foldere de evenimente (per nuntă)
- Admin poate **crea foldere noi** în cadrul unei nunți (ex: "Cununie", "Petrecere",
  "First Look", "Cocktail"), fiecare cu un titlu.
- Admin poate **adăuga poze existente din galeria nunții în oricâte foldere dorește** —
  relație many-to-many: o poză poate aparține simultan mai multor foldere (ex: aceeași
  poză poate fi și în "Petrecere" și într-un folder separat cu invitați specifici).
- Admin poate **scoate o poză dintr-un folder** (fără să o șteargă din nuntă) și poate
  **șterge un folder întreg** (fără să șteargă pozele conținute — ele rămân în galeria
  generală a nunții).
- Fiecare folder poate avea o **poză reprezentativă (copertă)**, stabilită automat
  (prima poză adăugată) sau manual de admin.
- Ordinea folderelor afișate pe site-ul public poate fi reordonată manual de admin
  (similar cu reordonarea persoanelor), sau păstrată în ordinea creării — alege soluția
  mai simplă de implementat dacă designul atașat nu specifică altfel.

### Listă generală nunți (dashboard admin)
- Admin vede toate nunțile create, cu titlu, fotograf, dată creare, și un link rapid către
  pagina publică a fiecărei nunți (pentru a-l trimite invitaților).

## Site public (pagina unei nunți — ce vede invitatul)

Accesat printr-un **link unic per nuntă** (ex: `/nunta/[slug-sau-id]`).

### Header / Hero
- Titlul nunții, poză de copertă, numele fotografului + link (dacă a fost completat) —
  conform mockup-ului de design atașat.

### Navigare
- Tab-uri: "Persoane" (galeria de fețe) + câte un tab pentru fiecare **folder de eveniment**
  creat de admin pentru acea nuntă. Ordinea tab-urilor de foldere urmează ordinea stabilită
  de admin (sau ordinea creării, dacă reordonarea nu e implementată).

### Tab "Persoane"
- Grilă de cropuri rotunde (zoom pe față), în **ordinea stabilită de admin** (manual, dacă a
  fost setată; altfel ordinea de apariție cronologică din poze).
- Click pe o persoană → deschide toate pozele din nuntă în care acea persoană apare
  (galerie/lightbox cu pozele respective, posibilitate de a naviga/descărca pozele).

### Tab-uri de foldere (ex: "Petrecere", "Cununie")
- Grid de poze conținute în acel folder (o poză poate apărea și în alte foldere/tab-uri,
  fără conflict).
- Click pe o poză → lightbox cu navigare între pozele din acel folder.

## Note tehnice importante
- Fiecare nuntă este complet izolată — persoanele detectate/grupate și folderele dintr-o
  nuntă nu trebuie să se amestece cu alte nunți.
- Relația poză-folder este **many-to-many** (o poză poate fi în 0, 1 sau mai multe foldere).
- Performanța la încărcarea unui volum mare de poze (ex: sute de poze per nuntă) trebuie
  avută în vedere — procesare asincronă a detecției faciale (nu blocant pentru upload),
  cu feedback vizual ("se procesează pozele...") pentru admin.
- Thumbnails/cropuri optimizate pentru încărcare rapidă pe pagina publică.

## Livrabile așteptate
- Aplicație web funcțională cu:
  - Autentificare admin.
  - CRUD nunți (creare, editare, listare).
  - Upload și procesare poze cu detecție + grupare facială automată.
  - Panou de reordonare/ștergere/adăugare manuală persoane.
  - CRUD foldere de evenimente + asociere many-to-many poză-folder.
  - Pagină publică per nuntă, cu design conform mockup-urilor atașate (tab-uri Persoane
    + foldere, grid masonry, lightbox cu share).
- Structură de date clară:
  - Nuntă → Poze
  - Nuntă → Persoane (fețe grupate) → Legătură Persoană-Poze
  - Nuntă → Foldere → Legătură Folder-Poze (many-to-many)
