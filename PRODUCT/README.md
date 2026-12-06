# Bookshelf

A digital bookshelf for fiction readers: browse novels and comics by genre, find a title even when you only remember a fragment of the story, and read the books that are free to read.

Built for the Information Retrieval Systems course (*Sistem Temu Kembali Informasi*, STKI). The backend uses **FastAPI**, data lives in **SQLite**, title search uses the **Vector Space Model** (TF-IDF + cosine similarity) in `app/ir/ir.py`, and story search uses TF-IDF over synopses plus synonym expansion in `app/ir/cerita.py`.

## Screenshots

![Bookshelf home page](docs/home.png)

| Search by story | World literature shelf |
|---|---|
| ![Search by story: “humanity fighting giants” finds Attack on Titan](docs/story-search.png) | ![World literature shelf, showing only books that are available to read](docs/world-literature.png) |
| **Book details** | **Reader** |
| ![Book details for Frankenstein](docs/book-details.png) | ![EPUB reader: Alice’s Adventures in Wonderland with John Tenniel’s illustrations](docs/reader.png) |

![The interface in Japanese](docs/japanese.png)

*The whole interface is available in 12 languages; above: Japanese.*

## Status: stage 4 complete

| Stage | Contents | Status |
| --- | --- | --- |
| 1. Core backend | FastAPI, SQLite, seeding, title & author search, suggestions while typing, sort orders, home page | Done |
| 2. Reader | EPUB/PDF/comic reader, My Shelf, series pages, KBBI dictionary | Done |
| 3. Admin & testing | Book upload, recommendations, search by story, moods, Open Graph, PWA | Done |
| 4. Optional | Accounts, sync, highlights & notes, bookmarks, OPDS | Done |

## Running it

Requires Python 3.10 or newer.

```bash
git clone https://github.com/111202214411-ux/Information-Retrieval-System.git
cd Information-Retrieval-System/PRODUCT
python -m venv .venv && source .venv/bin/activate   # optional; on Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

- Home page: https://127.0.0.1:8443
- API documentation: https://127.0.0.1:8443/docs
- Tests: `python -m pytest -q`

If the database does not exist yet, the server fills it automatically from `data/books.json` the first time it starts.

### HTTPS

Bookshelf runs over **HTTPS** (`run.py`, `app/tls.py`). On first start it creates a certificate in `storage/tls/` for `localhost`, `127.0.0.1`, the computer's name, and its Wi-Fi address, and renews it by itself when that address changes or the certificate is about to expire. **There is no HTTP port**: Bookshelf listens only on HTTPS (port 8443), and a plain-HTTP request is refused (400) rather than redirected, so passwords and session cookies never travel unencrypted.

So that the browser trusts the certificate without a warning, install [mkcert](https://github.com/FiloSottile/mkcert) once and start Bookshelf again:

```bash
sudo apt install mkcert libnss3-tools   # Linux Mint / Ubuntu; macOS: brew install mkcert nss
mkcert -install
python run.py
```

Without mkcert, Bookshelf signs the certificate with its own local CA (`storage/tls/ca.pem`). The site still uses HTTPS, but the browser shows a warning until that CA is imported as a trusted authority.

- **Phone or tablet on the same Wi-Fi:** `python run.py --host 0.0.0.0`, then open the `https://<laptop-IP>:8443` address printed in the terminal. To remove the warning on the phone, download `https://<laptop-IP>:8443/ca.crt` there (accept the warning once for this download) and install it as a CA certificate (Android: *Settings → Security → Encryption & credentials → Install a certificate → CA certificate*; iPhone: install the profile, then enable it in *Settings → General → About → Certificate Trust Settings*). With mkcert, the file is mkcert's root CA.
- **Cloudflare Tunnel:** point it at the HTTPS port and let it check the certificate:
  `cloudflared tunnel --url https://localhost:8443 --origin-ca-pool "$(mkcert -CAROOT)/rootCA.pem"`
  (without mkcert: `--origin-ca-pool storage/tls/ca.pem`). Readers use the tunnel's `https://` address; the session cookie is marked `Secure` and the domain gets an HSTS header.
- Options: `--host` (default `127.0.0.1`; `0.0.0.0` for the local network), `--port` (default 8443), `--tanpa-mkcert` (always use the local CA), `--reload` (restart when the code changes, for development).
- Browser data is kept per address, so readers who used an older version must sign in once at the new address; everything synced to the account comes back.

### Public access (any network, any device)

