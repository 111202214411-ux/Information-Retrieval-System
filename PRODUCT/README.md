# Bookshelf

Rak buku digital untuk pembaca fiksi: jelajahi novel dan komik per genre, temukan judul walau hanya ingat sepotong, lalu baca yang tersedia gratis.

Dibuat untuk mata kuliah Sistem Temu Kembali Informasi (STKI). Backend memakai **FastAPI**, data di **SQLite**, pencarian judul memakai **Vector Space Model** (TF-IDF + cosine similarity) di `app/ir/ir.py`, dan pencarian dari cerita memakai TF-IDF atas sinopsis + ekspansi sinonim di `app/ir/cerita.py`.

## Tampilan

![Beranda Bookshelf](docs/beranda.png)

| Cari dari cerita | Rak sastra dunia |
|---|---|
| ![Cari dari cerita: “umat manusia melawan raksasa” menemukan Attack on Titan](docs/cari-dari-cerita.png) | ![Rak Sastra dunia, hanya buku yang tersedia untuk dibaca](docs/sastra-dunia.png) |
| **Detail buku** | **Pembaca** |
| ![Detail buku Frankenstein](docs/detail-buku.png) | ![Pembaca EPUB: Alice’s Adventures in Wonderland dengan ilustrasi John Tenniel](docs/pembaca.png) |

![Tampilan dalam bahasa Jepang](docs/bahasa-jepang.png)

*Seluruh tampilan tersedia dalam 12 bahasa; di atas: bahasa Jepang.*

## Status: tahap 4 selesai

| Tahap | Isi | Status |
| --- | --- | --- |
| 1. Backend dasar | FastAPI, SQLite, seed, pencarian judul & penulis, saran saat mengetik, urutan hasil, beranda | Selesai |
| 2. Pembaca | Pembaca EPUB/PDF/komik, Rakku, halaman seri, kamus KBBI | Selesai |
| 3. Admin & pengujian | Unggah buku, rekomendasi, cari dari cerita, suasana, Open Graph, PWA | Selesai |
| 4. Opsional | Akun, sinkronisasi, sorotan & catatan, penanda halaman, OPDS | Selesai |

## Menjalankan

Butuh Python 3.10 atau lebih baru.

```bash
git clone https://github.com/111202214411-ux/Information-Retrieval-System.git
cd Information-Retrieval-System/PRODUCT
python -m venv .venv && source .venv/bin/activate   # opsional; di Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

- Beranda: http://localhost:8000
- Dokumentasi API: http://localhost:8000/docs
- Tes: `python -m pytest -q`

Kalau database belum ada, server mengisinya otomatis dari `data/books.json` saat pertama kali menyala.

Untuk membuka dari HP atau aplikasi OPDS di jaringan Wi-Fi yang sama, jalankan `uvicorn app.main:app --host 0.0.0.0 --port 8000` lalu buka `http://<IP-laptop>:8000` (atau `…/opds` di aplikasi pembaca ebook). Akun tidak butuh pengaturan apa pun; datanya ada di database yang sama (`data/bookshelf.db`).

## Fitur beranda (tahap 1)

- Satu kolom cari untuk **judul dan nama penulis**, dengan **saran saat mengetik** (↑ ↓ Enter Esc). Tombol `/` langsung ke kolom cari.
- Pencarian judul berperingkat (VSM), tahan bentuk kata berbeda (stemming) dan potongan kata. Kata yang cocok disorot kuning.
- Pencarian penulis tanpa stemming, tahan ejaan lama (`oe→u`, `dj→j`, `tj→c`) dan salah ketik satu huruf. Kalau tidak ada judul yang cocok, rak langsung menampilkan buku penulis itu.
- Filter **Semua / Novel / Komik** dan chip **16 genre**, serta kartu **Jelajah genre** bergambar. Setelah memilih genre, muncul baris **Subgenre** (lihat *Genre dan subgenre* di bawah).
- Rak kayu dengan **sampul menghadap depan**. Buku tanpa gambar mendapat sampul pengganti dari judul dan penulisnya.
- Panel detail (lembar dari bawah di HP): penulis bisa diklik, seri, sinopsis, buku yang berkaitan, tombol Bagikan.
- Urutan hasil: paling relevan, judul A–Z, tahun terbaru, baru ditambahkan.
- Mode terang/gelap, alamat halaman mengikuti filter (bisa dibagikan, tombol Kembali jalan).

## Fitur pembaca (tahap 2)

Tombol **Baca sekarang** muncul hanya untuk buku berhak akses `domain_publik` atau `izin` yang berkasnya sudah dipasang. Buku `katalog` tidak pernah dikirim isinya; `/baca/{id}` mengalihkan ke detailnya.

- **Novel EPUB** (epub.js): halaman per halaman, tema Terang/Sepia/Gelap, ukuran huruf, Serif/Sans, jarak baris, daftar isi, persentase baca.
- **Novel PDF** (PDF.js): satu halaman pas layar, daftar isi dari bookmark PDF.
- **Komik CBZ**: arah baca **kiri→kanan, kanan→kiri (manga), atau gulir**, bisa diubah per komik. Dua halaman sekaligus di layar lebar mendatar (sampul tetap sendiri), ketuk dua kali untuk memperbesar, slider ikut terbalik pada mode kanan→kiri, dan tombol **Lanjut ke jilid berikutnya** di akhir jilid.
- Ketuk sisi kiri/kanan atau tombol panah untuk pindah halaman; ketuk tengah untuk menyembunyikan bilah.
- **Kamus**: ketuk dua kali sebuah kata di EPUB → tombol *Arti di KBBI* (membuka KBBI Daring resmi) dan *Salin*. Ejaan lama diubah dulu (`djalan` → `jalan`, `soedah` → `sudah`) supaya karya klasik tetap ketemu. Definisi tidak disalin ke aplikasi.
- **Posisi terakhir** tersimpan; saat dibuka lagi muncul *Lanjut dari posisi terakhir* (dengan pilihan *Mulai dari awal*). Di 90% muncul tawaran *Tandai selesai*.
- **Bagikan** di pembaca menyalin tautan ke bab/halaman saat ini (`/baca/12#bab-3`, `/baca/30#hal-5`).

Di beranda:

- **Rakku** (tombol di bilah atas): tiga rak *Sedang dibaca*, *Ingin dibaca*, *Selesai*, dengan filter Novel/Komik dan urutan. Status dipilih lewat detail buku; membuka pembaca otomatis memasukkan buku ke *Sedang dibaca*.
- **Lanjutkan membaca** di beranda, lengkap dengan bilah progres.
- **Halaman seri** (`/?seri=penjaga-menara-angin`, klik nama seri di detail buku): semua jilid berurutan, tanda progres/selesai di tiap sampul, dan tombol *Lanjutkan jilid n*.
- Detail buku: tombol berubah menjadi *Lanjutkan · 42%* atau *Baca lagi*.

Rakku dan progres disimpan di `localStorage` browser; dengan akun (tahap 4) ikut tersinkron ke perangkat lain.

### Buku contoh yang bisa dibaca

Karena belum ada berkas karya asli, `scripts/make_demo_files.py` membuat sepuluh buku contoh yang cerita dan gambarnya dibuat sendiri (penerbit *Bookshelf (contoh)*, penulis *Tim Bookshelf*). Setiap genre punya minimal satu, dan ketiga arah baca komik ada contohnya:

| Judul | Jenis · genre | Format | Untuk mencoba |
| --- | --- | --- | --- |
| Surat dari Kota Hujan | Novel · Drama | EPUB | tema, huruf, kamus, daftar isi |
| Payung Kuning di Halte Sembilan | Novel · Romansa | EPUB | |
| Rumah Nomor Tiga Belas | Novel · Horor | EPUB | |
| Sinyal dari Orbit Tujuh | Novel · Fiksi ilmiah | EPUB | |
| Catatan dari Bukit Kapur | Novel · Misteri | PDF | pembaca PDF, bookmark |
| Kurir Sepeda dari Kotagede | Novel · Sejarah | PDF | |
| Penjaga Menara Angin 1–2 | Komik · Fantasi | CBZ kanan→kiri | manga, dua halaman, seri, lanjut jilid |
| Robo Warung | Komik · Komedi | CBZ kiri→kanan | komik biasa |
| Pendekar Layang-Layang | Komik · Aksi & petualangan | CBZ gulir | format webtoon |

