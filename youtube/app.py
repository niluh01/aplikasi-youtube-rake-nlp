import re
from urllib.parse import parse_qs, urlparse

import pandas as pd
import streamlit as st
from youtube_transcript_api import YouTubeTranscriptApi


# ==============================================================================
# DAFTAR STOPWORDS BAHASA INDONESIA (EKSPLISIT)
# Kata-kata umum dan kata pengisi (filler words) yang sering muncul di video
# YouTube. Setiap kali algoritma bertemu kata di bawah ini, frasa akan diputus.
# Anda dapat menambah atau menghapus kata di daftar ini sesuai kebutuhan.
# ==============================================================================
DAFTAR_STOPWORDS = [
    # Kata hubung, kata depan, kata tunjuk, dan kata ganti umum (sesuai spesifikasi)
    "yang", "dan", "di", "ke", "dari", "ini", "itu", "untuk", "dengan",
    "adalah", "pada", "dalam", "sebagai", "oleh", "akan", "atau", "juga",
    "sudah", "saya", "kita", "mereka",
    # Kata pengisi / bahasa lisan yang sering muncul di transkrip YouTube
    "guys", "oke", "nah", "jadi", "gitu", "ya", "iya", "aja", "sih", "nih",
    "tuh", "dong", "deh", "kan", "lah", "kok", "halo", "teman",
    # Stopwords tambahan Bahasa Indonesia yang umum dipakai
    "tidak", "tak", "bukan", "ada", "bisa", "dapat", "harus", "perlu",
    "mau", "ingin", "telah", "sedang", "masih", "lagi", "sangat", "lebih",
    "paling", "hanya", "saja", "cuma", "seperti", "karena", "sebab", "jika",
    "kalau", "kalo", "bila", "agar", "supaya", "bahwa", "namun", "tetapi",
    "tapi", "melainkan", "sedangkan", "serta", "maupun", "hingga", "sampai",
    "saat", "ketika", "waktu", "setelah", "sebelum", "selama", "tentang",
    "mengenai", "terhadap", "antara", "tanpa", "melalui", "secara", "bagi",
    "buat", "kami", "aku", "kamu", "anda", "dia", "ia", "beliau", "kalian",
    "apa", "siapa", "mana", "bagaimana", "kenapa", "mengapa", "kapan",
    "berapa", "semua", "setiap", "beberapa", "banyak", "sedikit", "satu",
    "dua", "hal", "tersebut", "lain", "lainnya", "pun", "nya", "lalu",
    "kemudian", "terus", "sekarang", "nanti", "tadi", "memang", "banget",
]


# ==============================================================================
# FUNGSI 1: EKSTRAK VIDEO ID DARI URL YOUTUBE
# ==============================================================================
def ekstrak_video_id(url):
    """Mengambil ID video YouTube (11 karakter) dari berbagai format link."""
    url = url.strip()
    if not url:
        return None

    # Jika pengguna langsung memasukkan ID video (11 karakter tanpa spasi)
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url):
        return url

    # Memecah komponen URL menggunakan library standar urllib.parse
    parsed_url = urlparse(url)
    host = parsed_url.netloc.lower()
    path = parsed_url.path

    # Format 1: https://youtu.be/VIDEO_ID
    if "youtu.be" in host:
        video_id = path.lstrip("/").split("/")[0]
        if video_id:
            return video_id

    # Format 2: https://www.youtube.com/watch?v=VIDEO_ID
    # Format 3: /shorts/VIDEO_ID, /embed/VIDEO_ID, /live/VIDEO_ID
    if "youtube.com" in host:
        query_params = parse_qs(parsed_url.query)
        if "v" in query_params:
            return query_params["v"][0]

        bagian_path = path.strip("/").split("/")
        if len(bagian_path) >= 2 and bagian_path[0] in ["shorts", "embed", "live"]:
            return bagian_path[1]

    return None