To let anyone open Bookshelf from mobile data or any Wi-Fi, publish the HTTPS port with **[Tailscale Funnel](https://tailscale.com/docs/features/tailscale-funnel)** (free, permanent address, no domain needed):

```bash
curl -fsSL https://tailscale.com/install.sh | sh      # install Tailscale (once)
sudo tailscale up                                     # sign in in the browser (once)
sudo tailscale funnel --bg https+insecure://localhost:8443   # publish Bookshelf (once; survives restarts)
tailscale funnel status                               # shows the public address
```

The address looks like `https://<computer-name>.<tailnet>.ts.net`. It stays the same, has a certificate every browser trusts, and works on any phone without installing anything. The first `tailscale funnel` command prints a link to turn on HTTPS and Funnel for your account; open it once. `https+insecure` only refers to the hop inside the laptop (Tailscale → `localhost:8443`); readers always get Tailscale's valid certificate. To stop publishing: `sudo tailscale funnel reset`.

- The laptop must be on, connected to the internet, and running `python run.py`.
- `/admin` stays reachable only on the laptop itself: requests through a tunnel arrive with a public address (`….ts.net`, `….trycloudflare.com`) and get 404.
- A Cloudflare quick tunnel (`cloudflared tunnel --url https://localhost:8443 --origin-ca-pool "$(mkcert -CAROOT)/rootCA.pem"`) also works from any network, but its `trycloudflare.com` address changes every time it starts.
- For a site that stays online when the laptop is off, run Bookshelf on a server (a VPS) with the same `python run.py --host 0.0.0.0` and a domain name.

Accounts need no configuration; their data lives in the same database (`data/bookshelf.db`).

The interface is in **English by default**. Readers can switch to any of the 12 languages with the globe button in the top bar; the choice is remembered in the browser and, once signed in, in the account.

## Home page features (stage 1)

- One search box for **titles and author names**, with **suggestions while typing** (↑ ↓ Enter Esc). The `/` key jumps to the search box.
- Ranked title search (VSM) that handles different word forms (stemming) and partial words. Matching words are highlighted in yellow.
- Author search without stemming that tolerates old Indonesian spelling (`oe→u`, `dj→j`, `tj→c`) and one-letter typos. If no title matches, the shelf shows that author's books right away.
- **16 genre** chips and illustrated **Explore genres** cards in a single row that scrolls sideways (arrow buttons on wide screens, swipe on phones; four cards visible on a laptop, the next card peeks in on smaller screens). Choosing a genre shows a **Subgenre** row (see *Genres and subgenres* below).
- Under the list title (for example *All books*): two compact drop-down buttons side by side, **Type** (*All / Novel / Comic*) and **Availability** (*All / Available / Not available*), styled like the *Sort by* control. They work with the mouse, touch, and keyboard (↑ ↓ Home End Esc). *Available* means the book can be read for free on Bookshelf; *Not available* means it is in the catalog only (details and synopsis). The Availability menu shows how many books of the current list fall in each group. Both choices also apply to search results, genres, My Shelf, and collections, and are kept in the URL (`?jenis=komik&tersedia=ya`).
- A wooden shelf with **covers facing forward**. Books without an image get a generated cover from their title and author.
- A **footer** at the bottom of the home page: a short description of Bookshelf, link columns (*Explore*: all books, free to read, novels, comics, world literature, search by story; *My Shelf*: its tabs; *Account & help*: sign in, create account, forgot password, source code, API documentation), a note on which books are free to read and where their texts come from (Wikisource, Standard Ebooks), the copyright line, the language picker, and *Back to top*. Links inside Bookshelf switch the view without reloading the page.
- Details panel (a bottom sheet on phones): clickable author, series, synopsis, related books, and a Share button.
- **On phones** (tested at 320 and 360 px wide, light and dark, left-to-right and right-to-left): the logo and the four round buttons (My Shelf, account, theme, language) share one row above the search box; the header slides away while scrolling down and comes back when scrolling up; the details sheet stacks its buttons (*Read now* + Share, *Save to My Shelf*, *Collections* + *Save offline*); My Shelf tabs scroll sideways with the active tab kept in view; nothing is wider than the screen.
- **On tablets and narrow windows** (641–1100 px): the header buttons become the same round icons next to the search box, so the header never pushes the page wider than the screen.
- Sort orders: most relevant, title A–Z, newest year, recently added.
- Light/dark mode; the page address follows the filters (shareable, and the Back button works).

## Reader features (stage 2)

The **Read now** button appears only for books with access level `domain_publik` (public domain) or `izin` (permission granted) whose file has been attached. The contents of `katalog` (catalog-only) books are never sent; `/baca/{id}` redirects to their details.

- **EPUB novels** (epub.js): page by page, Light/Sepia/Dark themes, font size, Serif (Literata)/Sans (Figtree), line spacing, table of contents, reading percentage.
- **PDF novels** (PDF.js): one page fitted to the screen, table of contents from the PDF bookmarks.
- **CBZ comics**: reading direction **left→right, right→left (manga), or scroll**, adjustable per comic. Two pages at once on wide landscape screens (the cover stays alone), double-tap to zoom, the slider is mirrored in right→left mode, and a **Continue to the next volume** button at the end of a volume.
- Tap the left/right side or the arrow buttons to turn pages; tap the middle to hide the bars.
- **Dictionary**: double-tap a word in an EPUB → *Meaning in KBBI* (opens the official online Indonesian dictionary, KBBI Daring) and *Copy*. Old spellings are converted first (`djalan` → `jalan`, `soedah` → `sudah`) so classic works still find their words. Definitions are not copied into the app. For books in other languages, the link goes to Wiktionary in that language instead.
- **Last position** is saved; when the book is opened again, *Continuing from where you left off* appears (with a *Start from the beginning* option). At 90% the reader offers *Mark as finished*.
- **Share** in the reader copies a link to the current chapter/page (`/baca/12#bab-3`, `/baca/30#hal-5`).

On the home page:

- **My Shelf** (button in the top bar): three shelves, *Reading*, *Want to read*, and *Finished*, with the Type filter and sort orders. The status is chosen in the book details; opening the reader automatically puts a book on *Reading*.
- **Continue reading** on the home page, with progress bars.
- **Series pages** (`/?seri=penjaga-menara-angin`, click the series name in the book details): all volumes in order, a progress/finished mark on each cover, and a *Continue volume n* button.
- Book details: the button changes to *Continue · 42%* or *Read again*.

My Shelf and reading progress are stored in the browser's `localStorage`; with an account (stage 4) they are also synced to other devices.

### Readable sample books

Because the original works' files were not available, `scripts/make_demo_files.py` creates ten sample books whose stories and pictures were made for this project (publisher *Bookshelf (contoh)*, author *Tim Bookshelf*). Every genre has at least one, and all three comic reading directions have an example:

| Title | Type · genre | Format | Good for trying |
| --- | --- | --- | --- |
| Surat dari Kota Hujan | Novel · Drama | EPUB | themes, fonts, dictionary, table of contents |
| Payung Kuning di Halte Sembilan | Novel · Romance | EPUB | |
| Rumah Nomor Tiga Belas | Novel · Horror | EPUB | |
| Sinyal dari Orbit Tujuh | Novel · Science fiction | EPUB | |
| Catatan dari Bukit Kapur | Novel · Mystery | PDF | PDF reader, bookmarks |
| Kurir Sepeda dari Kotagede | Novel · Historical | PDF | |
| Penjaga Menara Angin 1–2 | Comic · Fantasy | CBZ right→left | manga, two-page spreads, series, next volume |
| Robo Warung | Comic · Comedy | CBZ left→right | regular comics |
| Pendekar Layang-Layang | Comic · Action & adventure | CBZ scroll | webtoon format |

On the shelves (home page, genres, Novel/Comic), books by *Tim Bookshelf* always come first and their covers carry a **BOOKSHELF TEAM** ribbon; the chosen sort order still applies within each group. Search results are still ordered by relevance. The author name is set in `TIM_BOOKSHELF` (`app/config.py`).

The files are already in `data/demo/`; run the script again to recreate them. Each book's illustrated cover is in `data/demo/sampul/<file-name>.jpg` (600×900) and is embedded into the EPUB, PDF, and CBZ by the script; if the image is deleted, the script falls back to a plain cover made from the title. Remove an entry from `data/books.json` if you do not need it.

**Covers made by the team.** All Indonesian public-domain books (*Azab dan Sengsara*, *Student Hidjo*, and the five additional books below) use covers drawn by the Bookshelf team (`scripts/make_pd_covers.py`), because the first-edition covers are not available in the public domain. The `keterangan_sampul` field in `books.json` (or in the /admin form) shows a **Not the original cover** note under the cover and an explanation in the book details.

**Public-domain files.** The EPUB texts of *Azab dan Sengsara* (complete, 9 chapters) and *Student Hidjo* were exported from Indonesian Wikisource (Wikisumber) and stored in `data/domain-publik/`. *Student Hidjo* only contains chapters I–IV because Wikisource has not transcribed the later chapters yet; the book has `"tidak_lengkap": true` and a `keterangan_isi` in `books.json` (shown as an **Incomplete** badge and an explanation box in the book details), and its EPUB has a *Catatan Bookshelf* (Bookshelf note) page added with `scripts/catatan_epub.py`.

**Additional public-domain books.** Five more books were taken from Wikisource. The rule: their creators died more than 70 years ago, which makes them safe under Indonesian Copyright Law No. 28 of 2014, rather than merely having been published more than 50 years ago. That is why *Sitti Nurbaya* (Marah Rusli, died 1968) stays catalog-only even though its text is on Wikisource.

| Title | Creator (died) | Notes |
| --- | --- | --- |
| Memutuskan Pertalian (1932) | Tulis Sutan Sati (1942) | Text from the 1978 reprint. That reprint's front matter and foreword were removed. |
| Tjerita Si Umbut Muda | Minangkabau *kaba*, rendered in Indonesian by Tulis Sutan Sati | Text from the fourth printing (1969). Its front matter was removed and a license box added. |
| Si Djamin dan Si Djohan (1918) | Merari Siregar (1941) | Complete, with the original printing's pictures. The extra piece *Penghiboer Hati* by J. Paimin was removed because his year of death is unknown. |
| Zonder Lentera (1930) | Kwee Tek Hoay (1951) | Complete: foreword, chapters I–X, and closing. |
| Pembalesan Kedji | Hauw San Liang, pen name Tjoe Bou San (1925) | Complete: 30 chapters and closing. |

- Every book with removed parts has a *Catatan Bookshelf* page explaining what was removed and why.
- Some candidates were left out. *Sengsara Membawa Nikmat* and *Tjinta dan Hawa Nafsoe* have not been transcribed on Wikisource yet, and *Doea Kapala Batoe* turned out to be non-fiction.
- The text of all five books is searched by *Search by story*. Each also has one test query in `data/uji_cerita.json`.

All Indonesian public-domain EPUBs are rebuilt from their raw exports (`data/domain-publik/mentah/`) with `python scripts/siapkan_domain_publik.py`, which runs `scripts/rapikan_wikisumber.py`: a new title page (title, author, edition, text source), consistent chapter headings that always start on a new page, a table of contents without bullets and with page numbers, a license box at the start that follows the theme, footnotes with a separator line, leftover hyphenation from the scans fixed, messages for wiki editors removed, and a short *About* page. The reader also makes every colored box inside an EPUB follow the theme.

**Novel layout.** EPUBs are always shown as a single page in the middle of the screen (at most ±800 px wide, never split into left and right pages) with justified paragraphs; chapter headings and text that is meant to be centered stay centered. Two-page spreads are only for comics.

**Page numbers in the table of contents.** The *Contents* panel shows each chapter's page number in every format: PDFs and comics use their real pages, while EPUBs (whose text reflows to fit the screen) are divided into fixed pages of ±1,500 characters (`HURUF_PER_HALAMAN` in `static/reader.js`), roughly one printed page, so the numbers are the same on any screen and font size. The bottom bar shows `p. n of N` and the current chapter, and tables of contents inside the book (e.g. Wikisource's *Daftar Isi*) also get page numbers. The page division is stored in the browser so it is not recalculated.

**Replacing a cover.** Overwrite the image in `data/demo/sampul/` with the same name and restart the server. When the server starts, Bookshelf checks `books.json` and the book and cover files it refers to; if anything changed, the catalog is reloaded automatically (its fingerprint is stored in `storage/.seed-sidik`). Cover URLs carry `?v=`, so the browser shows the new cover immediately instead of a cached copy. Also run `python scripts/make_demo_files.py` if the covers inside the EPUB/PDF/CBZ files should change too.

### Attaching real book files

For **public-domain** works (for example *Student Hidjo* or *Azab dan Sengsara* from Wikisource) or books **with permission**:

```bash
python scripts/attach_file.py "Student Hidjo" ~/Downloads/student-hidjo.epub --domain-publik
python scripts/attach_file.py 31 volume1.cbz --izin --sampul-baru
```

A book can be chosen by id, slug, or title. The script checks the file's contents (not its name), copies it to `storage/ebooks/`, and takes the cover from the file (EPUB: the cover image in the OPF, PDF: the first page, CBZ: the first image). Restart the server afterwards. It can also be done in `data/books.json` with a `"file": "demo/file-name.epub"` field (relative to the `data/` folder).

A CBZ comic is simply a zip of `.jpg/.png/.webp` images; page order follows the file names naturally (`2.jpg` before `10.jpg`). If a comic has two panel layouts, put them in `ltr/` and `rtl/` folders inside the zip (with the same number of pages). The reader then uses the layout that matches the chosen direction: in *left → right* panel 1 is on the left, in *right → left* panel 1 is on the right (only the panel positions move; the artwork inside a panel is not mirrored), and pages in the two-page view follow the same direction. All of the team's sample comics are made this way. A CBZ with only one layout can still be read; the direction choice then only reverses the page order.

## Stage 3 features

### Search by story

