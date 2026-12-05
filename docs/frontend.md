# Frontend

React 19 + Vite, React Router, Tailwind CSS v4. O singură aplicație care servește două lucruri
foarte diferite: galeria publică pe care o văd invitații și panoul în care lucrează fotograful.

```
frontend/src/
  App.jsx            rutele
  index.css          tokenii de design (Tailwind v4, CSS-first)
  lib/
    api.js           client HTTP (sesiune + CSRF, upload cu progres)
    useFavorites.js  favorite salvate în browser
  public/            ce vede invitatul
  admin/             ce vede fotograful
```

## Rute

### Publice
| Rută | Ce e |
|---|---|
| `/nunta/:slug` | galeria: hero, taburi, grid, lightbox |
| `/nunta/:slug/persoane/:personId` | toate pozele unei persoane |

### Panou — `/studio`, toate protejate de `RequireAuth`
| Rută | Ce e |
|---|---|
| `/studio/login` | autentificare |
| `/studio/nunti` | lista galeriilor |
| `/studio/nunti/noua` | galerie nouă + upload |
| `/studio/nunti/:id` | detalii, poze, setări |
| `/studio/nunti/:id/persoane` | persoane detectate, reordonare |
| `/studio/nunti/:id/persoane/:personId` | pozele unei persoane, corecții |
| `/studio/nunti/:id/foldere` | foldere |
| `/studio/nunti/:id/foldere/:folderId` | pozele dintr-un folder, reordonare |
| `/studio/nunti/:id/recenzii` | recenzii primite |
| `/studio/cont` | schimbare parolă |
| `/studio/fotografi` | conturi și plăți (doar administrator) |
| `/studio/plata` | starea plății și cele două variante (fotograf) |

## Galeria publică

**`WeddingPage`** e creierul: ține tabul activ, cache-ul de poze per tab, indexul din lightbox și
starea modalelor. Pozele se încarcă la cerere, per tab, și rămân în cache.

**`StickyNav`** — bara fixă. Taburile sunt măsurate după layout și cele care nu încap intră într-un
meniu „Mai multe". Măsurarea se reia după ce fonturile web se aplică; altfel primele lățimi sunt cele
ale fontului de rezervă și taburi care încap perfect ajung ascunse degeaba.

**`JustifiedGrid`** — rânduri de aceeași înălțime, ca la Flickr sau Google Photos. Lățimile vin din
`flex-grow` proporțional cu formatul fiecărei poze, **nu** din pixeli calculați: valorile fracționare
se rotunjeau independent în sus și rândul ieșea cu câțiva pixeli mai lat decât pagina, cu bară de
derulare orizontală. Ultimul rând, incomplet, nu se întinde forțat.

Înălțimea rândului crește cu lățimea ecranului (200px pe mobil → până la 460px pe desktop lat), ca
pozele să fie destul de mari cât să se citească dintr-o privire.

**`Lightbox`** — vizualizare pe tot ecranul:
- zoom 1× / 2× / 3× din click pe poză, rotița mouse-ului, butoane sau `+` / `−` / `0`
- zoom-ul se **ancorează în punctul de sub cursor**, nu în centrul pozei
- pan prin tragere; tranziția CSS e oprită cât timp tragi, altfel poza rămâne în urma cursorului
- o mișcare mai mare de 3px e considerată pan, nu click, deci tragerea nu declanșează zoom
- scroll-ul paginii e blocat cât e deschis
- click pe fundal închide, click pe poză zoomează
- săgeți animate, cu fade la schimbarea pozei (respectă `prefers-reduced-motion`)

**`PeopleModal`** — cropurile rotunde ale persoanelor detectate, cu numărul de poze. Click → pagina
persoanei.

**`PhotoActions`** — share, descărcare și inimă, la hover peste orice poză. Fiecare oprește
propagarea, ca să nu deschidă lightbox-ul din greșeală.

**`ReviewModal`** — nume, link social opțional, text.