# ==============================================================================
# FUNGSI 2: AMBIL TRANSKRIP YOUTUBE
# ==============================================================================
def ambil_transkrip_youtube(url):
    """Menarik teks transkrip otomatis dari YouTube (prioritas 'id', lalu 'en')."""
    video_id = ekstrak_video_id(url)
    if video_id is None:
        return None, "Link YouTube tidak valid. Pastikan Anda menyalin URL video YouTube dengan benar."

    try:
        # Mendukung youtube-transcript-api versi baru (v1.x) maupun versi lama (v0.x)
        if hasattr(YouTubeTranscriptApi, "get_transcript"):
            data_transkrip = YouTubeTranscriptApi.get_transcript(
                video_id, languages=["id", "en"]
            )
        else:
            api_youtube = YouTubeTranscriptApi()
            data_transkrip = api_youtube.fetch(
                video_id, languages=["id", "en"]
            )

        # Menggabungkan seluruh potongan teks subtitle menjadi satu paragraf utuh
        daftar_kalimat = []
        for item in data_transkrip:
            if hasattr(item, "text"):
                potongan_teks = item.text
            else:
                potongan_teks = item["text"]

            # Bersihkan karakter baris baru di dalam potongan subtitle
            potongan_teks = potongan_teks.replace("\n", " ").strip()
            if potongan_teks:
                daftar_kalimat.append(potongan_teks)

        teks_lengkap = " ".join(daftar_kalimat)

        if not teks_lengkap.strip():
            return None, "Transkrip ditemukan, tetapi isinya kosong."

        return teks_lengkap, None

    except Exception as error:
        pesan_error = str(error).lower()

        if "disabled" in pesan_error:
            pesan_ramah = "Subtitle/transkrip dinonaktifkan oleh pemilik video ini."
        elif "no transcript" in pesan_error or "notranscriptfound" in pesan_error:
            pesan_ramah = "Video ini belum memiliki transkrip Bahasa Indonesia ('id') maupun Inggris ('en')."
        elif "unavailable" in pesan_error or "unplayable" in pesan_error:
            pesan_ramah = "Video tidak dapat diakses atau tidak ditemukan (mungkin privat atau dihapus)."
        elif "ipblocked" in pesan_error or "requestblocked" in pesan_error or "429" in pesan_error:
            pesan_ramah = "Akses ke YouTube sementara dibatasi. Silakan coba lagi nanti atau gunakan Tab 'Teks Manual / Upload File'."
        else:
            pesan_ramah = f"Gagal mengambil transkrip YouTube. Detail: {error}"

        return None, pesan_ramah


# ==============================================================================
# FUNGSI 3: PREPROCESSING & PEMECAHAN TEKS MENJADI KANDIDAT FRASA
# ==============================================================================
def preprocessing_dan_pecah_frasa(teks, daftar_stopwords):
    """
    Membersihkan teks (case folding & hapus noise), lalu memecah teks menjadi
    kandidat frasa setiap kali bertemu tanda baca atau kata stopword.
    """
    # 1. Case folding: ubah seluruh huruf menjadi huruf kecil (lowercase)
    teks_kecil = teks.lower()

    # 2. Hapus tag penanda suara di transkrip YouTube seperti [musik], [tepuk tangan]
    teks_kecil = re.sub(r"\[.*?\]", " | ", teks_kecil)

    # 3. Ganti semua tanda baca dan baris baru dengan pemisah khusus " | "
    #    Tujuannya agar tanda baca memutus frasa, bukan menempel pada kata.
    tanda_baca = '.,!?;:()[]{}"\'/\\~`@#$%^&*+=<>—–\n\r\t'
    for simbol in tanda_baca:
        teks_kecil = teks_kecil.replace(simbol, " | ")

    # 4. Pecah teks menjadi daftar kata/token berdasarkan spasi
    daftar_token = teks_kecil.split()

    # Ubah daftar stopwords menjadi set agar pengecekan lebih cepat
    set_stopwords = set(daftar_stopwords)

    # 5. Bangun daftar kandidat frasa menggunakan perulangan for biasa
    kandidat_frasa = []
    frasa_sementara = []

    for token in daftar_token:
        # Rapikan tanda hubung di awal atau akhir kata (jika ada)
        kata = token.strip("-_")

        # Cek apakah token merupakan pemisah tanda baca, stopword, kosong, atau angka murni
        adalah_pemisah = (
            kata == "|"
            or kata == ""
            or kata in set_stopwords
            or kata.isdigit()
        )

        if adalah_pemisah:
            # Jika sebelumnya sudah terkumpul kata-kata, simpan sebagai satu kandidat frasa
            if len(frasa_sementara) > 0:
                frasa_gabungan = " ".join(frasa_sementara)
                kandidat_frasa.append(frasa_gabungan)
                frasa_sementara = []
        else:
            # Jika bukan stopword/pemisah, masukkan kata ke frasa yang sedang dibangun
            frasa_sementara.append(kata)

    # Simpan frasa terakhir jika masih ada sisa di akhir teks
    if len(frasa_sementara) > 0:
        frasa_gabungan = " ".join(frasa_sementara)
        kandidat_frasa.append(frasa_gabungan)

    return kandidat_frasa