Di rak (beranda, genre, Novel/Komik), buku dengan penulis *Tim Bookshelf* selalu ditaruh paling depan dan sampulnya diberi pita **TIM BOOKSHELF**; pilihan urutan tetap berlaku di dalam kelompoknya. Hasil pencarian tetap diurutkan menurut relevansi. Nama penulisnya diatur di `TIM_BOOKSHELF` (`app/config.py`).

Berkasnya sudah ada di `data/demo/`; jalankan ulang skrip itu kalau ingin membuatnya lagi. Sampul bergambar tiap buku ada di `data/demo/sampul/<nama-berkas>.jpg` (600×900) dan dipasang ke dalam EPUB, PDF, dan CBZ oleh skrip itu; kalau gambarnya dihapus, skrip kembali membuat sampul polos dari judul. Hapus entrinya dari `data/books.json` kalau tidak diperlukan.

**Sampul buatan sendiri.** Semua buku domain publik (*Azab dan Sengsara*, *Student Hidjo*, dan kelima buku tambahan di bawah) memakai sampul buatan Tim Bookshelf (`scripts/make_pd_covers.py`), karena sampul edisi pertamanya tidak tersedia sebagai domain publik. Kolom `keterangan_sampul` di `books.json` (atau di formulir /admin) menampilkan catatan **Bukan sampul asli** di bawah sampul dan penjelasannya di detail buku.

**Berkas domain publik.** Teks EPUB *Azab dan Sengsara* (lengkap, 9 bab) dan *Student Hidjo* diekspor dari Wikisumber dan disimpan di `data/domain-publik/`. *Student Hidjo* baru memuat bab I–IV karena Wikisumber belum menyalin bab berikutnya; bukunya diberi `"tidak_lengkap": true` dan `keterangan_isi` di `books.json` (tampil sebagai badge **Tidak lengkap** dan kotak penjelasan di detail buku), dan EPUB-nya diberi halaman *Catatan Bookshelf* dengan `scripts/catatan_epub.py`.
**Buku domain publik tambahan.** Lima buku lagi diambil dari Wikisumber. Syaratnya: penciptanya wafat lebih dari 70 tahun lalu, jadi aman menurut UU No. 28 Tahun 2014, bukan sekadar terbit lebih dari 50 tahun lalu. Karena itu *Sitti Nurbaya* (Marah Rusli, wafat 1968) tetap hanya katalog walaupun teksnya ada di Wikisumber.

| Judul | Pencipta (wafat) | Catatan |
| --- | --- | --- |
| Memutuskan Pertalian (1932) | Tulis Sutan Sati (1942) | Teks dari cetakan ulang 1978. Halaman depan dan kata pengantar cetakan itu dibuang. |
| Tjerita Si Umbut Muda | kaba Minangkabau, diindonesiakan Tulis Sutan Sati | Teks dari cetakan keempat (1969). Halaman depannya dibuang dan kotak lisensi ditambahkan. |
| Si Djamin dan Si Djohan (1918) | Merari Siregar (1941) | Lengkap dengan gambar cetakan aslinya. Karangan tambahan *Penghiboer Hati* oleh J. Paimin dibuang karena tahun wafatnya tidak diketahui. |
| Zonder Lentera (1930) | Kwee Tek Hoay (1951) | Lengkap: permulaan kata, bab I–X, dan penutup. |
| Pembalesan Kedji | Hauw San Liang, nama samaran Tjoe Bou San (1925) | Lengkap: 30 bab dan penutup. |

- Setiap buku yang bagiannya dibuang diberi halaman *Catatan Bookshelf* yang menjelaskan apa yang dibuang dan alasannya.
- Ada calon lain yang tidak dimasukkan. *Sengsara Membawa Nikmat* dan *Tjinta dan Hawa Nafsoe* belum disalin teksnya di Wikisumber, dan *Doea Kapala Batoe* ternyata tulisan nonfiksi.
- Isi kelima buku ikut dicari lewat *cari dari cerita*. Kelimanya juga mendapat satu kueri uji masing-masing di `data/uji_cerita.json`.

Semua EPUB domain publik dibangun ulang dari hasil ekspor mentahnya (`data/domain-publik/mentah/`) dengan `python scripts/siapkan_domain_publik.py`, yang menjalankan `scripts/rapikan_wikisumber.py`: halaman judul baru (judul, pengarang, terbitan, sumber teks), judul bab seragam yang selalu mulai di halaman baru, daftar isi tanpa butir dengan nomor halaman, kotak lisensi di awal dan ikut tema, catatan kaki bergaris pemisah, sisa pemenggalan kata dari pindaian dibetulkan, pesan untuk penyunting wiki dihapus, dan halaman *Tentang* dibuat ringkas. Pembaca juga membuat semua kotak berwarna latar di dalam EPUB ikut tema.

**Tata letak novel.** EPUB selalu tampil satu halaman di tengah layar (lebar maksimal ±800 px, tidak dibagi dua halaman kiri-kanan) dengan paragraf rata kiri-kanan (*justify*); judul bab dan teks yang memang diatur ke tengah tetap di tengah. Tampilan dua halaman hanya untuk komik.

**Nomor halaman di daftar isi.** Panel *Daftar isi* menampilkan nomor halaman tiap bab untuk semua format: PDF dan komik memakai halaman aslinya, sedangkan EPUB (yang teksnya mengalir mengikuti layar) dibagi menjadi halaman tetap sepanjang ±1.500 huruf (`HURUF_PER_HALAMAN` di `static/reader.js`), kira-kira satu halaman buku cetak, sehingga nomornya sama di layar dan ukuran huruf apa pun. Bilah bawah menunjukkan `hal. n dari N` dan bab yang sedang dibaca, dan halaman daftar isi di dalam buku (mis. *Daftar Isi* Wikisumber) ikut diberi nomor halaman. Pembagian halaman disimpan di browser supaya tidak dihitung ulang.

**Mengganti sampul.** Timpa gambarnya di `data/demo/sampul/` dengan nama yang sama, lalu mulai ulang server. Saat server mulai, Bookshelf memeriksa `books.json` beserta berkas buku dan sampul yang dirujuknya; kalau ada yang berubah, katalog dimuat ulang otomatis (sidiknya disimpan di `storage/.seed-sidik`). Alamat sampul memakai `?v=` sehingga browser langsung menampilkan sampul baru, tidak memakai salinan lama dari cache. Jalankan `python scripts/make_demo_files.py` juga kalau ingin sampul di dalam berkas EPUB/PDF/CBZ ikut berganti.

### Memasang berkas buku sungguhan

Untuk karya **domain publik** (misalnya *Student Hidjo* atau *Azab dan Sengsara* dari Wikisource) atau buku yang **sudah ada izinnya**:

```bash
python scripts/attach_file.py "Student Hidjo" ~/Unduhan/student-hidjo.epub --domain-publik
python scripts/attach_file.py 31 jilid1.cbz --izin --sampul-baru
```

Buku bisa dipilih lewat id, slug, atau judul. Skrip memeriksa isi berkas (bukan nama berkasnya), menyalinnya ke `storage/ebooks/`, dan mengambil sampul dari berkas itu (EPUB: gambar sampul di OPF, PDF: halaman pertama, CBZ: gambar pertama). Mulai ulang server sesudahnya. Bisa juga lewat `data/books.json` dengan kolom `"file": "demo/nama-berkas.epub"` (relatif ke folder `data/`).