## Favorite

`useFavorites` le ține în `localStorage`, cheie per galerie. Nu există conturi de invitat, iar
alternativa ar fi fost să ceri nume și email înainte de prima inimă — multă frecare pentru ceva ce e,
în esență, „vreau să regăsesc astea".

Compromisul, explicit: favoritele **nu trec pe alt dispozitiv** și **fotograful nu le vede**. Dacă
mirii ar trebui să-și trimită selecția pentru album, ar fi nevoie de stocare pe server.

## Panoul de admin

**`AdminTopBar`** — bara comună, cu comutatorul de temă la capăt. Eticheta mică de deasupra titlului se deduce din rol
(`Panou admin` / `Panou fotograf`) dacă pagina nu trimite alta: fotograful lucrează în același
panou, dar nu e panoul administratorului. Paginile cu context propriu
(`Persoane · <nuntă>`) trimit `label` și suprascriu.

**`AuthContext`** ține utilizatorul curent și expune `login`, `logout`, `refreshUser`,
`updateUser` și `RequireAuth`. `updateUser` scrie în contul din memorie o schimbare deja acceptată
de server (tema), în loc să receară `/me` pentru un singur câmp. `refreshUser` există pentru starea de plată: se schimbă sub aplicație (o galerie
creată consumă un credit, administratorul acordă un abonament din alt tab), deci paginile care o
afișează o recitesc în loc să creadă copia luată la autentificare.

**`WeddingFormPage`** — cea mai densă pagină. Formularul de detalii plus zona de upload. În timpul
procesării afișează trei bare de progres distincte: încărcarea propriu-zisă, extragerea arhivei și
detecția facială.

Polling-ul e proiectat pentru galerii mari: la fiecare tick cere doar contoarele (endpointuri ieftine),
iar lista completă de poze se reîncarcă rar. La 1500 de poze, altfel s-ar descărca lista întreagă la
fiecare 3 secunde.

Câmpurile rezervate administratorului — fotograf responsabil, dată de expirare, ștergerea galeriei —
apar doar dacă rolul e `superadmin`. Ascunderea din interfață e doar comoditate; refuzul real e pe
server.

**`PeopleManagerPage`** — persoanele detectate, cu reordonare prin drag & drop (`@dnd-kit`).
Cele ascunse automat apar separat, ca fotograful să le poată readuce.

**`PersonDetailPage`** — pozele unei persoane, cu posibilitatea de a scoate asocieri greșite și de a
alege manual poza principală.

**`FoldersManagerPage`** / **`FolderDetailPage`** — foldere și ordinea pozelor din ele.

**`AccountPage`** — schimbarea propriei parole. Containerul e la fel de lat ca al celorlalte
pagini (`max-w-4xl`), cu formularul îngustat separat: la `max-w-md` bara de sus n-avea loc să
pună titlul și link-urile de cont pe același rând, așa că se rupeau amândouă și pagina arăta
altfel decât tot panoul.

**`PhotographersPage`** — conturi de fotograf: creare, resetare parolă, ștergere. Doar
administrator. Fiecare rând spune dintr-o privire dacă acel cont mai poate crea galerii, iar
„Acces și plată" deschide `PhotographerBillingControls`: butoane rapide (+1/3/5 nunți, +1/6/12
luni) pentru după o plată, și două câmpuri cu valoare exactă pentru corecturi. Un cont nou își
deschide panoul singur — altfel nu e evident de ce fotograful nu poate crea nimic.

**`BillingPage`** (`/studio/plata`) — ce vede fotograful când rămâne fără galerii: starea curentă,
cele două metode de plată și adresa administratorului. Tot din acest fișier vine
`RequireWeddingAllowance`, care păzește ruta de galerie nouă: cine nu mai are nimic de cheltuit e
trimis aici în loc să completeze un formular pe care serverul l-ar refuza oricum cu 402. Formularul
tratează și 402-ul primit la trimitere, pentru cazul în care plata a expirat între timp.