The **"Remember the story but not the title?"** box on the home page accepts a description of the story in everyday language:

| What the reader types | Top result |
| --- | --- |
| tentara yang melawan para raksasa (*soldiers fighting giants*) | Attack on Titan |
| umat manusia melawan raksasa (*humanity fighting giants*) | Attack on Titan |
| motor merah (*red motorbike*) | Akira |
| geng motor mengalahkan kekuatan supernatural (*biker gang defeating supernatural powers*) | Akira |

How it works (`app/ir/cerita.py`):

1. Document = synopsis + keywords (keywords are counted twice).
2. The same preprocessing as title search: case folding, tokenization, stopwords (plus common words from readers' sentences such as *seorang, bisa, jadi*), and Nazief–Adriani stemming validated against a dictionary.
3. Sublinear TF-IDF `w = (1 + log10 tf) × log10(N/df)` and cosine similarity.
4. **Synonym expansion** from `data/sinonim.json` (*tentara ↔ pasukan, prajurit*; *supernatural ↔ psikis, gaib*), with weight 0.6.
5. A **coverage** bonus (how many query words were found) and a **phrase** bonus (keywords such as *motor merah* that match as a whole).
6. Results scoring less than 35% of the top result are dropped. If the top result matches two or more parts of the story, books that match only one word are dropped too. Example: *si rambut kuning yang ingin menjadi kepala desa* (*the blond kid who wants to become village chief*) shows only Naruto, without other books that happen to contain *desa* (village) or *kuning* (yellow).

Tip for writing keywords: also include **memorable character traits** (*rambut kuning* "blond hair", *topi jerami* "straw hat", *anak berkacamata* "boy with glasses"), because readers often remember characters by how they look rather than by name.

**Full text of public-domain books** (`app/ir/isi.py`). For `domain_publik` books whose file is an Indonesian-language EPUB (currently seven books, including *Azab dan Sengsara* and *Student Hidjo*), the system also reads the full text. So scenes, characters, or places that the synopsis does not mention can still find the book.

| What the reader types | Top result | Found in |
| --- | --- | --- |
| anak muda pergi ke negeri belanda untuk belajar (*young man goes to the Netherlands to study*) | Student Hidjo | text of Chapter I |
| sungai di sipirok (*river in Sipirok*) | Azab dan Sengsara | text of Chapter 1 |
| gadis dipaksa menikah dengan lelaki kasar dari medan (*girl forced to marry a rough man from Medan*) | Azab dan Sengsara | synopsis + text of Chapter 7 |

1. The EPUB text is cut into passages of ±120 words that never cross a chapter boundary. The cover, table of contents, license notes, and Bookshelf notes are skipped. Chapter headings are included.
2. The same preprocessing: stopwords, dictionary-validated stemming, and synonyms.
3. Passage score = **IDF-weighted coverage**, i.e. the sum of the idf of the query words present in the passage divided by the sum of the idf of all query words. A passage only counts if its score is ≥ 0.6 and it contains at least two query words. Common words such as *rumah* (house) contribute little.
4. Merging with the synopsis results:
   - a book that also matches by synopsis gets an extra 0.2 × coverage;
   - a book that matches only by its text gets a score of 0.4 × coverage, and is only shown if that score is ≥ half the top score.

   Long texts contain many common words, so this rule keeps books whose synopsis really describes the query on top. *Santri di pondok pesantren* (*a student at an Islamic boarding school*) still shows only Negeri 5 Menara.
5. Results show the chapter and the matching words (*in the text, Chapter I: **anak**, **muda***). If a book matches only by its text, a short excerpt of the passage is shown as well.

**World literature: the whole story is searchable too.** The 32 world classics are indexed the same way, by their full English text (±8,000 passages, English tokenization), so a query about any scene finds the book: *croquet with flamingos* → Alice (chapter VIII), *stake through the heart* → Dracula, *Weena* → The Time Machine. For Indonesian queries, `data/alur.json` holds a hand-written Indonesian **plot summary per scene** for each of these books (345 scenes), indexed as extra passages: *kroket dengan flamingo* → Alice, *pasak di jantung vampir* → Dracula, *ular di tali lonceng* → The Adventures of Sherlock Holmes. Such results say *in the plot summary* instead of naming a chapter. Rules that keep the long English texts from overruling the synopses:

- a book that matches only by its text needs ≥ 80% of the query (IDF-weighted) in one passage **and** at least two query words, unless the single word appears in only one book (a character name such as *Weena* or *Raskolnikov*);
- its score is `0.25 × coverage + 0.05 × matched words (max 4) + 0.08 if the words are close together + 0.02 per extra matching passage (max 5)`, so a synopsis that describes the query still comes first (*woman forced to marry to pay her father's debt* stays Siti Nurbaya, not Pride and Prejudice);
- a book that already matches by its synopsis only gets a bonus from the English text when ≥ 80% of the query is in one passage **and** the words are close together, number four or more, or include a rare word (found in at most two books, such as *doubloon*). Three common words scattered over one page of a long novel are not evidence of a scene;
- a book that matches only by its text follows the same rule (close together, four or more words, or a rare word);
- other results must cover at least as many query words as the top result, from the synopsis (two words are enough) or from the text (as many as the top result). When the top result is a single unsplit phrase (Chinese or Japanese queries without spaces), other results need at least 60% of the top score instead of 50%. The semantic model may only reorder results when the top lexical result matches several query words, not add books that contain none of them. This keeps *humanity fighting giants* → Attack on Titan alone, even though *The War of the Worlds* mentions humanity and fighting machines.

`data/uji_isi_dunia.json` holds 36 scene queries (English and Indonesian) whose answers are not in any synopsis; all 36 rank the right book first (`tests/test_bahasa.py`). The other evaluations are unchanged: 58/58 Indonesian queries and P@1 = 1.00 in all 11 other languages.

Copyrighted books are never indexed by their text. The text indexes are built when the server first starts (±15 seconds for all 39 public-domain books) and saved in `storage/.indeks-isi-*.pkl`, so later starts take about a second; they are only rebuilt when an EPUB file changes. The test queries (now 58) still give P@1 = 1.00 and MRR = 1.000 with the book text included. A book that matches only by its text is only shown if nearly all of the query words (coverage ≥ 0.8) are in one passage.

Each result shows its reason, for example *matches: **geng motor**, **kekuatan psikis***. If someone types a long sentence into the title search box, the page offers to search by story instead.

**Evaluation** (useful for the STKI report): `data/uji_cerita.json` holds 58 test queries with the correct title.

```bash
python scripts/evaluasi_cerita.py                 # P@1 = 1.00 | P@3 = 1.00 | MRR = 1.000
python scripts/evaluasi_cerita.py --tanpa-sinonim # P@1 = 0.95 (queries such as "kisah para perompak" fail)
```

Perfect numbers are expected here because the catalog is small and the queries were written for this data; add queries from classmates to make the evaluation more honest.

**Semantic search (optional).** If `sentence-transformers` is installed and the server is started with `BOOKSHELF_SEMANTIK=1`, the reader's sentence is also compared in meaning with the synopses using the `intfloat/multilingual-e5-small` model, and both rankings are combined with **Reciprocal Rank Fusion** (k = 60). Without it, the app automatically uses TF-IDF + synonyms only. This path has been tested with a stub encoder, but not with the real model, because the model could not be downloaded in the environment where this project was built.

### Genres and subgenres

The catalog uses **16 main genres**, each with its own subgenres. There are 79 subgenres in total, and no subgenre name is repeated, so every subgenre knows its parent genre. The list is in `GENRE_TREE` (`app/config.py`).

| Genre | Subgenres |
| --- | --- |
| Fantasy | Epic fantasy, Other worlds, Magic, Mythology, Folk tales |
| Science fiction | Space, Dystopia, Post-apocalyptic, Cyberpunk, Steampunk, Robots & mecha, Time travel |
| Horror | Ghosts, Supernatural, Indonesian folk mysticism, Gothic, Monsters, Zombies |
| Mystery | Detective, Crime, Cozy mystery, Legal & courtroom |
| Thriller | Psychological, Espionage, Conspiracy, Disaster & survival |
| Romance | Teen romance, Romantic comedy, Historical romance, Religious romance, Tragic love |
| Action & adventure | Exploration, Pirates & the sea, War, Western, Journeys |
| Martial arts | Indonesian silat, Wuxia, Cultivation, Ninjas & samurai |
| Superhero | Local heroes, Hero teams, Antihero |
| Comedy | Situational comedy, Satire, Parody, Slapstick |
| Drama & everyday life | Family, School, Friendship, Slice of life, Food, Music & art, Sports, Workplace, Medical |
| Young adult | Coming of age, Teen lit, Campus life, Chasing dreams |
| Children | Fairy tales, Fables, Children's adventure, Picture stories |
| Religious & spiritual | Islamic boarding school, Inner journey, Inspiring role models |
| Historical | Indonesian kingdoms, Colonial era, War of independence, World history, Fictional biography |
| Literature | Classic literature, World literature, Contemporary literature, Magical realism, Social criticism, Politics & exile, Epistolary |

The names are stored in Indonesian in `app/config.py` and translated in the interface; the table shows the English interface names.

- Every book has one main genre, at most **three** additional genres, and several subgenres. For example, *Negeri 5 Menara* is Drama & everyday life + Young adult + Religious & spiritual, with the subgenres Islamic boarding school, Friendship, Chasing dreams, and Coming of age.
- Seven genres were added later: Thriller, Martial arts (originally *Silat & wuxia*), Superhero, Young adult, Children, Religious & spiritual, and Literature. Each has its own card illustration, drawn in the same style (`static/genres/`). *Si Buta dari Gua Hantu* and *Panji Tengkorak* now have Martial arts as their main genre, and *Gundala Putra Petir* has Superhero.
- On the home page, choosing a genre shows a **Subgenre** row (`/?genre=Sastra&sub=Sastra+klasik`). Subgenres without books are still shown, dimmed, so the list is complete. Subgenres in the book details are clickable.
- Subgenres also count as keywords in *Search by story*. For example, *cerita silat* (*martial arts stories*) finds all three silat comics. The test queries (now 58) still give P@1 = 1.00.
- In the admin page, the subgenre choices follow the main genre and the additional genres that are ticked.

### Recommendations

- **Related books** in the book details (`/api/books/{id}/mirip`): a combined score from the same series (the next volume first), the same author, genre, mood, and synopsis similarity (TF-IDF cosine). Every book comes with a reason, for example *Volume 2 of the series Tetralogi Laskar Pelangi* or *Both are comedies*.
- **Recommended for you** on the home page (`/api/rekomendasi`): computed from My Shelf (Finished weighs 1, Reading 0.8, Want to read 0.5). Books already on My Shelf are not suggested again, and each suggestion says *because you read …*. The *Tim Bookshelf* label gets a small weight so the sample books do not dominate.

### Moods and content warnings

- Every book has 1–3 **moods** (Heartwarming, Funny, Romantic, Thrilling, Scary, Sad, Adventurous, Thought-provoking). The **Mood** row on the home page filters the shelf by mood (`/?suasana=Lucu`), and can be combined with Novel/Comic and genre.
- **Content warnings** (Violence, Blood & gore, Death, Sexual violence, Drugs, War, Discrimination) are shown collapsed in the book details, so they do not spoil the story.
- Fields in `data/books.json`: `"suasana": [...]` (moods) and `"peringatan": [...]` (warnings), using the Indonesian names. Values that are not in the official list (`app/config.py`) are ignored. The ratings for the 28 original catalog books were written from general knowledge of their stories; check them again before serious use.

### Admin page

Open **https://127.0.0.1:8443/admin** on the computer that runs the server. The admin page and every `/api/admin/*` endpoint only answer requests that come from that computer itself (`127.0.0.1`/`::1`, with no proxy headers). From another device on the Wi-Fi, or through a tunnel such as Cloudflare, they answer **404**, as if the page did not exist. To allow remote admin access on purpose (only behind HTTPS), start the server with `BOOKSHELF_ADMIN_JARAK_JAUH=1`. The admin token comes from the `ADMIN_TOKEN` variable; if it is empty, a random token is created once and stored in `storage/.admin-token` (its location is also printed when the server starts).

- **Add a book** with synopsis, keywords, moods, warnings, series, file (EPUB/PDF/CBZ, at most `MAX_UPLOAD_MB`, 50 MB by default), and cover. If no cover is given, it is taken from the file.
- **Attach/replace the file and cover** of any book. For catalog-only books, the page asks whether the work really is in the public domain before making it readable.
- **Delete** books added by the admin.
- Admin books get ids from 10001 and are **not lost** when the catalog is reloaded from `books.json`. Books from `books.json` always get ids 1, 2, 3, … in file order, so links and readers' shelves do not shift. Files/covers attached to `books.json` books are recorded in `storage/lampiran.json` and re-attached after seeding.

### Link previews and offline mode

- **Open Graph**: links to `/?buku=12`, `/?seri=…`, and `/baca/12` shared on WhatsApp/Telegram/X show the title, a short synopsis, and the cover. The tags are written by the server (the `<!--META-->` marker in `index.html` and `reader.html`). The home page uses `static/og.png`.
- **PWA**: Bookshelf can be installed as an app (manifest + icons). The service worker (`static/sw.js`, served at `/sw.js`) keeps the home page available offline, and **books that have been opened can still be read**: all pages of a comic are downloaded in the background the first time it is opened, and EPUB/PDF files are stored whole. Book details show an *Available offline* mark. Code and data are still fetched from the network first when online, so there are no stale versions.
- Stage 1/2 databases are upgraded automatically (new columns are added with `ALTER TABLE` when the server starts).

## Stage 4 features

### Accounts and sync

**Browsing the catalog is open; everything else requires signing in** (`app/gerbang.py`).

| Without an account (guest) | Sign-in required |
| --- | --- |
| Home page, title/author search, search by story, genres, moods, series, book details, covers, browsing the OPDS catalog | Reading (`/baca/{id}`, files, manifest, comic pages), My Shelf, continue reading, recommendations, highlights, notes, bookmarks, sync, OPDS downloads |

Guests see a sign-in banner on the home page, **Sign in to read** and **Save to My Shelf** buttons (with a lock icon) in the book details, and a sign-in prompt in My Shelf. Pages that require signing in redirect to `/masuk?lanjut=<address>`; after signing in or creating an account, the reader goes straight back to where they were heading (only addresses on this site). A shared `/baca/12` link still shows that book's preview. APIs that require signing in answer 401. After signing in, the name button in the top bar opens the account window.

- What is synced: My Shelf, reading positions, highlights & notes, and bookmarks. Reader display settings (theme, font size) stay per device.
- When signing in for the first time in a browser, the data already in that browser is **merged** into the account.
- How it works (`static/store.js`, `POST /api/sinkron`): every item has a modification time `t`; the browser sends what changed since the last sync, the server keeps the newer version (*last write wins*) and answers with everything that changed since `sejak`. Deletions are stored as *tombstones* (`isi: null`) so they are deleted on other devices too. Sync runs 2.5 seconds after a change, when the tab is left, and every minute. The reader waits for the first sync (at most 2 seconds) so reading positions from other devices are used immediately.
- Signing out removes the reading data from that browser (safe for shared computers); the data stays in the account. If the session expires and another account signs in, the previous account's data in that browser is not mixed in.
- In the account window: sync now, download a copy of the data (JSON), change password (signs out other devices), delete the account with all its data.
- Security: passwords are stored as salted **scrypt** hashes; sessions are random tokens in an `HttpOnly; SameSite=Lax` cookie (+ `Secure` over HTTPS) and the server stores only their hash (valid for 60 days); endpoints that change data only accept JSON, so they cannot be triggered by forms on other sites; failed sign-ins are limited to 10 per 10 minutes per username and per IP. Account data is not stored by the service worker.

### Profile: character and color

In the account window (click the name in the top-right corner), **Edit profile** opens the choices:

- **42 characters** in 4 groups (tabs above the list):
  - All (42): every character at once, grouped by heading (the default tab);
  - People (10): Knight, Wizard, Astronaut, Detective, Ninja, Pirate Parrot, Diver, Magician, Pilot Dog, Queen Bee;
  - Animals (16): Bookworm Cat, Owl, Fox, Explorer Bear, Panda, Penguin, Rabbit, Orangutan, Komodo Dragon, Frog, Elephant, Tiger, Koala, Deer, Duck, Turtle;
  - Fantasy (8): Little Dragon, Robot, Unicorn, Alien, Firebird, Magic Mushroom, Little Star, Flying Saucer;
  - Spooky & silly (8): Ghost, Giggles, Little Vampire, Spooky Pumpkin, Mummy, Bat, Toast, Donut.

  Readers can also use just their initial (the default for new accounts).
- **12 background colors**: green, blue, purple, red, orange, yellow, pink, gray, teal, navy, brown, and olive.
- **Display name**.

The preview changes immediately, before saving. The profile is stored in the account (`POST /api/akun/profil`), so it follows the reader to other devices and appears on the account button and in the account list on the admin page. All characters are hand-drawn SVGs in `static/avatar.js`. The server only accepts character ids and colors from the `KARAKTER` and `WARNA` lists (`app/routers/akun.py`).

### Highlights, notes, and bookmarks

- **Highlights (EPUB):** select text (long-press on touch screens) → pick one of four colors, or **Note** to highlight and write a note at once. Tapping a highlight opens a menu to change its color, edit the note, or delete it (with *Undo*). Selecting a single word still shows the dictionary link.
- **Bookmarks (all formats):** the bookmark icon in the top bar or the **B** key. The icon is filled when the current page is bookmarked.
- The reader's left panel has **Contents · Highlights · Bookmarks** tabs; every item can be tapped to jump to its place.
- On the home page: My Shelf has a **Highlights & bookmarks** tab (grouped by book), and the book details show that book's highlights and bookmarks. Their links open the reader at the exact place (`/baca/17#sorotan-<id>`, `#penanda-<id>`).
- Highlight positions are stored as EPUB CFIs, so they stay accurate when the font size or screen changes.

### OPDS catalog

Bookshelf can also be opened from ebook reader apps that support **OPDS 1.2** (KOReader, Thorium Reader, Moon+ Reader, Calibre). Add `https://<server-address>:8443/opds` as a catalog (if the app rejects the local certificate, install `ca.crt` on the device as described under *HTTPS*, or use the tunnel's address).

- Catalog root (feed titles are in Indonesian): *Bisa dibaca gratis* (free to read), *Semua buku* (all books), *Novel*, *Komik* (comics), *Menurut genre* (by genre).
- Every book carries its title, author, genre, year, publisher, synopsis, and cover. Only public-domain/permitted books have a download link (`/opds/unduh/{id}`), with the correct file type (EPUB/PDF/CBZ). Catalog-only books are still listed, without a download link. One page holds 50 books (`rel="next"`).
- Browsing the catalog needs no account; **downloading requires signing in**. OPDS apps use HTTP Basic: on download the server answers 401 + `WWW-Authenticate`, and the app asks for the Bookshelf username and password (in KOReader/Thorium they can also be entered when adding the catalog). A correct pair is remembered in memory for 10 minutes (only its hash) so scrypt is not computed on every request; failed attempts are rate-limited too.
- Search in the app uses **OpenSearch** (`/opds/opensearch.xml` → `/opds/cari?q=`). The query is searched with the title/author VSM; if no title matches, it is searched as a story description (so "ninja yang ingin menjadi hokage" — *ninja who wants to become Hokage* — still finds it).

## More features (after stage 4)

**Forgot your password.** Two ways, and neither needs another account or another device (so it works even when Bookshelf has only one account):

1. **Recovery code (always available).** Right after signing up, Bookshelf shows a 16-character recovery code **once**, with *Copy* and *Download (.txt)*; the reader must tick *I've saved this code* before continuing. On *Sign in → Forgot your password?*, the username + this code + a new password set the new password and sign out every old session. The code does not expire but works **once**: after it is used, a new code is shown the same way. A lost code can be replaced from the account window → *Recovery code* → *Create a new recovery code* (the old one stops working immediately). The server stores only a hash of the code.
2. **Code by email (optional).** If the server owner has set up email sending (see below), readers can add a **recovery email** in the account window (password required, then a 6-digit code is sent to that address to verify it). On *Forgot your password?* they choose *Email me a code*, and a 6-digit code valid for **15 minutes** is sent to that address. The page gives the same answer whether or not the account exists or has an email, so it cannot be used to find out who uses Bookshelf. At most 3 emails per username (10 per IP) every 10 minutes. Recovering by email also replaces the recovery code.

If a reader has neither, the admin creates a **temporary password** at `/admin` → *Reader accounts*.

**Setting up email sending (optional).** Create `storage/email.json` (it is not committed to git):

```json
{ "host": "smtp.gmail.com", "port": 587, "user": "youraddress@gmail.com",
  "sandi": "the 16-letter app password", "dari": "Bookshelf <youraddress@gmail.com>" }
```

For Gmail, turn on 2-Step Verification, then create an **app password** at <https://myaccount.google.com/apppasswords> and use it as `sandi` (not your normal Gmail password). Port 587 uses STARTTLS; port 465 uses SSL. The same values can be given as environment variables `BOOKSHELF_SMTP_HOST`, `BOOKSHELF_SMTP_PORT`, `BOOKSHELF_SMTP_USER`, `BOOKSHELF_SMTP_SANDI`, `BOOKSHELF_SMTP_DARI`. Restart `run.py` afterwards; the *Email me a code* option and the *Recovery email* menu item appear only once sending is set up.

**Reader**
- **Search inside the book** (EPUB & PDF): left panel → *Search* tab, or press `/` / `Ctrl+F`. Not sensitive to case or diacritics, and also matches **old Indonesian spelling** (`uang` ↔ `oewang`, `jaman` ↔ `djaman`, `cerita` ↔ `tjerita`). Results show the chapter, page, and a snippet; tap one to open and underline the spot.
- **Swipe** left/right to turn pages on touch screens (novels, PDFs, comics; right→left comics are reversed automatically).
- **Scroll mode** for novels, **text width** (narrow/medium/wide), and **alignment** (left / justified) in the *Aa* menu.
- **Estimated reading time** in the bottom bar (`~4 min left in this chapter`, the rest of the book in the tooltip), learned from the reader's own pace.
- A saved position that no longer fits the book file (for example after the file is replaced by another edition) opens the book from the beginning instead of failing.
- **Footnotes** open as a pop-up in place instead of jumping to the end of the chapter.
- **Read aloud** (*Aa* menu): the device's built-in voice for the book's language (Web Speech API), turning pages by itself; it can be paused and its speed adjusted.
- **Quote cards**: from selected text or a highlight → a 1080×1350 image (quote, title, author, cover) to share.
- **Export highlights & notes** to Markdown (the *Highlights* tab in the reader, or My Shelf → *Highlights & bookmarks*).
- Keyboard shortcuts (`?`), and page position announcements for screen readers (`aria-live`).

**My Shelf**
- **Remove from Continue reading**: the × in the corner of each card takes the book out of *Currently reading* and forgets its reading position (on every synced device). Highlights, notes, and bookmarks are kept, and an *Undo* button in the message brings the book back with its position.
- Custom **Collections** (e.g. "Holiday reading"): the *Collections* button in the book details and the *Collections* tab in My Shelf (rename, delete).
- **Statistics**: a yearly reading goal, reading streak in days, a chart of pages over the last 7 days, and books finished this year. Pages are counted per day per device and then added up, so two devices do not overwrite each other.
- Collections, statistics, and the goal are synced to the account too.

**Technical**
- **Shared EPUB page division**: the first reader computes the page locations and sends them to `PUT /api/books/{id}/lokasi`; later readers just fetch them (key = file modification time + characters per page; the data is validated, and the first one wins).
- **Save offline** in the book details: the book file (and all comic pages) is stored by the service worker, with an *Available offline* status and a *Delete* button.
- **The "magic door" story search**: the word *ajaib* (magic) is no longer in the same synonym group as *psikis/magis* (Akira and Cantik Itu Luka used to show up), Doraemon got distinctive keywords (*pintu ke mana saja* "anywhere door", *baling-baling bambu* "bamboo-copter", *alat ajaib* "gadget"), and query words that are not found in any story are reported (`tak_cocok` in `/api/cari-cerita`).
- **Browser tests** in a real browser: `tests/test_e2e.py` (Playwright; skipped automatically if it is not installed — `pip install playwright && python -m playwright install chromium`).

**Look and feel**
- *Warm editorial* style: pale sage background, deep green accent, a walnut bookcase with front-facing covers that look like real books (spine shading, gloss, layered shadows), paper-like cards, a frosted header and reader bars, and pill-shaped buttons.
- Typefaces: **Newsreader** for headings, **Figtree** for the interface, **Literata** for book text in the reader. All three are served from `static/fonts/` (SIL Open Font License, see `static/fonts/LISENSI-HURUF.txt`), so pages no longer load Google Fonts: the fonts work offline and no reader data goes to a third party.
- Small labels use sentence case instead of all caps; every text and background pair used meets WCAG AA contrast (4.5:1 or more) in light and dark mode.

**Smooth transitions** (`static/halus.js`)
- **Theme changes** on the shelf and in the reader cross-fade the whole screen at once (View Transitions API), including the book text inside the reader's iframe, so nothing switches color piece by piece.
- **Page turns** slide and fade the book area in the reading direction; jumps from the contents, highlights, bookmarks, or search fade without sliding. Holding an arrow key still turns pages at full speed.
- **Moving between pages** (shelf ↔ reader ↔ sign-in) cross-fades instead of flashing.
- **Windows and panels** (book details, account, contents, display settings) open *and close* with an animation; toasts, menus, search suggestions, and the selected-text box fade in and out; buttons and links change color gently on hover.
- **Book covers** fade in once loaded, and books that newly enter the shelf appear one after another while books already shown stay still.
- In dark mode, black-on-transparent title and logo images inside EPUBs are inverted so they stay readable.
- With the system's *reduce motion* setting on, sliding and moving animations are turned off.

## Interface languages (12)

The whole interface (home page, book details, My Shelf, sign in/sign up, account window, reader, and admin) is available in
**Bahasa Indonesia, English, Español, Français, Deutsch, Português, Русский, العربية, हिन्दी, 中文, 日本語, 한국어**.

- The starting language is English for every visitor. A language chosen with the globe button is kept in the browser and saved to the account, so it follows the reader to other devices. Link previews (Open Graph) are in English too.
- Change it with the globe button in the top bar, on the Sign in page, in the account window, in the reader's *Aa* menu, or on the admin page.
- The choice is stored in the browser **and** in the account (`POST /api/akun/profil` with `{"bahasa": "ja"}`), so it follows the reader to other devices.
- Arabic uses a **right-to-left** layout; book content, synopses, and the reading-position slider keep the book's direction.
- Dates, numbers, and plural forms follow each language's rules (`Intl`; e.g. Russian has 3 forms, Arabic 6).
- Genre, subgenre, mood, content-warning, and profile-character names, server error messages, and recommendation reasons are translated too.
- Book titles and author names are not translated (proper names).

### Synopses, story search, and book content follow the language

| Part | How | Where |
|---|---|---|
| Synopses, text & cover notes | Translated by hand (not by machine) for all 75 books in 11 languages. The original can be opened with *Translated from Indonesian · see the original*. New books that are not translated yet show the original + a **Translate ↗** link. | All browsers |
| Search by story | The query is matched against the Indonesian index **and** the index of the interface language (BM25 per language, tokenization that fits the script). The example queries under the box are in the interface language too. Indonesian queries still work in any language. | All browsers |
| Book content (EPUB) | *Aa → Book content: Original / Translation* (shown when the book's language differs from the interface language, so English books can be read in Indonesian). Translated chapter by chapter by the **browser's built-in Translator API**, on the reader's device; the book content is never sent to any server. The model is downloaded once. | Desktop Chrome 138+ / Edge. Other browsers (including phones) keep the original, with a note. |
| PDF & comic content | Not translated automatically (PDF: select text → *Translate ↗*; comics are images). | — |

Notes on translated mode: highlights and *search inside the book* work on the original text only (their positions refer to the original); page numbers are still computed from the original text so they are the same for every reader; *Read aloud* uses a voice for the interface language; chapter titles in the table of contents are translated too. If the API exists but does not answer within 2.5 seconds, the reader treats it as unavailable.

Source of the book translations: `i18n/buku/<code>.txt` (the format is described at the top of `i18n/buku/en.txt`):

```
@sampul = <a cover note used more than once>
CONTOH: <3 search box examples> | <2 examples for the "not found" message>
## <book title exactly as in data/books.json>
S: <synopsis>
K: <keywords for search by story, separated by |>
KI: <text note>      KS: <cover note or @sampul>
## UJI
<query in that language> => <correct title>
```

The merged results of all indexes are filtered with the same rules as the Indonesian index: results below 50% of the top score are dropped, and so are results that match only one word while the top result matches several (`RASIO_GABUNG` in `app/services/search_service.py`). So a specific query such as *humanity fighting giants* shows only Attack on Titan, while broad queries (*detektif*, *bajak laut* "pirates") still show several books.

Story search accuracy per language (58 test queries per language, translated from `data/uji_cerita.json`):
P@1 = 1.00 and MRR = 1.00 for en, es, fr, de, pt, ru, ar, hi, zh, ja, ko; Indonesian stays at P@1 = 1.00.
`tests/test_bahasa.py` enforces P@1 ≥ 0.95 per language, and that each of the three example queries under the search box returns exactly one book.

How the interface translation works:

- The Indonesian interface addresses readers formally with *Anda* (not *kamu*), and My Shelf is called *Rak Saya*.
- Source texts are written in Indonesian and used directly as keys: `T("Simpan ke Rak Saya")` in JavaScript,
  and the `data-i18n` / `data-i18n-html` / `data-i18n-attr` attributes in HTML (`static/i18n.js`).
- Translations are written in `i18n/<code>.txt`, one line per text: `<id> <translation>`. `<id>` is the first 6 characters of the source text's sha1
  (listed in `i18n/kunci.txt`). Plural forms are separated by ` ‖ `.
- `python scripts/bangun_bahasa.py` collects every source text (JS, HTML, server error messages, genre/avatar data),
  checks each language (untranslated texts, missing `{x}` variables, mismatched HTML tags), and then
  builds `static/lang/<code>.js`. Run it whenever interface text changes; `tests/test_bahasa.py` fails if anything is missing.
- To add a language: add its code to `BAHASA` (`app/config.py`) and `DAFTAR` (`static/i18n.js`), then write `i18n/<code>.txt`.

## World literature (32 public-domain books)

The **Literature → World literature** shelf holds 32 classics from outside Indonesia that can be read in full, with their covers. The 17 added in December 2026 were chosen from the fiction in the [Public Domain Library](https://publicdomainlibrary.org/en/) catalog; their files are built from the matching Standard Ebooks editions (see *Source* below).

| Title | Author (origin) | Notes |
|---|---|---|
| Alice’s Adventures in Wonderland | Lewis Carroll (England) | 42 illustrations by John Tenniel |
| The Adventures of Sherlock Holmes | Arthur Conan Doyle (Scotland) | |
| Frankenstein | Mary Shelley (England) | |
| Dracula | Bram Stoker (Ireland) | |
| Pride and Prejudice | Jane Austen (England) | |
| The Time Machine | H. G. Wells (England) | |
| Around the World in Eighty Days | Jules Verne (France) | tr. George Makepeace Towle |
| Crime and Punishment | Fyodor Dostoevsky (Russia) | tr. Constance Garnett |
| Treasure Island | Robert Louis Stevenson (Scotland) | |
| The Strange Case of Dr. Jekyll and Mr. Hyde | Robert Louis Stevenson | |
| The Jungle Book | Rudyard Kipling (India/England) | |
| Anne of Green Gables | L. M. Montgomery (Canada) | |
| The Home and the World | Rabindranath Tagore (India) | tr. Surendranath Tagore |
| Household Tales | Jacob & Wilhelm Grimm (Germany) | tr. Margaret Hunt |
| Peter and Wendy | J. M. Barrie (Scotland) | |
| Anna Karenina | Leo Tolstoy (Russia) | tr. Constance Garnett |
| Jane Eyre | Charlotte Brontë (England) | |
| A Tale of Two Cities | Charles Dickens (England) | |
| The Adventures of Huckleberry Finn | Mark Twain (USA) | |
| The Count of Monte Cristo | Alexandre Dumas (France) | anonymous tr. (Chapman and Hall, 1846); cover by the Bookshelf Team |
| The Call of the Wild | Jack London (USA) | |
| Moby-Dick | Herman Melville (USA) | |
| Les Misérables | Victor Hugo (France) | tr. Isabel F. Hapgood |
| The Great Gatsby | F. Scott Fitzgerald (USA) | cover by the Bookshelf Team |
| Wuthering Heights | Emily Brontë (England) | |
| The Wonderful Wizard of Oz | L. Frank Baum (USA) | |
| War and Peace | Leo Tolstoy (Russia) | tr. Louise and Aylmer Maude |
| Twenty Years After | Alexandre Dumas (France) | anonymous tr. (Estes and Lauriat, 1893) |
| The War of the Worlds | H. G. Wells (England) | |
| The Turn of the Screw | Henry James (USA/England) | |
| The Odyssey | Homer (Ancient Greece) | verse tr. William Cullen Bryant |
| Le Morte d’Arthur | Thomas Malory (England) | Caxton's 1485 text, ed. A. W. Pollard |

- **Source**: the [Standard Ebooks](https://standardebooks.org) editions (texts proofread by volunteers, released under CC0), taken from GitHub
  and built with their official tool (`se build`); the steps are at the top of `scripts/siapkan_literatur_dunia.py`.
- **Public-domain status**: the same rule as for the Indonesian books: *every* creator died more than 70 years ago,
  including translators, illustrators, and cover painters (the most recent is Abanindranath Tagore, died 1951). The years of death
  are recorded in that script's `DAFTAR` and checked by the tests.
- **Covers**: the Standard Ebooks covers, i.e. a public-domain painting + the title. The painting and its painter are named under *About the cover*.
  Two Standard Ebooks covers use paintings whose painters died less than 70 years ago (*The Great Gatsby*: Francis Cugat, died 1981;
  *The Count of Monte Cristo*: Mead Schaeffer, died 1980). For these two the Bookshelf Team drew its own cover (`scripts/make_pd_covers.py`),
  which replaces the cover on the shelf **and inside the EPUB**; the old painter's credit is removed from the colophon and metadata
  (`SAMPUL_SENDIRI` in `scripts/siapkan_literatur_dunia.py`).
- **Book language**: a new `bahasa` field (default `id`). Books in other languages get a language code label on their cover (EN), their details
  show *Book language*, and the reader adapts: the dictionary for a selected word uses Wiktionary in that language (KBBI only for
  Indonesian books), *Read aloud* uses a voice for the book's language, and content translation starts from the book's language.
- Synopses are still written in Indonesian (in my own words) and translated into 11 languages like the other books,
  so *Search by story* finds them from any language. Their **full English text** is indexed too, and an Indonesian
  **plot summary per scene** (`data/alur.json`), so scenes that the synopsis does not mention can be found
  (see *Search by story* above).
- Heavy traced SVG illustrations were replaced by PNGs from the source scans (Alice: 14.7 MB → 5.4 MB).

## Admin monitoring page

`/admin` has three tabs: **Monitor**, **Books** (add and manage books as before), and **Reader accounts**.

- **Monitor** (7/30/90-day range):
  - summary: users (and new ones), active in 7 days, active sign-in sessions, pages read, books opened, searches (and those with no results), highlights/bookmarks/collections, OPDS downloads, users who set a goal;
  - daily charts: pages read, searches, books opened, new sign-ups (hover for the daily numbers; every chart can also be shown as a table);
  - most popular books (opened, being read, on My Shelf, highlighted, downloaded via OPDS);
  - top title searches and story searches, and **searches with no results** as material for improving keywords/synonyms;
  - popular highlights, account security (sign-ins, failed sign-ins, passwords recovered, temporarily locked accounts), and system (version, database & file sizes, stored page divisions).
- **Reader accounts**: the list of accounts (last active, number of My Shelf items/highlights/bookmarks/collections) and the temporary password button.
- **Privacy**: activity is recorded in the `peristiwa` table **without** user ids or IP addresses (only the type, the query or book id, the number of results, and the time) and deleted after 180 days. Typing in the search box is merged into one final query. The contents of private highlights and notes are never shown; *popular highlights* only contains passages highlighted by at least 2 different readers.
- API: `GET /api/admin/pantau?hari=30` (requires the admin token).

## Technical overview

### Architecture

```text
Browser (HTML/CSS/vanilla JS, no build step)          Server (Python 3.10+, one process)
 ├─ index.html + script.js   home page, shelf         ├─ FastAPI routers  books, search, reader, akun, opds, admin, pantau
 ├─ reader.html + reader.js  epub.js / PDF.js / CBZ    ├─ services         search_service, seed, ebook_service, akun, pantau
 ├─ store.js                 localStorage + sync       ├─ ir/              ir.py, cerita.py, multibahasa.py, isi.py, semantik.py
 ├─ i18n.js + lang/*.js      12 interface languages    ├─ SQLite (SQLModel)  data/bookshelf.db
 └─ sw.js                    PWA, offline books        └─ storage/          book files, covers, page divisions, index caches
```

- **Stack:** FastAPI + Uvicorn (HTTPS via `run.py`), SQLModel on SQLite, Pillow and pypdfium2 for covers, `cryptography` for the local TLS certificate. The front end is plain HTML, CSS, and JavaScript served as static files; there is no bundler or framework. epub.js, JSZip, and PDF.js are vendored in `static/vendor/`.
- **Startup** (`app/main.py`): create/upgrade the tables (`ALTER TABLE` for new columns), seed from `data/books.json` if the database is empty, re-attach files from `storage/lampiran.json`, then build every search index in memory (`SearchService.rebuild`). The indexes are rebuilt after the admin adds or changes a book.
- **Data model** (`app/models.py`): `book`, `book_genre`, `author`, `book_author` (catalog); `user`, `sesi` (sessions), `datapembaca` (synced reader data: one row per user + kind + key, with a modification time); `peristiwa` (anonymous usage events for the monitoring page).
- **Access levels:** every book is `katalog` (details only), `domain_publik`, or `izin` (published with permission). Only the last two have readable files; `app/gerbang.py` decides which routes need a signed-in reader.

### Retrieval pipeline

| Search | Index | Model and scoring |
| --- | --- | --- |
| Title | `ir/ir.py` `IRIndex` | Case folding → tokenizing → stopword removal → dictionary-checked Nazief–Adriani stemming → inverted index → TF-IDF `w = tf × log10(N/df)` → cosine similarity. Word fragments: 1 letter matches the start of a title, 2+ letters the start of a word, 3+ letters inside a word. |
| Author | `services/author_index.py` | No stemming; old-spelling normalization (`oe→u`, `dj→j`, `tj→c`) and one-letter typo tolerance. |
| Story (Indonesian) | `ir/cerita.py` `StoryIndex` | TF-IDF over synopsis + keywords (keywords count ×2), sublinear tf `1 + log10(tf)`, synonym expansion (weight 0.6). Score = cosine + 0.25 × coverage + 0.15 per matching keyword phrase (max 0.3). Results under 35% of the top score are dropped. |
| Story (11 other languages) | `ir/multibahasa.py` | BM25 (`k1 = 1.2`, `b = 0.75`) per language over the translated synopses and keywords, with tokenization that fits the script (word splitting, CJK character bigrams). |
| Story (book text) | `ir/isi.py` `IsiIndex` | Public-domain EPUBs are cut into ~120-word passages, one index per book language, plus a separate index for the Indonesian scene summaries (`data/alur.json`). A passage scores by the IDF-weighted share of query words it contains; extra signals are whether the words appear close together, whether a single word occurs in only one book, and how many passages match. |
| Meaning (optional) | `ir/semantik.py` | Sentence embeddings fused with the keyword ranking by Reciprocal Rank Fusion; only active with `BOOKSHELF_SEMANTIK=1` and `sentence-transformers` installed. |

The story results of all indexes are merged in `SearchService.story_search`: each language index is weighted by the share of query words it recognizes, a book found by both its synopsis and its text gets a small bonus, and a book found only by its text must contain at least 80% of the query words in one passage. The merged list is then filtered (under 50% of the top score, or matching one word while the top result matches several → dropped). Query words found nowhere are returned as `tak_cocok`.

**Caches.** The text indexes take about 7 seconds to build for all 22 public-domain books, so they are pickled to `storage/.indeks-isi-<slot>-<sha1>.pkl`. The cache key is a SHA-1 of the file names, sizes, and modification times plus the dictionary, synonyms, and index version, so the cache is rebuilt only when a book or the index code changes; later starts take about a second.

### Reader and sync

- EPUBs are paginated by epub.js; the page division is computed once and shared through `PUT /api/books/{id}/lokasi`, so every reader sees the same page numbers. Highlights are stored as EPUB CFIs.
- Comics (CBZ) are served page by page (`/api/books/{id}/pages/{n}`), so a large volume does not have to be downloaded before the first page appears.
- `static/halus.js` runs the smooth transitions: theme changes go through `document.startViewTransition`, but page turns animate the book area in two steps (fade out, turn, fade in) because epub.js lays pages out in `requestAnimationFrame`, which pauses while a view transition waits for its update.
- `static/store.js` keeps My Shelf, positions, highlights, bookmarks, collections, and statistics in `localStorage` and syncs them with `POST /api/sinkron` (last write wins per item, deletions as tombstones).
- The service worker caches the app shell and the books a reader opened, so they can be read offline.

### Security

- **Passwords:** salted scrypt hashes; never stored or shown in plain text, not even to the admin.
- **Sessions:** a random token in an `HttpOnly; SameSite=Lax` cookie, valid for 60 days; the server stores only its hash. The cookie is marked `Secure` when the request arrives over HTTPS, including behind a proxy or tunnel that sends `X-Forwarded-Proto: https`.
- **Cross-site requests:** endpoints that change data accept JSON only, so a form on another site cannot trigger them.
- **Brute force:** at most 10 failed sign-ins per 10 minutes per username and per IP.
- **Recovery codes:** created only from a signed-in session, valid 24 hours, single use, stored as a hash.
- **Admin:** token-protected (`X-Admin-Token`), and reachable only from the server computer itself (any other client gets 404) unless `BOOKSHELF_ADMIN_JARAK_JAUH=1` is set. The monitoring page shows aggregates only: no passwords, no private highlights, and usage events carry no user ids or IP addresses.
- **Data at rest:** `data/bookshelf.db` is never served by the web server and is listed in `.gitignore`, so user data is not pushed to GitHub. Uploaded files and the admin token in `storage/` are ignored too.
- **In transit:** HTTPS only. `run.py` opens no HTTP port, and the app itself answers any plain-HTTP request with 400 (no redirect), so passwords and session cookies are always encrypted on the network. Behind an HTTPS tunnel or proxy the domain also gets `Strict-Transport-Security`.

### Interface languages

Indonesian source strings are the keys (`T("…")`, `data-i18n`). `scripts/bangun_bahasa.py` collects every string from JS, HTML, and server messages, checks each language file in `i18n/` for missing texts, `{x}` variables, and HTML tags, and writes `static/lang/<code>.js`. Arabic switches the page to right-to-left.

### Tests and evaluation

- `python -m pytest -q` runs the API, search, reader, account, OPDS, admin, and language tests; `tests/test_e2e.py` drives a real Chromium through Playwright (skipped if Playwright is not installed).
- `python scripts/evaluasi_cerita.py` reports P@1, P@3, and MRR for story search on `data/uji_cerita.json`.
- Current results: 58/58 Indonesian story queries ranked first (P@1 = MRR = 1.00), P@1 = 1.00 in the 11 other languages, and 36/36 world-literature scene queries whose answers are only in the book text or scene summaries.

## Structure

```text
run.py                    # start Bookshelf with HTTPS (python run.py)
app/
  main.py                 # FastAPI app, loads the indexes at startup
  tls.py                  # HTTPS: local TLS certificate (mkcert or own CA)
  config.py               # paths, genre list
  db.py, models.py        # SQLite + SQLModel (book, book_genre, author, book_author, user, sesi, datapembaca)
  ir/ir.py                # VSM engine (can be swapped for the STKI project's ir.py)
  services/
    search_service.py     # wraps ir.py + the author index
    author_index.py       # author name search
    seed.py               # books.json -> database
    ebook_service.py      # format checks, covers, comic pages, attaching files, attachments
    meta.py               # Open Graph tags per page
  routers/books.py, search.py
  routers/reader.py       # /baca, files, manifest, comic pages, series
  routers/admin.py        # /admin and /api/admin/* (requires the token)
  gerbang.py              # who may do what: open catalog, reading etc. requires signing in
  routers/akun.py         # accounts, sessions, /api/sinkron (stage 4)
  routers/opds.py         # OPDS 1.2 catalog (stage 4)
  routers/pantau.py       # usage summary for the admin monitoring page
  services/pantau.py      # activity logger without personal data
  services/akun.py        # password hashing (scrypt) and sessions
  ir/cerita.py            # search by story: TF-IDF over synopses + synonyms
  ir/isi.py               # search by story: full text of public-domain EPUBs (one index per book language)
  ir/semantik.py          # optional: embeddings + Reciprocal Rank Fusion
  ir/multibahasa.py       # search by story in 11 more languages (BM25 per language) + synopsis translations
static/index.html, style.css, script.js
static/store.js           # My Shelf, progress, highlights, bookmarks (localStorage) + sync to the account
static/akun.js            # account button & window on the home page
static/masuk.html, masuk.js   # sign-in / sign-up page
static/reader.html, reader.css, reader.js
static/admin.html, admin.css, admin.js
static/i18n.js            # interface language: T(), language picker, RTL
static/terjemah.js        # on-device EPUB content translation (the browser's built-in Translator API)
static/lang/*.js          # dictionaries for 11 languages (built by scripts/bangun_bahasa.py)
i18n/                     # translation sources: kunci.txt + <code>.txt; buku/<code>.txt = synopses & keywords per language
static/sw.js, manifest.webmanifest, icons/, og.png   # PWA and link previews
static/vendor/            # epub.js, JSZip, PDF.js (+ their licenses)
static/genres/*.webp      # background illustrations for the 16 genre cards
data/books.json           # the catalog
data/demo/                # sample book files (EPUB, PDF, CBZ)
data/demo/sampul/         # illustrated covers of the sample books (JPG 600x900)
data/domain-publik/       # public-domain EPUBs, their covers (sampul/), and raw Wikisource exports (mentah/)
data/sinonim.json         # synonym groups for search by story
data/uji_cerita.json      # test queries + correct answers for evaluation
data/alur.json            # Indonesian plot summary per scene for the world literature books
data/uji_isi_dunia.json   # scene test queries for world literature (answers not in any synopsis)
docs/                     # screenshots used in this README
storage/ebooks, covers    # attached files and covers
scripts/seed_from_json.py, attach_file.py, make_demo_files.py, evaluasi_cerita.py, bangun_bahasa.py,
        siapkan_domain_publik.py, siapkan_literatur_dunia.py
tests/
```

## Using your own data and `ir.py`

**Data.** `data/books.json` currently holds 75 books; 49 of them can be read (10 Bookshelf team samples and 39 public-domain books). Replace it with your own and run `python scripts/seed_from_json.py`. The old shape (`judul`, `pengarang`, `genre`, `tahun`, `penerbit` — title, author, genre, year, publisher) is still accepted: the Novel/Comic type and the genre are guessed from the `genre` field (for example "manga" → comic). Supported extra fields:

| Field | Example |
| --- | --- |
| `jenis` (type) | `"novel"` or `"komik"` |
| `genre` | one of the 16 genres in `GENRE_TREE` (`app/config.py`) |
| `genre_tambahan` (additional genres) | `["Fantasi"]` (at most three) |
| `subgenre` | `["Detektif", "Kriminal"]`. Only subgenres of the book's main or additional genres are accepted. |
| `pengarang` (author) | `"Tsugumi Ohba; Takeshi Obata"` for more than one name |
| `sinopsis`, `kata_kunci` (synopsis, keywords) | used by recommendations and search by story (stage 3) |
| `seri`, `nomor_seri` (series, volume number) | for series pages |
| `arah_baca` (reading direction) | `"ltr"`, `"rtl"` (manga), `"gulir"` (scroll) |
| `hak_akses` (access level) | `"katalog"`, `"domain_publik"`, `"izin"` |
| `bahasa` (book language) | `"id"` (default), `"en"`, … |
| `file` | `"demo/surat-dari-kota-hujan.epub"` (the file attached during seeding) |
| `sampul` (cover) | `"demo/sampul/surat-dari-kota-hujan.jpg"` (cover image, relative to `data/`) |

The sample metadata (years, publishers, synopses) was written from memory; double-check it before using it in a report.

**Search engine.** The app only uses the `IRIndex` class from `app/ir/ir.py`:

```python
ix = IRIndex(title_list)            # build the index
hits = ix.search(query)             # -> list of Hit(doc, score, matched, kind)
```

To use the STKI project's `ir.py`, write a small wrapper with the same shape, or adjust two lines in `app/services/search_service.py` (`IRIndex(...)` in `rebuild` and `self.title_index.search(...)`).

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/books?genre=&subgenre=&jenis=&penulis=&urut=` | Book list with filters |
| GET | `/api/books/{id}` | Book details |
| GET | `/api/books/{id}/cover` | Cover image (404 if there is none) |
| GET | `/api/search?q=&jenis=&urut=&limit=` | Ranked results + matching authors |
| GET | `/api/suggest?q=` | 5 titles + 2 authors for suggestions |
| GET | `/api/authors/{slug}` | An author and all their books |
| GET | `/api/genres` | The 16 genres with their numbers of novels and comics and the number of books per subgenre |
| GET | `/api/series/{slug}` | A series and all its volumes, in order |
| GET | `/baca/{id}` | Reader page (redirects to the details if the book is catalog-only) |
| GET | `/api/books/{id}/manifest` | Format, reading direction, book language, number of pages, previous/next volume |
| GET | `/api/books/{id}/file` | EPUB/PDF/CBZ file (requires signing in; 403 for catalog-only books) |
| GET | `/api/books/{id}/pages/{n}` | Page n of a CBZ comic |
| GET | `/api/cari-cerita?q=&bahasa=` | Search by story description; results carry `cocok` (matched words) and `frasa` (phrases). `bahasa` (2-letter code) also matches against that language's index |
| GET | `/api/terjemahan/{code}` | Book synopses & notes in language `code` (per book id) + example story-search queries |
| GET | `/api/books/{id}/mirip` | Related books with their reasons |
| GET | `/api/rekomendasi?selesai=&sedang=&ingin=` | Recommendations from My Shelf (comma-separated ids) |
| GET | `/api/suasana` | Moods and their number of books; `/api/books?suasana=Lucu` to filter |
| GET/POST/DELETE | `/api/admin/...` | Add books, attach files/covers, delete (`X-Admin-Token` header; only from the server computer) |
| GET | `/api/akun/saya` | Sign-in status (`{"masuk": false}` or the username) |
| POST | `/api/akun/daftar`, `/masuk`, `/keluar` | Sign up, sign in, sign out (JSON; session in a cookie) |
| POST | `/api/akun/ganti-sandi`, `/hapus` | Change password; delete the account + all its data |
| POST | `/api/akun/profil` | Change display name, profile character, its background color, and interface language |
| GET | `/api/akun/ekspor` | Download all account data (JSON) |
| POST | `/api/sinkron` | `{sejak, data: [{jenis, kunci, isi, t}]}` → changes since `sejak` + `sekarang` |
| GET | `/opds`, `/opds/baca`, `/opds/semua`, `/opds/jenis/{novel,komik}`, `/opds/genre[/{nama}]` | OPDS catalog |
| GET | `/opds/cari?q=`, `/opds/opensearch.xml` | OPDS search |
| POST | `/api/akun/kode-pemulihan` | Create a new recovery code (requires signing in; single use, the old code stops working) |
| GET | `/api/akun/lupa` | Whether this server can send recovery codes by email (`{"email_aktif": …}`) |
| POST | `/api/akun/lupa/kirim` | `{username}` → send a 6-digit code to the account's recovery email (same answer for every username) |
| POST | `/api/akun/pulihkan` | `{username, kode, baru}` → new password with the recovery code or the email code; returns a new recovery code |
| POST | `/api/akun/email`, `/email/verifikasi`, `/email/hapus` | Add a recovery email (password + 6-digit verification code), or remove it |
| POST | `/api/admin/akun/{username}/reset-sandi` | Temporary password (requires the admin token) |
| GET/PUT | `/api/books/{id}/lokasi?n=` | Shared EPUB page division (requires signing in) |
| GET | `/opds/unduh/{id}` | Download a book for OPDS apps (requires signing in, HTTP Basic) |
| GET | `/masuk?lanjut=` | Sign-in/sign-up page; signed-in users are redirected right away |
| GET | `/ca.crt` | The local CA certificate (public part only), to install on phones and other devices |
| GET | `/api/health` | Server check |

## Third-party libraries

| Library | Used for | License |
| --- | --- | --- |
| epub.js 0.3.93, JSZip 3.10 | reading EPUBs in the browser | BSD-2 / MIT (`static/vendor/`) |
| PDF.js 6.5 | reading PDFs in the browser | Apache-2.0 |
| pypdfium2 | covers from the first page of a PDF | Apache-2.0 / BSD-3 |
| Pillow | resizing covers | MIT-CMU |
| cryptography | creating the local HTTPS certificate (`app/tls.py`) | Apache-2.0 / BSD-3 |
| reportlab | only for creating the sample PDFs | BSD |
| Newsreader, Figtree, Literata (fonts, via Fontsource) | headings, interface, and book text; latin subsets in `static/fonts/` | SIL OFL 1.1 |

One local change to `static/vendor/epub.min.js`: its two `window.addEventListener("unload", …)` calls are removed. Chrome no longer runs `unload` handlers and logged a *Permissions policy violation* error for each book opened; the handlers only destroyed the rendition while the page was closing anyway.

pypdfium2 was chosen instead of PyMuPDF because PyMuPDF is licensed under the AGPL.

---

Made by **Rizqi Aditya**, Informatics Engineering, Universitas Dian Nuswantoro.