# ==============================================================================
# FUNGSI BANTUAN UNTUK PENGURUTAN SKOR (MENGHINDARI LAMBDA)
# ==============================================================================
def ambil_nilai_skor_frasa(item):
    """Mengambil nilai skor frasa (elemen indeks ke-1) untuk keperluan sorting."""
    return item["Skor Frasa"]


def ambil_nilai_skor_kata(item):
    """Mengambil nilai skor kata (elemen indeks ke-3) untuk keperluan sorting."""
    return item["Skor Kata"]


# ==============================================================================
# FUNGSI 4: PERHITUNGAN ALGORITMA RAKE SECARA MANUAL
# ==============================================================================
def hitung_rake_manual(kandidat_frasa):
    """
    Menghitung metrik RAKE secara manual menggunakan list dan dictionary:
    1. Frequency (freq): jumlah kemunculan tiap kata.
    2. Degree (deg): jumlah pasangan kata yang muncul bersama dalam satu frasa
       (termasuk kata itu sendiri, yaitu sama dengan panjang frasa tersebut).
    3. Skor Kata = Degree / Frequency.
    4. Skor Frasa = jumlah Skor Kata dari seluruh kata penyusun frasa.
    """
    freq_kata = {}
    degree_kata = {}
    kemunculan_frasa = {}

    # Langkah A: Hitung Frequency dan Degree untuk setiap kata
    for frasa in kandidat_frasa:
        # Hitung juga berapa kali frasa yang sama persis muncul di dokumen
        if frasa in kemunculan_frasa:
            kemunculan_frasa[frasa] = kemunculan_frasa[frasa] + 1
        else:
            kemunculan_frasa[frasa] = 1

        daftar_kata_frasa = frasa.split()
        panjang_frasa = len(daftar_kata_frasa)

        for kata in daftar_kata_frasa:
            # Tambah Frequency kata sebanyak 1
            if kata in freq_kata:
                freq_kata[kata] = freq_kata[kata] + 1
            else:
                freq_kata[kata] = 1

            # Tambah Degree kata sebanyak jumlah kata yang ada di frasa ini
            # (mencakup kata lain di frasa tersebut + kata itu sendiri)
            if kata in degree_kata:
                degree_kata[kata] = degree_kata[kata] + panjang_frasa
            else:
                degree_kata[kata] = panjang_frasa

    # Langkah B: Hitung Skor Kata = Degree / Frequency
    skor_kata = {}
    detail_kata_list = []

    for kata in freq_kata:
        nilai_freq = freq_kata[kata]
        nilai_degree = degree_kata[kata]
        nilai_skor = nilai_degree / nilai_freq

        skor_kata[kata] = nilai_skor
        detail_kata_list.append(
            {
                "Kata": kata,
                "Frequency": nilai_freq,
                "Degree": nilai_degree,
                "Skor Kata": round(nilai_skor, 2),
            }
        )

    # Langkah C: Hitung Skor Frasa dengan menjumlahkan skor tiap kata penyusunnya
    # Gunakan dictionary agar frasa yang sama persis tidak muncul ganda di peringkat
    skor_frasa_unik = {}

    for frasa in kandidat_frasa:
        if frasa not in skor_frasa_unik:
            total_skor = 0.0
            daftar_kata_frasa = frasa.split()

            for kata in daftar_kata_frasa:
                total_skor = total_skor + skor_kata[kata]

            skor_frasa_unik[frasa] = total_skor

    # Susun hasil frasa ke dalam list dictionary untuk ditampilkan di tabel
    hasil_frasa_list = []
    for frasa in skor_frasa_unik:
        hasil_frasa_list.append(
            {
                "Frasa Kunci": frasa,
                "Skor Frasa": round(skor_frasa_unik[frasa], 2),
                "Jumlah Kata": len(frasa.split()),
                "Kemunculan": kemunculan_frasa[frasa],
            }
        )

    # Langkah D: Urutkan hasil frasa dan rincian kata dari skor tertinggi ke terendah
    hasil_frasa_list.sort(key=ambil_nilai_skor_frasa, reverse=True)
    detail_kata_list.sort(key=ambil_nilai_skor_kata, reverse=True)

    return hasil_frasa_list, detail_kata_list