Komik CBZ cukup berupa zip berisi gambar `.jpg/.png/.webp`; urutan halaman mengikuti nama berkas secara alami (`2.jpg` sebelum `10.jpg`). Kalau komiknya punya dua susunan panel, simpan di folder `ltr/` dan `rtl/` di dalam zip (jumlah halamannya sama). Pembaca lalu memakai susunan yang cocok dengan arah yang dipilih: di *kiri → kanan* panel 1 ada di kiri, di *kanan → kiri* panel 1 ada di kanan (hanya posisi panel yang berpindah; ilustrasi di dalam panel tidak dicerminkan), dan halaman pada tampilan dua halaman ikut berurutan sesuai arahnya. Semua komik contoh Tim Bookshelf dibuat seperti ini. CBZ yang hanya punya satu susunan tetap bisa dibaca; pilihan arah lalu hanya membalik urutan halaman.

## Fitur tahap 3

### Cari dari cerita

Kolom **"Ingat ceritanya, lupa judulnya?"** di beranda menerima gambaran cerita dalam bahasa sehari-hari:

| Kalimat pembaca | Hasil teratas |
| --- | --- |
| tentara yang melawan para raksasa | Attack on Titan |
| umat manusia melawan raksasa | Attack on Titan |
| motor merah | Akira |
| geng motor mengalahkan kekuatan supernatural | Akira |

Cara kerjanya (`app/ir/cerita.py`):

1. Dokumen = sinopsis + kata kunci (kata kunci dihitung dua kali).
2. Prapemrosesan sama dengan pencarian judul: case folding, tokenisasi, stopword (ditambah kata umum kalimat pembaca seperti *seorang, bisa, jadi*), stemming Nazief–Adriani yang divalidasi kamus.
3. TF-IDF sublinear `w = (1 + log10 tf) × log10(N/df)` dan cosine similarity.
4. **Ekspansi sinonim** dari `data/sinonim.json` (*tentara ↔ pasukan, prajurit*; *supernatural ↔ psikis, gaib*), berbobot 0,6.
5. Bonus **cakupan** (berapa banyak kata kueri yang ditemukan) dan bonus **frasa** (kata kunci seperti *motor merah* yang cocok utuh).
6. Hasil yang skornya kurang dari 35% hasil teratas dibuang. Kalau hasil teratas cocok dengan dua bagian cerita atau lebih, buku yang hanya cocok satu kata juga dibuang. Contoh: *si rambut kuning yang ingin menjadi kepala desa* hanya menampilkan Naruto, tanpa buku lain yang kebetulan memuat kata *desa* atau *kuning*.

Tips mengisi kata kunci: masukkan juga **ciri tokoh yang mudah diingat** (*rambut kuning*, *topi jerami*, *anak berkacamata*), karena pembaca sering mengingat tokoh dari penampilannya, bukan namanya.

**Isi lengkap buku domain publik** (`app/ir/isi.py`). Untuk buku berhak akses `domain_publik` yang berkasnya EPUB (sekarang tujuh buku, termasuk *Azab dan Sengsara* dan *Student Hidjo*), sistem juga membaca teks lengkapnya. Jadi adegan, tokoh, atau tempat yang tidak disebut di sinopsis tetap bisa menemukan bukunya.

| Kalimat pembaca | Hasil teratas | Ditemukan di |
| --- | --- | --- |
| anak muda pergi ke negeri belanda untuk belajar | Student Hidjo | isi Bab I |
| sungai di sipirok | Azab dan Sengsara | isi Bab 1 |
| gadis dipaksa menikah dengan lelaki kasar dari medan | Azab dan Sengsara | sinopsis + isi Bab 7 |

1. Teks EPUB dipotong menjadi penggalan ±120 kata yang tidak melewati batas bab. Sampul, daftar isi, keterangan lisensi, dan catatan Bookshelf dilewati. Judul bab ikut dihitung.
2. Prapemrosesannya sama: stopword, stemming yang divalidasi kamus, dan sinonim.
3. Skor penggalan = **cakupan berbobot IDF**, yaitu jumlah idf kata kueri yang ada di penggalan dibagi jumlah idf semua kata kueri. Penggalan baru dihitung kalau skornya ≥ 0,6 dan memuat minimal dua kata kueri. Kata umum seperti *rumah* hanya menyumbang sedikit.
4. Penggabungan dengan hasil sinopsis:
   - buku yang juga cocok dari sinopsis mendapat tambahan 0,2 × cakupan;
   - buku yang hanya cocok dari isinya mendapat skor 0,4 × cakupan, dan hanya ditampilkan kalau skornya ≥ separuh skor teratas.

   Teks yang panjang memuat banyak kata umum, jadi aturan ini menjaga buku yang sinopsisnya memang menggambarkan kueri tetap di atas. *Santri di pondok pesantren* tetap menampilkan Negeri 5 Menara saja.
5. Hasilnya menunjukkan bab dan kata yang cocok (*di isi Bab I: **anak**, **muda***). Kalau buku hanya cocok dari isinya, kutipan singkat penggalannya juga ditampilkan.

Buku berhak cipta tidak pernah diindeks isinya. Indeks isi dibangun sekali saat server menyala (±1 detik untuk tujuh buku) dan baru dibangun ulang kalau berkas EPUB-nya berganti. Evaluasi 43 kueri uji tetap P@1 = 1,00 dan MRR = 1,000 setelah isi buku ikut dicari. Buku yang hanya cocok dari isinya baru ditampilkan kalau hampir semua kata kuerinya (cakupan ≥ 0,8) ada di satu penggalan.

Setiap hasil menampilkan alasannya, misalnya *cocok: **geng motor**, **kekuatan psikis***. Kalau seseorang mengetik kalimat panjang di kolom judul, halaman menawarkan "Cari dari ceritanya".

**Evaluasi** (berguna untuk laporan STKI): `data/uji_cerita.json` berisi 58 kueri uji beserta judul yang benar.

```bash
python scripts/evaluasi_cerita.py                 # P@1 = 1.00 | P@3 = 1.00 | MRR = 1.000
python scripts/evaluasi_cerita.py --tanpa-sinonim # P@1 = 0.95 (kueri seperti "kisah para perompak" gagal)
```

Angka sempurna di sini wajar karena katalognya kecil dan kuerinya ditulis untuk data ini; tambahkan kueri dari teman sekelas supaya evaluasinya lebih jujur.

**Pencarian makna (opsional).** Kalau dipasang `sentence-transformers` dan server dijalankan dengan `BOOKSHELF_SEMANTIK=1`, kalimat pembaca juga dibandingkan maknanya dengan sinopsis memakai model `intfloat/multilingual-e5-small`, lalu kedua peringkat digabung dengan **Reciprocal Rank Fusion** (k = 60). Tanpa itu, aplikasi otomatis memakai TF-IDF + sinonim saja. Jalur ini sudah diuji dengan encoder tiruan, tapi belum dengan model sungguhan karena model tidak bisa diunduh di lingkungan pembuatan proyek ini.

### Genre dan subgenre

Katalog memakai **16 genre utama**, masing-masing dengan subgenrenya. Totalnya 78 subgenre, dan nama subgenre tidak ada yang kembar, jadi setiap subgenre tahu genre induknya. Daftarnya ada di `GENRE_TREE` (`app/config.py`).

| Genre | Subgenre |
| --- | --- |
| Fantasi | Fantasi epik, Dunia lain, Sihir, Mitologi, Cerita rakyat |
| Fiksi ilmiah | Luar angkasa, Distopia, Pascaapokaliptik, Cyberpunk, Steampunk, Robot & mecha, Perjalanan waktu |
| Horor | Hantu, Supranatural, Mistis Nusantara, Gotik, Monster, Zombi |
| Misteri | Detektif, Kriminal, Misteri ringan, Hukum & pengadilan |
| Thriller | Psikologis, Spionase, Konspirasi, Bencana & bertahan hidup |
| Romansa | Romansa remaja, Komedi romantis, Romansa sejarah, Romansa religi, Cinta tragis |
| Aksi & petualangan | Penjelajahan, Bajak laut & lautan, Perang, Koboi, Perjalanan |
| Silat & wuxia | Silat Nusantara, Wuxia, Kultivasi, Ninja & samurai |
| Superhero | Pahlawan lokal, Tim pahlawan, Antihero |
| Komedi | Komedi situasi, Satire, Parodi, Slapstick |
| Drama & keseharian | Keluarga, Sekolah, Persahabatan, Irisan kehidupan, Kuliner, Musik & seni, Olahraga, Dunia kerja, Medis |
| Remaja | Tumbuh dewasa, Teenlit, Kehidupan kampus, Mengejar mimpi |
| Anak-anak | Dongeng, Fabel, Petualangan anak, Cerita bergambar |
| Religi & spiritual | Pesantren, Perjalanan batin, Kisah teladan |
| Sejarah | Kerajaan Nusantara, Masa kolonial, Perang kemerdekaan, Sejarah dunia, Biografi fiksi |
| Sastra | Sastra klasik, Sastra kontemporer, Realisme magis, Kritik sosial, Politik & eksil, Kisah lewat surat |

