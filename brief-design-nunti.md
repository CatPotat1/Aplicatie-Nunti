# Brief de design — Site galerie foto de nuntă (cu detecție facială)

## Referință de design (inspirație directă)
Ne inspirăm din site-uri de tip galerie foto profesională pentru nunți (ex: platforme precum
Pixieset — vezi structura descrisă mai jos, preluată dintr-un exemplu concret de site de nuntă
al unui fotograf):

1. **Ecran de "copertă" (hero)** — poză full-screen din nuntă ca fundal, cu:
   - Data nunții afișată mic, discret, deasupra numelor.
   - Numele mirilor ("Prenume & Prenume"), scris mare, cu font **serif** elegant, alb, peste poză.
   - Sub nume: numele fotografului + link către site-ul lui, text mic, discret.
   - O săgeată/indicator subtil de scroll jos, pentru a continua spre galerie.
2. **Bară de navigare a galeriei** (fixă/sticky sus, pe fundal alb, sub ecranul hero):
   - Tab-uri orizontale simple (text, fără butoane groase) — în cazul nostru pot fi
     "Toate pozele" / eventual categorii, dacă are sens pentru context.
   - În dreapta: iconițe de acțiune minimale — Favorite (inimă), Share, Download.
3. **Grid de poze**: layout tip masonry (rânduri cu poze de lățimi diferite, fără spații
   albe mari între ele, fără chenare/borduri/umbre — pozele "vorbesc" de la sine).
4. **Click pe o poză** → se deschide individual (lightbox), cu:
   - Poza mare, centrată.
   - Buton de share pe acea poză specifică → modal simplu: titlu "Share link", câmp text
     cu link-ul, buton negru "Copy the link", și mai jos iconițe de rețele sociale
     (Facebook, WhatsApp, Telegram, Viber sau similare).
   - Opțiune de "like"/inimă pe poză (fără contor vizibil de like-uri).

Această structură (hero elegant + galerie masonry + lightbox cu share) este punctul de plecare
vizual. O adaptăm pentru nevoile noastre (persoane detectate facial, nu doar poze simple),
păstrând exact acest nivel de eleganță și simplitate.

## Ton vizual dorit
Site elegant, "făcut de designer", pentru o nuntă — nu un dashboard tehnic de galerie foto.
- Tipografie fină: font serif discret pentru titluri (ca în hero-ul de mai sus), sans-serif
  curat pentru text (navigare, butoane, text secundar).
- Paletă discretă: alb / crem / nude, cu un accent auriu sau pastel (nu culori tehnice,
  nu contraste dure). Elementele de UI (butoane, iconițe) pot fi negru/alb minimalist,
  ca în exemplul de referință.
- Spațiere generoasă, aer în jurul elementelor, fără aglomerare.
- Tranziții și hover-uri discrete, nu efecte stridente.
- Responsive — majoritatea vizitatorilor vor accesa de pe telefon, deci gândește mobil-first.

## Ecran 1 — Pagina publică a unei nunți (ce vede invitatul)
Accesată printr-un link trimis de miri/fotograf.

Structură inspirată din referința de mai sus:

- **Hero**: poză de copertă a nunții (aleasă de admin sau prima poză din galerie), cu
  data nunții mic deasupra, titlul nunții mare cu font serif alb peste poză, și dedesubt
  numele fotografului + linkul lui (dacă a fost completat). Săgeată de scroll spre galerie.
- **Bară de navigare** (sub hero, sticky la scroll): poate conține un singur "tab" activ
  ("Persoane") plus eventual acțiuni minimale (ex: share pagina nunții).
- **Galerie de persoane**: grilă de cropuri **rotunde**, zoom pe față, câte unul pentru
  fiecare persoană detectată la nuntă — afișate în stil curat, spațiate, fără chenare,
  consecvent cu simplitatea grid-ului de poze din referință. Grilă responsive (mai multe
  coloane pe desktop, 2-3 pe mobil).
- **Click pe o persoană** → se deschide o galerie/lightbox (în același stil ca lightbox-ul
  de poze din referință: poză mare centrată, navigare între poze) cu toate pozele din
  nuntă în care apare acea persoană. Fiecare poză din acest lightbox poate avea propriile
  opțiuni de share/inimă, la fel ca în referință.

## Ecran 2 — Panou Admin: listă nunți
- Vedere de tip dashboard, dar tot curată — listă cu toate nunțile create, fiecare cu:
  titlu, nume fotograf, dată, și un buton/link rapid spre pagina publică a nunții.
- Buton vizibil "Adaugă nuntă nouă".

## Ecran 3 — Panou Admin: creare/editare nuntă
Formular simplu, curat:
- Câmp titlu nuntă.
- Câmp nume fotograf.
- Câmp link site/profil fotograf (opțional).
- Zonă de upload poze (drag & drop, cu preview thumbnails, indicator de progres/procesare).

## Ecran 4 — Panou Admin: management persoane dintr-o nuntă
- Aceleași cropuri rotunde ca pe site-ul public, dar acum:
  - **Drag & drop pentru reordonare** manuală.
  - Buton de ștergere pe fiecare persoană (ex: iconiță X la hover).
  - Buton "Adaugă persoană" — deschide un mic upload pentru o poză/crop nouă.
- Design util și clar pentru admin, dar păstrând aceeași identitate vizuală elegantă
  (nu trebuie să pară un ecran tehnic separat de restul site-ului).

## Ce NU trebuie inclus în acest brief
Nu e nevoie de detalii despre bază de date, API, model de detecție facială sau logică
de backend — acestea sunt gestionate separat, ulterior, cu Claude Code. Aici contează
doar aspectul vizual și layout-ul ecranelor de mai sus.