# ==============================================================================
# FUNGSI 5: TAMPILAN OUTPUT HASIL EKSTRAKSI DI STREAMLIT
# ==============================================================================
def tampilkan_hasil_ekstraksi(teks_sumber, jumlah_top):
    """Menjalankan seluruh alur RAKE dan menampilkan tabel, grafik, serta rincian hitung."""
    if not teks_sumber or not teks_sumber.strip():
        st.warning("Teks masih kosong. Silakan masukkan teks atau ambil transkrip terlebih dahulu.")
        return

    # Tahap 1: Preprocessing dan pemecahan kandidat frasa
    kandidat_frasa = preprocessing_dan_pecah_frasa(teks_sumber, DAFTAR_STOPWORDS)

    if len(kandidat_frasa) == 0:
        st.warning("Tidak ada kandidat frasa yang ditemukan setelah proses penghapusan stopwords.")
        return

    # Tahap 2: Hitung skor RAKE secara manual
    hasil_frasa_list, detail_kata_list = hitung_rake_manual(kandidat_frasa)

    # Ambil Top N frasa teratas (misalnya Top 5 atau Top 10)
    top_frasa_list = hasil_frasa_list[:jumlah_top]

    # Konversi ke pandas DataFrame
    df_top_frasa = pd.DataFrame(top_frasa_list)
    df_top_frasa.insert(0, "Peringkat", range(1, len(df_top_frasa) + 1))

    df_detail_kata = pd.DataFrame(detail_kata_list)

    # Ringkasan metrik singkat di bagian atas hasil
    st.divider()
    st.subheader("Hasil Ekstraksi Kata Kunci (RAKE)")

    kolom1, kolom2, kolom3 = st.columns(3)
    kolom1.metric("Total Token Kata Awal", len(teks_sumber.split()))
    kolom2.metric("Total Kandidat Frasa", len(kandidat_frasa))
    kolom3.metric("Total Kata Unik Non-Stopword", len(detail_kata_list))

    # Tampilkan Tabel Peringkat Top N dan Grafik Batang berdampingan
    col_tabel, col_grafik = st.columns([1.2, 1])

    with col_tabel:
        st.markdown(f"**Tabel Peringkat Top {len(df_top_frasa)} Frasa Kunci**")
        st.dataframe(df_top_frasa, use_container_width=True, hide_index=True)

    with col_grafik:
        st.markdown(f"**Visualisasi Skor Top {len(df_top_frasa)} Frasa Kunci**")
        df_chart = df_top_frasa[["Frasa Kunci", "Skor Frasa"]].set_index("Frasa Kunci")
        st.bar_chart(df_chart)

    # Kotak lipat untuk pembuktian perhitungan manual (sama seperti di Excel)
    with st.expander("Lihat Detail Perhitungan Kata (Freq, Degree, Skor)"):
        st.write(
            "Tabel ini menampilkan perhitungan **Frequency**, **Degree**, dan "
            "**Skor Kata (`Degree / Frequency`)** untuk setiap kata unik, sehingga "
            "dapat dicocokkan langsung dengan simulasi manual di Excel."
        )
        st.dataframe(df_detail_kata, use_container_width=True, hide_index=True)

    # Kotak lipat tambahan untuk melihat teks sumber dan kandidat frasa hasil pemotongan stopword
    with st.expander("Lihat Teks Sumber & Daftar Kandidat Frasa"):
        st.markdown("**Teks Sumber:**")
        st.text_area("Pratinjau Teks", value=teks_sumber, height=150, disabled=True, label_visibility="collapsed")
        st.markdown("**Daftar Kandidat Frasa (Hasil Pemecahan Stopwords & Tanda Baca):**")
        df_kandidat = pd.DataFrame({"No": range(1, len(kandidat_frasa) + 1), "Kandidat Frasa": kandidat_frasa})
        st.dataframe(df_kandidat, use_container_width=True, hide_index=True)