- Setiap buku punya satu genre utama, paling banyak **tiga** genre tambahan, dan beberapa subgenre. Contohnya, *Negeri 5 Menara* bergenre Drama & keseharian + Remaja + Religi & spiritual, dengan subgenre Pesantren, Persahabatan, Mengejar mimpi, dan Tumbuh dewasa.
- Ada tujuh genre baru: Thriller, Silat & wuxia, Superhero, Remaja, Anak-anak, Religi & spiritual, dan Sastra. Masing-masing mendapat ilustrasi kartu sendiri, digambar dengan gaya yang sama (`static/genres/`). *Si Buta dari Gua Hantu* dan *Panji Tengkorak* sekarang bergenre utama Silat & wuxia, dan *Gundala Putra Petir* bergenre utama Superhero.
- Di beranda, memilih genre memunculkan baris **Subgenre** (`/?genre=Sastra&sub=Sastra+klasik`). Subgenre yang belum punya buku tetap tampil redup, supaya daftarnya lengkap. Subgenre di detail buku bisa diklik.
- Subgenre ikut dihitung sebagai kata kunci di *cari dari cerita*. Contohnya, *cerita silat* menemukan ketiga komik silat. Evaluasi kueri uji (sekarang 58) tetap P@1 = 1,00.
- Di admin, pilihan subgenre menyesuaikan genre utama dan genre tambahan yang dicentang.

### Rekomendasi

- **Buku yang berkaitan** di detail buku (`/api/books/{id}/mirip`): skor gabungan dari seri yang sama (jilid berikutnya paling atas), penulis yang sama, genre, suasana, dan kemiripan sinopsis (cosine TF-IDF). Setiap buku membawa alasan, misalnya *Jilid 2 dari seri Tetralogi Laskar Pelangi* atau *Sama-sama komedi*.
- **Rekomendasi untukmu** di beranda (`/api/rekomendasi`): dihitung dari Rakku (Selesai berbobot 1, Sedang dibaca 0,8, Ingin dibaca 0,5). Buku yang sudah ada di Rakku tidak disarankan lagi, dan setiap saran menyebut *karena kamu membaca …*. Label *Tim Bookshelf* diberi bobot kecil supaya buku contoh tidak mendominasi.

### Suasana dan peringatan konten

- Setiap buku punya 1–3 **suasana** (Hangat, Lucu, Romantis, Menegangkan, Seram, Sedih, Penuh petualangan, Bikin mikir). Baris **"Lagi ingin cerita yang…"** di beranda menyaring rak per suasana (`/?suasana=Lucu`), bisa digabung dengan Novel/Komik dan genre.
- **Peringatan konten** (Kekerasan, Darah & gore, Kematian, Kekerasan seksual, Narkoba, Perang, Diskriminasi) tampil di detail buku dalam keadaan tertutup, supaya tidak membocorkan cerita.
- Isian di `data/books.json`: `"suasana": [...]`, `"peringatan": [...]`. Nilai yang tidak ada di daftar resmi (`app/config.py`) diabaikan. Penilaian untuk 28 buku katalog saya buat dari pengetahuan umum tentang ceritanya; periksa lagi sebelum dipakai serius.

### Halaman admin

Buka **http://localhost:8000/admin**. Token admin diambil dari variabel `ADMIN_TOKEN`; kalau kosong, token acak dibuat sekali dan disimpan di `storage/.admin-token` (lokasinya juga dicetak saat server menyala).

- **Tambah buku** lengkap dengan sinopsis, kata kunci, suasana, peringatan, seri, berkas (EPUB/PDF/CBZ, maks. `MAX_UPLOAD_MB`, default 50 MB), dan sampul. Kalau sampul kosong, diambil dari berkas.
- **Pasang/ganti berkas dan sampul** untuk buku mana pun. Untuk buku katalog, halaman menanyakan apakah karyanya memang domain publik sebelum membuatnya bisa dibaca.
- **Hapus** buku tambahan admin.
- Buku admin memakai id mulai 10001, dan **tidak hilang** saat katalog dimuat ulang dari `books.json`. Buku dari `books.json` selalu mendapat id 1, 2, 3, … sesuai urutan di berkas, jadi tautan dan Rakku pembaca tidak bergeser. Berkas/sampul yang dipasang ke buku `books.json` dicatat di `storage/lampiran.json` dan dipasang lagi setelah seed.

### Pratinjau tautan dan mode offline

- **Open Graph**: tautan `/?buku=12`, `/?seri=…`, dan `/baca/12` yang dibagikan ke WhatsApp/Telegram/X menampilkan judul, sinopsis singkat, dan sampul. Tag ditulis server (penanda `<!--META-->` di `index.html` dan `reader.html`). Beranda memakai `static/og.png`.
- **PWA**: Bookshelf bisa dipasang sebagai aplikasi (manifest + ikon). Service worker (`static/sw.js`, dilayani di `/sw.js`) membuat beranda tetap terbuka saat offline, dan **buku yang pernah dibuka tetap bisa dibaca**: komik diunduh semua halamannya di belakang layar saat pertama dibuka, EPUB/PDF disimpan utuh. Detail buku menampilkan tanda *Bisa dibaca offline*. Kode dan data tetap diambil dari jaringan dulu saat online, jadi tidak ada masalah versi lama.
- Database tahap 1/2 dilengkapi otomatis (kolom baru ditambahkan dengan `ALTER TABLE` saat server menyala).

## Fitur tahap 4

### Akun dan sinkronisasi

**Menjelajah katalog bebas, fitur lainnya wajib masuk** (`app/gerbang.py`).

| Tanpa akun (tamu) | Wajib masuk |
| --- | --- |
| Beranda, cari judul/penulis, cari dari cerita, genre, suasana, seri, detail buku, sampul, menelusuri katalog OPDS | Membaca (`/baca/{id}`, berkas, manifest, halaman komik), Rakku, lanjut membaca, rekomendasi, sorotan, catatan, penanda, sinkronisasi, unduhan OPDS |

Tamu melihat pita ajakan masuk di beranda, tombol **Masuk untuk membaca** dan **Simpan ke Rakku** (ikon gembok) di detail buku, dan ajakan masuk di Rakku. Halaman yang wajib masuk mengalihkan ke `/masuk?lanjut=<alamat>`; setelah masuk atau membuat akun, pembaca langsung kembali ke tujuan (hanya alamat di situs ini). Tautan `/baca/12` yang dibagikan tetap menampilkan pratinjau buku itu. API yang wajib masuk membalas 401. Setelah masuk, tombol nama di bilah atas membuka jendela akun.

