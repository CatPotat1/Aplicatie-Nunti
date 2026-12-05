# Baza de date

PostgreSQL 16. Schema e definită în `backend/*/models.py` și versionată prin migrațiile Django
(`backend/*/migrations/`). Nicio schimbare de schemă nu se face manual în bază — se scrie în model,
se generează migrația, se aplică.

## Schema

```mermaid
erDiagram
    AdminUser ||--o{ Wedding : "deține"
    Wedding   ||--o{ Photo : ""
    Wedding   ||--o{ Face : ""
    Wedding   ||--o{ Person : ""
    Wedding   ||--o{ Folder : ""
    Wedding   ||--o{ Review : ""
    Wedding   ||--o{ ZipImportJob : ""

    Photo  ||--o{ Face : "conține"
    Person ||--o{ Face : "grupează"
    Person }o--|| Face : "reprezentativă"

    Person ||--o{ PersonPhoto : ""
    Photo  ||--o{ PersonPhoto : ""
    Folder ||--o{ FolderPhoto : ""
    Photo  ||--o{ FolderPhoto : ""

    AdminUser {
        int id PK
        string email UK
        string full_name
        string role "superadmin | photographer"
        string password "hash Argon2"
        bool is_active
        datetime date_joined
        int wedding_credits "nunți plătite rămase"
        date subscription_until "ultima zi de abonament"
        string theme "light | dark"
    }

    Wedding {
        int id PK
        string slug UK "link public"
        string title
        int owner FK "AdminUser, null"
        string photographer_name "afișat public"
        string photographer_url
        date wedding_date
        int cover_photo FK "Photo, null"
        string landing_tab "highlights | all"
        date expires_at "implicit +1 an"
        datetime created_at
    }

    Photo {
        int id PK
        int wedding FK
        image image "original"
        image thumbnail
        int width
        int height
        string processing_status "pending | done | failed"
        text processing_error
        datetime uploaded_at
    }

    Face {
        int id PK
        int photo FK
        int wedding FK "denormalizat"
        int person FK "null până la grupare"
        json bbox "x1,y1,x2,y2"
        float_array embedding "512 dimensiuni"
        image crop_image "320px"
        float detection_score
        float sharpness
        float frontality
        float truncation
        float relative_size
        float quality_score "compus"
        bool clustered
    }

    Person {
        int id PK
        int wedding FK
        string name "etichetă opțională"
        int representative_face FK "Face, null"
        image representative_image "pentru cele manuale"
        bool representative_locked
        float_array centroid_embedding
        int face_count
        int order "drag and drop"
        bool is_manual
        float quality_score
        string visibility "auto | shown | hidden"
        bool auto_hidden
    }

    PersonPhoto {
        int id PK
        int person FK
        int photo FK
        bool added_manually
    }

    Folder {
        int id PK
        int wedding FK
        string title
        string kind "highlights | normal"
        int order
        int cover_photo FK "Photo, null"
    }

    FolderPhoto {
        int id PK
        int folder FK
        int photo FK
        int order
    }

    Review {
        int id PK
        int wedding FK
        string author_name
        string social_url
        text body
        datetime created_at
    }

    ZipImportJob {
        int id PK
        int wedding FK
        file zip_file "șters după extragere"
        string original_filename
        string status "pending | processing | done | failed"
        int total_images
        int processed_images
        text error
    }
```

## Ce face fiecare tabel

### `AdminUser` (`accounts`)
Conturile care se pot autentifica. `role` decide dacă vezi toate galeriile (`superadmin`) sau doar
pe cele proprii (`photographer`). Parola e stocată hash-uit cu Argon2 — niciodată în clar.

`theme` e aspectul panoului. Stă pe cont, nu în browser, ca să urmeze fotograful de pe un
dispozitiv pe altul și ca un calculator comun să nu-i dea unuia alegerea celuilalt.