## Clientul API

`lib/api.js`:
- toate cererile cu `credentials: 'include'` (sesiune pe cookie)
- citește `csrftoken` din cookie și îl trimite ca antet `X-CSRFToken`
- `ApiError` poartă status și corpul răspunsului
- `uploadWithProgress` folosește `XMLHttpRequest`, nu `fetch` — `fetch` nu oferă progres la încărcare

## Design

Tokenii sunt în `index.css`, în sintaxa CSS-first din Tailwind v4:

| Token | Rol |
|---|---|
| `--font-serif` | Cormorant Garamond — titluri |
| `--font-sans` | Work Sans — restul |
| `--color-bg` | fundal cald |
| `--color-surface` | carduri, bare |
| `--color-ink` | text principal |
| `--color-muted` | text secundar |
| `--color-gold` | accent, linkuri |
| `--color-border` | contururi |
| `--color-on-ink` | text peste un fundal plin `bg-ink` / `bg-gold` |
| `--color-danger` | acțiuni distructive |

## Temă deschisă / închisă

Butonul stă în `AdminTopBar`, deci pe fiecare pagină din panou, pentru ambele roluri.

**Setarea stă pe cont, nu în browser.** `AdminUser.theme` e sursa de adevăr; comutatorul o salvează
cu `POST /api/auth/theme/` și o aplică optimist, ca panoul să nu se schimbe o cerere mai târziu.
Așa, alegerea urmează fotograful pe laptopul pe care editează diseară, iar un calculator folosit
de doi oameni nu-i dă unuia tema celuilalt. **Implicit: deschisă** — panoul e desenat pe hârtie,
întunericul e o alegere explicită. Sistemul de operare nu e consultat.

`localStorage` păstrează doar `studio-theme-hint`: tema ultimului cont din acest browser, folosită
cât timp `/me` e încă pe drum, ca să nu clipească alb la fiecare încărcare. Nu e setarea, doar o
ghicire pentru primul cadru — când contul răspunde, valoarea lui câștigă. Pe `/studio/login` nici
măcar ghicirea nu se aplică: ecranul de autentificare nu aparține niciunui cont și se deschide
mereu deschis, deci nici nu are comutator.

**Doar panoul are temă.** `ThemeProvider` pune `data-theme="dark"` pe `<html>` **numai cât timp
e deschisă o rută `/studio`** și îl scoate în rest. Galeria publică e alt produs, cu paleta din
brief-ul de design: nu e a fotografului să o revopsească din panoul lui.

Tema înseamnă doar **redefinirea acelorași tokeni** sub `:root[data-theme='dark']` — utilitățile
Tailwind v4 citesc variabilele CSS, deci nu există o a doua serie de clase. Două capcane rezolvate
odată cu ea:

- **`text-white` peste `bg-ink` sau `bg-gold`** devenea invizibil: `ink` e aproape negru pe tema
  deschisă și aproape alb pe cea închisă. De aceea există `--color-on-ink`. Textul peste un voal
  `bg-black/NN` așezat pe o **poză** rămâne alb — acolo fundalul e poza, nu tema.
- **`color-scheme`** e setat pe rădăcină, altfel selectoarele native (`input[type=date]`,
  săgețile de la `type=number`, bara de derulare) rămâneau albe într-o pagină întunecată.

## Rulare

```bash
docker compose up -d          # totul
```

Public: `http://localhost:5173/nunta/<slug>` · Panou: `http://localhost:5173/studio/login`

Vite rulează cu `usePolling`, pentru că Docker Desktop pe Windows nu transmite evenimentele de
fișier din bind mount în container — fără asta, hot reload-ul nu vede modificările.

## Ce lipsește

- Fără paginare pe pozele publice: la 1500 de poze se încarcă toată lista dintr-o dată.
- Lightbox-ul afișează originalul, nu o variantă intermediară, deci încarcă fișiere de câțiva MB.
- Fără teste de componente.