# ==============================================================================
# FUNGSI UTAMA: ANTARMUKA WEB STREAMLIT
# ==============================================================================
def main():
    st.set_page_config(
        page_title="Ekstraksi Kata Kunci RAKE - Tugas NLP",
        page_icon="🔍",
        layout="wide",
    )

    st.title("Ekstraksi Kata Kunci Otomatis Menggunakan Algoritma RAKE")
    st.caption(
        "Rapid Automatic Keyword Extraction (Implementasi Manual Tanpa Library Instan) — Tugas Akhir Mata Kuliah NLP"
    )

    # Pengaturan jumlah kata kunci teratas yang ingin ditampilkan
    with st.sidebar:
        st.header("Pengaturan Output")
        jumlah_top = st.radio(
            "Jumlah Peringkat Teratas:",
            options=[5, 10],
            index=1,
            help="Pilih jumlah frasa kunci terbaik yang ingin ditampilkan pada tabel dan grafik.",
        )

        st.markdown("---")
        st.markdown("**Rumus Algoritma RAKE:**")
        st.latex(r"\text{Skor Kata} = \frac{\text{Degree}}{\text{Frequency}}")
        st.latex(r"\text{Skor Frasa} = \sum \text{Skor Kata}")
        st.info(
            "Aplikasi memutus frasa setiap kali bertemu tanda baca atau kata dalam daftar stopwords Bahasa Indonesia."
        )

    # Dua tab pilihan input: Link YouTube dan Teks Manual / Upload File
    tab_youtube, tab_manual = st.tabs(["📺 Link YouTube", "📝 Teks Manual / Upload File"])

    # --------------------------------------------------------------------------
    # TAB 1: INPUT LINK YOUTUBE
    # --------------------------------------------------------------------------
    with tab_youtube:
        st.subheader("Ekstraksi Kata Kunci dari Transkrip Video YouTube")
        url_youtube = st.text_input(
            "Masukkan URL Video YouTube:",
            placeholder="Contoh: https://www.youtube.com/watch?v=xxxxxxxxxxx",
        )

        tombol_youtube = st.button("Ambil Transkrip & Proses RAKE", type="primary", key="btn_yt")

        if tombol_youtube:
            if not url_youtube.strip():
                st.warning("Silakan masukkan URL video YouTube terlebih dahulu.")
            else:
                with st.spinner("Sedang mengambil transkrip video dari YouTube..."):
                    teks_transkrip, pesan_error = ambil_transkrip_youtube(url_youtube)

                if pesan_error is not None:
                    st.warning(pesan_error)
                else:
                    st.success("Transkrip YouTube berhasil diambil!")
                    tampilkan_hasil_ekstraksi(teks_transkrip, jumlah_top)

    # --------------------------------------------------------------------------
    # TAB 2: INPUT TEKS MANUAL ATAU UPLOAD FILE .TXT (MODE OFFLINE)
    # --------------------------------------------------------------------------
    with tab_manual:
        st.subheader("Ekstraksi Kata Kunci dari Teks Manual atau File .txt")

        file_upload = st.file_uploader(
            "Upload file teks (.txt) (opsional):",
            type=["txt"],
            help="Jika file .txt diunggah, isi file akan digunakan untuk proses ekstraksi.",
        )

        teks_manual = st.text_area(
            "Atau tempelkan (paste) teks transkrip / artikel di sini:",
            height=200,
            placeholder=(
                "Contoh: Pengolahan bahasa alami dan ekstraksi kata kunci dengan bahasa python. "
                "Bahasa python sangat populer untuk pengolahan bahasa alami."
            ),
        )

        tombol_manual = st.button("Proses RAKE", type="primary", key="btn_manual")

        if tombol_manual:
            teks_untuk_diproses = ""

            if file_upload is not None:
                # Membaca isi file .txt yang diunggah dalam format UTF-8
                isi_bytes = file_upload.read()
                teks_untuk_diproses = isi_bytes.decode("utf-8", errors="ignore")
                st.info(f"Memproses teks dari file: **{file_upload.name}**")
            elif teks_manual.strip():
                teks_untuk_diproses = teks_manual

            tampilkan_hasil_ekstraksi(teks_untuk_diproses, jumlah_top)


if __name__ == "__main__":
    main()