`wedding_credits` și `subscription_until` sunt cele două metode de plată: câte galerii mai poate
crea contul, respectiv până când poate crea nelimitat. Nu există un câmp „tip de plată" — starea se
deduce din ele (vezi `AdminUser.billing_status`), tocmai ca să nu rămână în urmă în ziua în care
abonamentul expiră. Ambele se acordă manual de administrator.

### `Wedding`
O galerie. `slug` e cheia din link-ul public. `owner` leagă galeria de contul care o gestionează;
`null` înseamnă „neatribuită", vizibilă doar administratorului. `photographer_name` rămâne text liber
pentru afișare publică — e separat de `owner`, pentru că numele afișat nu trebuie să fie neapărat
numele contului.

### `Photo`
O poză încărcată. Ține originalul plus un thumbnail. `processing_status` urmărește detecția facială,
care rulează asincron după upload.

### `Face`
O față detectată într-o poză. Păstrează `embedding`-ul de 512 dimensiuni folosit la grupare și
semnalele de calitate pe baza cărora se decide dacă merită o poziție publică. **Nicio detecție nu se
șterge** — cele slabe rămân stocate și doar nu produc o persoană nouă.

### `Person`
O persoană dedusă din grupări. `centroid_embedding` e media fețelor ei, folosită la potrivirea
incrementală. `visibility` e decizia explicită a fotografului, iar `auto_hidden` e verdictul
algoritmului; cele două sunt separate tocmai ca o recalculare să nu suprascrie o alegere umană.

### `PersonPhoto` / `FolderPhoto`
Tabele de legătură many-to-many. O poză poate aparține oricâtor foldere și poate conține oricâte
persoane. `FolderPhoto.order` ține ordinea aleasă prin drag & drop în folder.

### `Folder`
Un tab pe pagina publică. `kind='highlights'` marchează folderul creat automat la fiecare galerie —
cel pe care aterizează invitații.

### `Review`
Mesaj lăsat de un invitat. Se citește doar din panoul de admin, nu apare public.

### `ZipImportJob`
Urmărește extragerea unei arhive încărcate. Fișierul se șterge după procesare; rândul rămâne ca
istoric și pentru bara de progres.

## Decizii de proiectare

**Embedding-urile stau în `ArrayField`, nu în pgvector.** La volumele actuale (~7000 de fețe per
nuntă) gruparea se face cu o singură înmulțire de matrice numpy și durează secunde. pgvector ar adăuga
o extensie de întreținut pentru un câștig pe care nu-l simțim încă; devine justificat peste ~50.000 de
fețe per nuntă.

**Plata stă pe cont, nu într-un tabel separat.** Nu există procesator de plăți: administratorul
încasează cum încasa și până acum și doar înregistrează rezultatul. Un tabel de tranzacții ar fi
adăugat un istoric pe care nimic nu-l citește. Dacă vreodată se integrează un procesator, acolo va
fi nevoie de el (pentru webhook-uri și reconciliere) — atunci, nu acum.

**`Face.wedding` e denormalizat.** S-ar putea deduce prin `photo.wedding`, dar aproape fiecare
interogare din grupare filtrează după nuntă, iar join-ul suplimentar se plătește de mii de ori într-un
import.

**Ștergerile sunt CASCADE de la `Wedding` în jos**, cu două excepții deliberate: `Wedding.owner` și
`Person.representative_face` sunt `SET_NULL`. Ștergerea unui cont nu trebuie să ia cu ea galeriile, iar
ștergerea unei fețe nu trebuie să șteargă persoana.

## Operațiuni uzuale

```bash
# migrații
docker compose run --rm backend python manage.py makemigrations
docker compose run --rm backend python manage.py migrate

# consolă SQL
docker compose exec db psql -U postgres -d wedding_gallery

# regrupare după modificarea pragurilor FACE_* (fără re-upload)
docker compose exec backend python manage.py recluster_wedding <id>
```