- Yang disinkronkan: Rakku, posisi baca, sorotan & catatan, dan penanda halaman. Pengaturan tampilan pembaca (tema, ukuran huruf) tetap per perangkat.
- Saat masuk pertama kali di sebuah browser, data yang sudah ada di browser itu **digabung** ke akun.
- Cara kerja (`static/store.js`, `POST /api/sinkron`): setiap data punya waktu ubah `t`; browser mengirim yang berubah sejak sinkron terakhir, server menyimpan yang lebih baru (*last write wins*) dan membalas semua yang berubah sejak `sejak`. Penghapusan disimpan sebagai *tombstone* (`isi: null`) supaya ikut terhapus di perangkat lain. Sinkron berjalan 2,5 detik setelah ada perubahan, saat tab ditinggalkan, dan tiap menit. Pembaca menunggu sinkron pertama (maks. 2 detik) supaya posisi baca dari perangkat lain langsung dipakai.
- Keluar dari akun menghapus data baca di browser itu (aman untuk komputer bersama); datanya tetap ada di akun. Kalau sesi habis lalu yang masuk akun lain, data akun sebelumnya di browser itu tidak dicampur.
- Di jendela akun: sinkronkan sekarang, unduh salinan data (JSON), ganti kata sandi (memutus sesi perangkat lain), hapus akun beserta semua datanya.
- Keamanan: kata sandi disimpan sebagai hash **scrypt** bergaram; sesi berupa token acak di cookie `HttpOnly; SameSite=Lax` (+ `Secure` di HTTPS) dan yang disimpan server hanya hash-nya (berlaku 60 hari); endpoint yang mengubah data hanya menerima JSON, sehingga tidak bisa dipicu formulir dari situs lain; percobaan masuk yang gagal dibatasi 10 kali per 10 menit per nama pengguna dan per IP. Data akun tidak disimpan oleh service worker.

### Profil: karakter dan warna

Di jendela akun (klik nama di pojok kanan atas), tombol **Ubah profil** membuka pilihan:

- **42 karakter** dalam 4 kelompok (tab di atas daftar pilihan):
  - Semua (42): seluruh karakter sekaligus, dikelompokkan per judul (tab bawaan);
  - Tokoh (10): Kesatria, Penyihir, Astronot, Detektif, Ninja, Beo Bajak Laut, Penyelam, Pesulap, Anjing Pilot, Ratu Lebah;
  - Hewan (16): Kucing Kutu Buku, Burung Hantu, Rubah, Beruang Penjelajah, Panda, Penguin, Kelinci, Orangutan, Komodo, Katak, Gajah, Harimau, Koala, Rusa, Bebek, Kura-kura;
  - Fantasi (8): Naga Kecil, Robot, Unicorn, Alien, Burung Api, Jamur Ajaib, Bintang Kecil, Piring Terbang;
  - Seram & lucu (8): Hantu, Si Tawa, Vampir Kecil, Labu Seram, Mumi, Kelelawar, Roti Bakar, Donat.

  Pembaca juga bisa memakai huruf awal namanya saja (bawaan untuk akun baru).
- **12 warna latar**: hijau, biru, ungu, merah, jingga, kuning, merah muda, abu-abu, toska, biru tua, cokelat, dan zaitun.
- **Nama tampilan**.

Pratinjaunya langsung berubah sebelum disimpan. Profil disimpan di akun (`POST /api/akun/profil`), jadi ikut ke perangkat lain dan tampil di tombol akun serta daftar akun di laman admin. Semua karakter digambar sendiri sebagai SVG di `static/avatar.js`. Server hanya menerima id karakter dan warna yang ada di daftar `KARAKTER` dan `WARNA` (`app/routers/akun.py`).

### Sorotan, catatan, dan penanda

- **Sorotan (EPUB):** pilih teks (tekan lama di layar sentuh) → pilih salah satu dari empat warna, atau **Catatan** untuk menyorot sekaligus menulis catatan. Mengetuk sorotan membuka menu ganti warna / ubah catatan / hapus (dengan *Urungkan*). Satu kata yang dipilih tetap menampilkan tautan ke KBBI Daring.
- **Penanda halaman (semua format):** ikon penanda di bilah atas atau tombol **B**. Ikon terisi kalau halaman yang tampil sudah ditandai.
- Panel kiri pembaca punya tab **Daftar isi · Sorotan · Penanda**; setiap item bisa diketuk untuk melompat ke tempatnya.
- Di beranda: Rakku punya tab **Sorotan & penanda** (dikelompokkan per buku), dan detail buku menampilkan sorotan & penanda buku itu. Tautannya membuka pembaca tepat di tempatnya (`/baca/17#sorotan-<id>`, `#penanda-<id>`).
- Posisi sorotan disimpan sebagai EPUB CFI, jadi tetap tepat walau ukuran huruf atau layar berubah.

### Katalog OPDS

Bookshelf juga bisa dibuka dari aplikasi pembaca ebook yang mendukung **OPDS 1.2** (KOReader, Thorium Reader, Moon+ Reader, Calibre). Tambahkan alamat `http://<alamat-server>:8000/opds` sebagai katalog (alamat lengkapnya juga ada di kaki halaman beranda, dengan tombol salin).

- Akar katalog: *Bisa dibaca gratis*, *Semua buku*, *Novel*, *Komik*, *Menurut genre*.
- Setiap buku membawa judul, penulis, genre, tahun, penerbit, sinopsis, dan sampul. Hanya buku domain publik/berizin yang punya tautan unduh (`/opds/unduh/{id}`), dengan tipe berkas yang benar (EPUB/PDF/CBZ). Buku katalog tetap tampil tanpa tautan unduh. Satu halaman berisi 50 buku (`rel="next"`).
- Menelusuri katalog boleh tanpa akun; **mengunduh wajib masuk**. Aplikasi OPDS memakai HTTP Basic: saat mengunduh, server membalas 401 + `WWW-Authenticate`, lalu aplikasi meminta nama pengguna dan kata sandi akun Bookshelf (di KOReader/Thorium bisa juga diisi saat menambahkan katalog). Pasangan yang benar diingat 10 menit di memori (hanya hash-nya) supaya scrypt tidak dihitung tiap permintaan; percobaan yang salah ikut dibatasi.
- Pencarian di aplikasi memakai **OpenSearch** (`/opds/opensearch.xml` → `/opds/cari?q=`). Kuerinya dicari dengan VSM judul/penulis; kalau tidak ada judul yang cocok, dicari dari gambaran cerita (jadi "ninja yang ingin menjadi hokage" tetap ketemu).

## Fitur tambahan (setelah tahap 4)

**Lupa kata sandi.** Saat membuat akun, pembaca mendapat **kode pemulihan** 16 karakter (ditampilkan sekali, bisa disalin atau diunduh sebagai .txt; server hanya menyimpan hash-nya). Di halaman Masuk → *Lupa kata sandi?* kode itu dipakai untuk membuat kata sandi baru; kode lama hangus, kode baru diberikan, dan semua sesi lama diputus. Kode baru juga bisa dibuat dari jendela akun (butuh kata sandi). Kalau kodenya juga hilang, admin membuat **kata sandi sementara** di `/admin` → *Akun pembaca*.

**Pembaca**
- **Cari di dalam buku** (EPUB & PDF): panel kiri → tab *Cari*, atau tekan `/` / `Ctrl+F`. Tidak peka huruf besar/kecil dan diakritik, dan ikut mencocokkan **ejaan lama** (`uang` ↔ `oewang`, `jaman` ↔ `djaman`, `cerita` ↔ `tjerita`). Hasilnya menampilkan bab, halaman, dan potongan kalimat; diketuk untuk membuka dan menggarisbawahi tempatnya.
- **Geser** ke kiri/kanan untuk ganti halaman di layar sentuh (novel, PDF, komik; komik kanan→kiri otomatis terbalik).
- **Mode gulir** untuk novel, **lebar teks** (sempit/sedang/lebar), dan **perataan** (rata kiri / kiri-kanan) di menu *Aa*.
- **Perkiraan waktu baca** di bilah bawah (`±4 mnt lagi di bab ini`, sisa buku di tooltip), dipelajari dari kecepatan baca sendiri.
- **Catatan kaki** muncul sebagai pop-up di tempat, tidak melompat ke akhir bab.
- **Dibacakan** (menu *Aa*): suara bahasa Indonesia bawaan perangkat (Web Speech API), halaman berganti sendiri; bisa dijeda dan diatur kecepatannya.
- **Kartu kutipan**: dari teks terpilih atau sorotan → gambar 1080×1350 (kutipan, judul, penulis, sampul) untuk dibagikan.
- **Ekspor sorotan & catatan** ke Markdown (tab *Sorotan* di pembaca, atau Rakku → *Sorotan & penanda*).
- Pintasan keyboard (`?`), pengumuman posisi halaman untuk pembaca layar (`aria-live`).

**Rakku**
- **Koleksi** buatan sendiri (mis. "Bacaan liburan"): tombol *Koleksi* di detail buku, tab *Koleksi* di Rakku (ganti nama, hapus).
- **Statistik**: target baca tahunan, hari berturut-turut membaca, grafik halaman 7 hari terakhir, buku yang selesai tahun ini. Halaman dihitung per hari per perangkat lalu dijumlahkan, jadi dua perangkat tidak saling menimpa.
- Koleksi, statistik, dan target ikut tersinkron ke akun.

**Teknis**
- **Pembagian halaman EPUB bersama**: pembaca pertama menghitung lokasi halaman lalu mengirimnya ke `PUT /api/books/{id}/lokasi`; pembaca berikutnya tinggal mengambil (kunci = waktu ubah berkas + huruf per halaman, data divalidasi, yang pertama dipakai).
- **Simpan offline** di detail buku: berkas buku (dan semua halaman komik) disimpan service worker dengan status *Tersedia offline* dan tombol *Hapus*.
- **Pencarian cerita "pintu ajaib"**: kata *ajaib* tidak lagi satu kelompok sinonim dengan *psikis/magis* (dulu Akira dan Cantik Itu Luka ikut muncul), Doraemon diberi kata kunci khas (*pintu ke mana saja*, *baling-baling bambu*, *alat ajaib*), dan kata dari kueri yang tidak ditemukan di cerita mana pun ditampilkan (`tak_cocok` di `/api/cari-cerita`).
- **Uji tampilan** di browser sungguhan: `tests/test_e2e.py` (Playwright; dilewati otomatis kalau belum terpasang — `pip install playwright && python -m playwright install chromium`).

- **Jenis & ketersediaan di bawah judul daftar**: pilihan *Semua / Novel / Komik* dipindah ke bawah judul daftar
  (mis. *Semua buku*), disusul pilihan **Ketersediaan: Semua / Tersedia / Tidak tersedia**. *Tersedia* = bisa dibaca
  gratis di Bookshelf; *Tidak tersedia* = hanya katalog (info dan sinopsis). Tombolnya menampilkan jumlah buku di daftar
  yang sedang dilihat, berlaku juga untuk hasil pencarian, genre, Rakku, dan koleksi, dan tersimpan di URL (`?tersedia=ya|tidak`).

## Bahasa tampilan (12 bahasa)

Seluruh tampilan (beranda, detail buku, Rakku, masuk/daftar, jendela akun, pembaca, dan admin) tersedia dalam
**Bahasa Indonesia, English, Español, Français, Deutsch, Português, Русский, العربية, हिन्दी, 中文, 日本語, 한국어**.

- Bahasa awal mengikuti bahasa browser (bahasa Melayu memakai bahasa Indonesia); selain itu bahasa Indonesia.
- Ganti lewat tombol bola dunia di bilah atas, kaki halaman, halaman Masuk, jendela akun, menu *Aa* di pembaca, atau laman admin.
- Pilihan disimpan di browser **dan** di akun (`POST /api/akun/profil` dengan `{"bahasa": "ja"}`), jadi ikut ke perangkat lain.
- Bahasa Arab memakai tata letak **kanan-ke-kiri**; isi buku, sinopsis, dan penggeser posisi baca tetap mengikuti arah buku.
- Tanggal, angka, dan bentuk jamak mengikuti aturan tiap bahasa (`Intl`; mis. bahasa Rusia 3 bentuk, Arab 6 bentuk).
- Nama genre, subgenre, suasana, peringatan konten, karakter profil, pesan galat dari server, dan alasan rekomendasi ikut diterjemahkan.
- Judul buku dan nama penulis tidak diterjemahkan (nama diri).

### Sinopsis, cari dari cerita, dan isi buku ikut bahasa

| Bagian | Bagaimana | Di mana |
|---|---|---|
| Sinopsis, keterangan isi & sampul | Diterjemahkan tim (ditulis tangan, bukan mesin) untuk ke-58 buku di 11 bahasa. Aslinya bisa dibuka lewat *Diterjemahkan dari bahasa Indonesia · lihat aslinya*. Buku baru yang belum diterjemahkan tetap tampil asli + tautan **Terjemahkan ↗**. | Semua browser |
| Cari dari cerita | Kueri dicocokkan ke indeks bahasa Indonesia **dan** indeks bahasa tampilan (BM25 per bahasa, tokenisasi sesuai aksara). Contoh kueri di bawah kotak juga dalam bahasa tampilan. Kueri bahasa Indonesia tetap jalan di bahasa apa pun. | Semua browser |
| Isi buku (EPUB) | *Aa → Isi buku: Asli / Terjemahan* (muncul kalau bahasa buku ≠ bahasa tampilan, jadi buku berbahasa Inggris bisa dibaca dalam bahasa Indonesia). Diterjemahkan per bab oleh **Translator API bawaan browser**, di perangkat pembaca; isi buku tidak dikirim ke server mana pun. Model diunduh sekali. | Chrome 138+ / Edge desktop. Browser lain (termasuk ponsel) tetap asli, dengan keterangan. |
| Isi PDF & komik | Tidak diterjemahkan otomatis (PDF: pilih teks → *Terjemahkan ↗*; komik berupa gambar). | — |

Catatan mode terjemahan isi: sorotan dan *cari di buku* hanya untuk teks asli (posisinya mengacu ke teks asli); nomor halaman
tetap dihitung dari teks asli supaya sama untuk semua pembaca; *Dibacakan* memakai suara bahasa tampilan; judul bab di daftar isi
ikut diterjemahkan. Kalau API-nya ada tapi tidak menjawab dalam 2,5 detik, pembaca menganggapnya tidak tersedia.

Sumber terjemahan buku: `i18n/buku/<kode>.txt` (format dijelaskan di kepala `i18n/buku/en.txt`):

```
@sampul = <keterangan sampul yang dipakai berulang>
CONTOH: <3 contoh kotak cari> | <2 contoh untuk pesan "belum ketemu">
## <judul buku persis seperti di data/books.json>
S: <sinopsis>
K: <kata kunci untuk cari dari cerita, dipisah |>
KI: <keterangan isi>      KS: <keterangan sampul atau @sampul>
## UJI
<kueri dalam bahasa itu> => <judul yang benar>
```

Hasil gabungan semua indeks disaring dengan aturan yang sama seperti indeks bahasa Indonesia: hasil di bawah 50% skor
teratas dibuang, begitu juga hasil yang hanya cocok satu kata padahal hasil teratas cocok beberapa kata
(`RASIO_GABUNG` di `app/services/search_service.py`). Jadi kueri spesifik seperti *humanity fighting giants* hanya
menampilkan Attack on Titan, sedangkan kueri umum (*detektif*, *bajak laut*) tetap menampilkan beberapa buku.

Ketepatan cari dari cerita per bahasa (58 kueri uji tiap bahasa, terjemahan dari `data/uji_cerita.json`):
P@1 = 1,00 dan MRR = 1,00 untuk en, es, fr, de, pt, ru, ar, hi, zh, ja, ko; bahasa Indonesia tetap P@1 = 1,00.
`tests/test_bahasa.py` menjaga ambang P@1 ≥ 0,95 per bahasa.

Cara kerjanya:

- Teks sumber ditulis dalam bahasa Indonesia dan dipakai langsung sebagai kunci: `T("Simpan ke Rakku")` di JavaScript,
  atribut `data-i18n` / `data-i18n-html` / `data-i18n-attr` di HTML (`static/i18n.js`).
- Terjemahan ditulis di `i18n/<kode>.txt`, satu baris per teks: `<id> <terjemahan>`. `<id>` adalah 6 huruf sha1 teks sumber
  (daftarnya di `i18n/kunci.txt`). Bentuk jamak dipisah ` ‖ `.
- `python scripts/bangun_bahasa.py` mengumpulkan semua teks sumber (JS, HTML, pesan galat server, data genre/avatar),
  memeriksa setiap bahasa (teks yang belum diterjemahkan, variabel `{x}` yang hilang, tag HTML yang berbeda), lalu
  membuat `static/lang/<kode>.js`. Jalankan setiap kali teks tampilan diubah; `tests/test_bahasa.py` gagal kalau ada yang terlewat.
- Menambah bahasa baru: tambahkan kodenya di `BAHASA` (`app/config.py`) dan `DAFTAR` (`static/i18n.js`), lalu tulis `i18n/<kode>.txt`.

## Literatur dunia (15 buku domain publik)

Rak **Sastra → Sastra dunia** berisi 15 karya klasik dari luar negeri yang bisa dibaca penuh, lengkap dengan sampulnya:

| Judul | Pengarang (asal) | Catatan |
|---|---|---|
| Alice’s Adventures in Wonderland | Lewis Carroll (Inggris) | 42 ilustrasi John Tenniel |
| The Adventures of Sherlock Holmes | Arthur Conan Doyle (Skotlandia) | |
| Frankenstein | Mary Shelley (Inggris) | |
| Dracula | Bram Stoker (Irlandia) | |
| Pride and Prejudice | Jane Austen (Inggris) | |
| The Time Machine | H. G. Wells (Inggris) | |
| Around the World in Eighty Days | Jules Verne (Prancis) | terj. George Makepeace Towle |
| Crime and Punishment | Fyodor Dostoevsky (Rusia) | terj. Constance Garnett |
| Treasure Island | Robert Louis Stevenson (Skotlandia) | |
| The Strange Case of Dr. Jekyll and Mr. Hyde | Robert Louis Stevenson | |
| The Jungle Book | Rudyard Kipling (India/Inggris) | |
| Anne of Green Gables | L. M. Montgomery (Kanada) | |
| The Home and the World | Rabindranath Tagore (India) | terj. Surendranath Tagore |
| Household Tales | Jacob & Wilhelm Grimm (Jerman) | terj. Margaret Hunt |
| Peter and Wendy | J. M. Barrie (Skotlandia) | |

- **Sumber**: edisi [Standard Ebooks](https://standardebooks.org) (teks dikoreksi relawan, dilepas CC0), diambil dari GitHub
  dan dibangun dengan alat resmi mereka (`se build`); langkahnya di kepala `scripts/siapkan_literatur_dunia.py`.
- **Status domain publik**: dipakai kriteria yang sama dengan buku Indonesia: *semua* pencipta wafat lebih dari 70 tahun lalu,
  termasuk penerjemah, ilustrator, dan pelukis sampul (yang termuda Abanindranath Tagore, wafat 1951). Tahun wafatnya
  tercatat di `DAFTAR` skrip itu dan diperiksa tes.
- **Sampul**: sampul Standard Ebooks, yaitu lukisan domain publik + judul. Nama lukisan dan pelukisnya disebut di *Tentang sampul*.
- **Bahasa buku**: kolom baru `bahasa` (bawaan `id`). Buku berbahasa lain diberi label kode bahasa di sampulnya (EN), detailnya
  menyebut *Bahasa buku*, dan pembaca menyesuaikan diri: kamus kata terpilih memakai Wiktionary bahasa itu (KBBI hanya untuk
  buku berbahasa Indonesia), *Dibacakan* memakai suara bahasa buku, dan terjemahan isi berangkat dari bahasa buku.
- Sinopsis tetap ditulis dalam bahasa Indonesia (dengan kata-kata sendiri) dan diterjemahkan ke 11 bahasa seperti buku lain,
  jadi *cari dari cerita* menemukannya dari bahasa apa pun. Indeks isi lengkap (stemmer bahasa Indonesia) hanya memuat buku
  berbahasa Indonesia.
- Ilustrasi SVG hasil trace yang berat diganti PNG dari pindaian sumbernya (Alice: 14,7 MB → 5,4 MB).

## Laman pantau admin

`/admin` sekarang punya tiga tab: **Pantau**, **Buku** (tambah & kelola buku seperti sebelumnya), dan **Akun pembaca**.

- **Pantau** (rentang 7/30/90 hari):
  - ringkasan: pengguna (dan yang baru), aktif 7 hari, sesi masuk aktif, halaman dibaca, buku dibuka, pencarian (dan yang tanpa hasil), sorotan/penanda/koleksi, unduhan OPDS, pengguna yang memasang target;
  - grafik harian: halaman dibaca, pencarian, buku dibuka, pendaftar baru (arahkan kursor untuk angka per hari; tiap grafik bisa dilihat sebagai tabel);
  - buku paling diminati (dibuka, sedang dibaca, di Rakku, disorot, diunduh lewat OPDS);
  - pencarian judul & cari dari cerita teratas, dan **pencarian tanpa hasil** sebagai bahan memperbaiki kata kunci/sinonim;
  - sorotan populer, keamanan akun (masuk, gagal masuk, akun terkunci sementara, akun tanpa kode pemulihan), dan sistem (versi, ukuran database & berkas, pembagian halaman tersimpan).
- **Akun pembaca**: daftar akun (terakhir aktif, jumlah isi Rakku/sorotan/penanda/koleksi, ada tidaknya kode pemulihan) dan tombol kata sandi sementara.
- **Privasi**: aktivitas dicatat di tabel `peristiwa` **tanpa** id pengguna maupun alamat IP (hanya jenis, kueri atau id buku, jumlah hasil, waktu) dan dibuang setelah 180 hari. Ketik-langsung di kotak cari digabung menjadi satu kueri akhir. Isi sorotan dan catatan pribadi tidak pernah ditampilkan; *sorotan populer* hanya memuat kutipan yang disorot oleh minimal 2 pembaca berbeda.
- API: `GET /api/admin/pantau?hari=30` (butuh token admin).

## Struktur

```text
app/
  main.py                 # app FastAPI, memuat indeks saat menyala
  config.py               # path, daftar genre
  db.py, models.py        # SQLite + SQLModel (book, book_genre, author, book_author, user, sesi, datapembaca)
  ir/ir.py                # mesin VSM (bisa ditukar dengan ir.py proyek STKI)
  services/
    search_service.py     # membungkus ir.py + indeks penulis
    author_index.py       # pencarian nama penulis
    seed.py               # books.json -> database
    ebook_service.py      # cek format, sampul, halaman komik, pasang berkas, lampiran
    meta.py               # tag Open Graph per halaman
  routers/books.py, search.py
  routers/reader.py       # /baca, berkas, manifest, halaman komik, seri
  routers/admin.py        # /admin dan /api/admin/* (butuh token)
  gerbang.py              # siapa boleh apa: katalog terbuka, membaca dkk. wajib masuk
  routers/akun.py         # akun, sesi, /api/sinkron (tahap 4)
  routers/opds.py         # katalog OPDS 1.2 (tahap 4)
  routers/pantau.py       # ringkasan pemakaian untuk laman pantau admin
  services/pantau.py      # pencatat aktivitas tanpa data pribadi
  services/akun.py        # hash kata sandi (scrypt) dan sesi
  ir/cerita.py            # cari dari cerita: TF-IDF sinopsis + sinonim
  ir/isi.py               # cari dari cerita: isi lengkap EPUB buku domain publik
  ir/semantik.py          # opsional: embedding + Reciprocal Rank Fusion
  ir/multibahasa.py       # cari dari cerita dalam 11 bahasa lain (BM25 per bahasa) + terjemahan sinopsis
static/index.html, style.css, script.js
static/store.js           # Rakku, progres, sorotan, penanda (localStorage) + sinkron ke akun
static/akun.js            # tombol & jendela akun di beranda
static/masuk.html, masuk.js   # halaman masuk / daftar
static/reader.html, reader.css, reader.js
static/admin.html, admin.css, admin.js
static/i18n.js            # bahasa tampilan: T(), pemilih bahasa, RTL
static/terjemah.js        # terjemahan isi EPUB di perangkat (Translator API bawaan browser)
static/lang/*.js          # kamus 11 bahasa (dibuat oleh scripts/bangun_bahasa.py)
i18n/                     # sumber terjemahan: kunci.txt + <kode>.txt; buku/<kode>.txt = sinopsis & kata kunci per bahasa
static/sw.js, manifest.webmanifest, icons/, og.png   # PWA dan pratinjau tautan
static/vendor/            # epub.js, JSZip, PDF.js (+ lisensinya)
static/genres/*.webp      # ilustrasi latar 16 kartu genre
data/books.json           # DATA CONTOH
data/demo/                # berkas buku contoh (EPUB, PDF, CBZ)
data/sinonim.json         # kelompok kata searti untuk cari dari cerita
data/uji_cerita.json      # kueri uji + jawaban benar untuk evaluasi
data/demo/sampul/         # sampul bergambar buku contoh (JPG 600x900)
storage/ebooks, covers    # berkas dan sampul yang dipasang
scripts/seed_from_json.py, attach_file.py, make_demo_files.py, evaluasi_cerita.py, bangun_bahasa.py
tests/
```

## Mengganti dengan data dan `ir.py` milikmu

**Data.** `data/books.json` saat ini berisi 58 buku; 32 di antaranya bisa dibaca (10 buku contoh Tim Bookshelf dan 22 buku domain publik). Ganti dengan milikmu lalu jalankan `python scripts/seed_from_json.py`. Bentuk lama (`judul`, `pengarang`, `genre`, `tahun`, `penerbit`) tetap diterima: jenis Novel/Komik dan genre ditebak dari kolom `genre` (misalnya "manga" → komik). Kolom tambahan yang didukung:

| Kolom | Contoh |
| --- | --- |
| `jenis` | `"novel"` atau `"komik"` |
| `genre` | salah satu dari 16 genre di `GENRE_TREE` (`app/config.py`) |
| `genre_tambahan` | `["Fantasi"]` (paling banyak tiga) |
| `subgenre` | `["Detektif", "Kriminal"]`. Hanya subgenre milik genre utama atau genre tambahan buku itu yang diterima. |
| `pengarang` | `"Tsugumi Ohba; Takeshi Obata"` untuk lebih dari satu nama |
| `sinopsis`, `kata_kunci` | dipakai rekomendasi dan cari dari cerita (tahap 3) |
| `seri`, `nomor_seri` | untuk halaman seri |
| `arah_baca` | `"ltr"`, `"rtl"` (manga), `"gulir"` |
| `hak_akses` | `"katalog"`, `"domain_publik"`, `"izin"` |
| `file` | `"demo/surat-dari-kota-hujan.epub"` (berkas yang dipasang saat seed) |
| `sampul` | `"demo/sampul/surat-dari-kota-hujan.jpg"` (gambar sampul, relatif ke `data/`) |

Metadata contoh (tahun, penerbit, sinopsis) ditulis dari ingatan; periksa ulang sebelum dipakai di laporan.

**Mesin pencarian.** Aplikasi hanya memakai kelas `IRIndex` dari `app/ir/ir.py`:

```python
ix = IRIndex(daftar_judul)          # bangun indeks
hits = ix.search(kueri)             # -> list Hit(doc, score, matched, kind)
```

Kalau `ir.py` dari proyek STKI dipakai, cukup buat pembungkus kecil dengan bentuk yang sama, atau sesuaikan dua baris di `app/services/search_service.py` (`IRIndex(...)` di `rebuild` dan `self.title_index.search(...)`).

## API

| Metode | Path | Fungsi |
| --- | --- | --- |
| GET | `/api/books?genre=&subgenre=&jenis=&penulis=&urut=` | Daftar buku dengan filter |
| GET | `/api/books/{id}` | Detail buku |
| GET | `/api/books/{id}/cover` | Gambar sampul (404 kalau belum ada) |
| GET | `/api/search?q=&jenis=&urut=&limit=` | Hasil berperingkat + penulis yang cocok |
| GET | `/api/suggest?q=` | 5 judul + 2 penulis untuk saran |
| GET | `/api/authors/{slug}` | Penulis dan semua bukunya |
| GET | `/api/genres` | 16 genre beserta jumlah novel, komik, dan jumlah buku per subgenre |
| GET | `/api/series/{slug}` | Seri dan semua jilidnya, urut nomor |
| GET | `/baca/{id}` | Halaman pembaca (dialihkan ke detail kalau buku hanya katalog) |
| GET | `/api/books/{id}/manifest` | Format, arah baca, jumlah halaman, jilid sebelum/sesudah |
| GET | `/api/books/{id}/file` | Berkas EPUB/PDF/CBZ (wajib masuk; 403 untuk buku katalog) |
| GET | `/api/books/{id}/pages/{n}` | Halaman ke-n komik CBZ |
| GET | `/api/cari-cerita?q=&bahasa=` | Cari dari gambaran cerita; hasil membawa `cocok` dan `frasa`. `bahasa` (kode 2 huruf) ikut mencocokkan indeks bahasa itu |
| GET | `/api/terjemahan/{kode}` | Sinopsis & keterangan buku dalam bahasa `kode` (per id buku) + contoh kueri cari dari cerita |
| GET | `/api/books/{id}/mirip` | Buku yang berkaitan beserta alasannya |
| GET | `/api/rekomendasi?selesai=&sedang=&ingin=` | Rekomendasi dari Rakku (id dipisah koma) |
| GET | `/api/suasana` | Daftar suasana dan jumlah bukunya; `/api/books?suasana=Lucu` untuk menyaring |
| GET/POST/DELETE | `/api/admin/...` | Tambah buku, pasang berkas/sampul, hapus (header `X-Admin-Token`) |
| GET | `/api/akun/saya` | Status masuk (`{"masuk": false}` atau nama pengguna) |
| POST | `/api/akun/daftar`, `/masuk`, `/keluar` | Daftar, masuk, keluar (JSON; sesi di cookie) |
| POST | `/api/akun/ganti-sandi`, `/hapus` | Ganti kata sandi; hapus akun + semua datanya |
| POST | `/api/akun/profil` | Ubah nama tampilan, karakter profil, warna latarnya, dan bahasa tampilan |
| GET | `/api/akun/ekspor` | Unduh semua data akun (JSON) |
| POST | `/api/sinkron` | `{sejak, data: [{jenis, kunci, isi, t}]}` → perubahan sejak `sejak` + `sekarang` |
| GET | `/opds`, `/opds/baca`, `/opds/semua`, `/opds/jenis/{novel,komik}`, `/opds/genre[/{nama}]` | Katalog OPDS |
| GET | `/opds/cari?q=`, `/opds/opensearch.xml` | Pencarian OPDS |
| POST | `/api/akun/pulihkan`, `/api/akun/kode-pemulihan` | Lupa kata sandi (kode pemulihan); buat kode baru |
| POST | `/api/admin/akun/{username}/reset-sandi` | Kata sandi sementara (butuh token admin) |
| GET/PUT | `/api/books/{id}/lokasi?n=` | Pembagian halaman EPUB bersama (wajib masuk) |
| GET | `/opds/unduh/{id}` | Unduh buku untuk aplikasi OPDS (wajib masuk, HTTP Basic) |
| GET | `/masuk?lanjut=` | Halaman masuk/daftar; yang sudah masuk langsung dialihkan |
| GET | `/api/health` | Cek server |

## Pustaka pihak ketiga

| Pustaka | Dipakai untuk | Lisensi |
| --- | --- | --- |
| epub.js 0.3.93, JSZip 3.10 | membaca EPUB di browser | BSD-2 / MIT (`static/vendor/`) |
| PDF.js 6.5 | membaca PDF di browser | Apache-2.0 |
| pypdfium2 | sampul dari halaman pertama PDF | Apache-2.0 / BSD-3 |
| Pillow | memperkecil sampul | MIT-CMU |
| reportlab | hanya untuk membuat PDF contoh | BSD |

pypdfium2 dipilih sebagai pengganti PyMuPDF karena PyMuPDF berlisensi AGPL.

---

Dibuat oleh **Rizqi Aditya**, Teknik Informatika, Universitas Dian Nuswantoro.
