import mysql.connector
import threading
import time

def scheduler_loop():
    while True:
        hitung_rerata_performa()
        hitung_rerata_performa_filtered()
        hitung_rerata_per_slot()
        hitung_statistik_keakuratan()
        cek_slot_tidak_responsif(batas_detik=30)
        cek_packet_loss_per_slot(interval_normal_detik=10)
        cek_gap_downtime_per_slot(interval_normal_detik=10, toleransi_detik=20, gap_signifikan_menit=5)
        time.sleep(60) 

def hitung_rerata_performa():
    try:
        db = mysql.connector.connect(
            host="103.175.219.228",
            user="smartparking_db",
            password="ABC123SmartParking",
            database="db_smartparking_usm"
        )
        cursor = db.cursor()
        print("=>> Berhasil terhubung ke Database MySQL untuk hitung rerata performa!")

        sql = "SELECT AVG(latensi), AVG(bandwidth), AVG(throughput) FROM performa"
        cursor.execute(sql)
        result = cursor.fetchone()

        if result and result[0] is not None:
            rerata_latensi = round(float(result[0]), 2)
            rerata_bandwidth = round(float(result[1]), 2) 
            rerata_throughput = round(float(result[2]), 2)

            print("\n LAPORAN RATA-RATA PERFORMA MQTT ")
            print(f"Rerata Latensi    : {rerata_latensi} ms")
            print(f"Rerata Bandwidth  : {rerata_bandwidth} bytes")
            print(f"Rerata Throughput : {rerata_throughput} bytes/s")
        else:
            print("Tidak ada data performa yang tersedia untuk dihitung.")

    except mysql.connector.Error as e:
        print(f"❌ Gagal menghitung rerata performa: {e}")
    except Exception as e:
        print(f"❌ Terjadi kesalahan: {e}")
    finally:
        if 'db' in locals() and db.is_connected():
            cursor.close()
            db.close()
            print("Koneksi ke Database MySQL ditutup.")


def hitung_rerata_performa_filtered():
    """
    Sama seperti hitung_rerata_performa(), tapi mengecualikan baris anomali:
    - latensi > 60.000 ms (akibat ESP32 belum sinkron NTP, waktu_kirim jadi 1970)
    Juga menampilkan jumlah total data, data valid, dan data anomali yang dibuang.
    """
    try:
        db = mysql.connector.connect(
            host="103.175.219.228",
            user="smartparking_db",
            password="ABC123SmartParking",
            database="db_smartparking_usm"
        )
        cursor = db.cursor()
        print("=>> Berhasil terhubung ke Database MySQL untuk hitung rerata performa (filtered)!")

        cursor.execute("SELECT COUNT(*) FROM performa")
        total_data = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM performa WHERE latensi > 60000")
        jumlah_anomali = cursor.fetchone()[0]

        sql_filtered = """
            SELECT AVG(latensi), AVG(bandwidth), AVG(throughput), COUNT(*)
            FROM performa
            WHERE latensi <= 60000
        """
        cursor.execute(sql_filtered)
        result = cursor.fetchone()

        if result and result[0] is not None:
            rerata_latensi = round(float(result[0]), 2)
            rerata_bandwidth = round(float(result[1]), 2)
            rerata_throughput = round(float(result[2]), 2)
            jumlah_data_valid = result[3]

            print("\n LAPORAN RATA-RATA PERFORMA MQTT (SETELAH FILTER ANOMALI) ")
            print(f"Total Data di DB     : {total_data}")
            print(f"Data Anomali Dibuang : {jumlah_anomali}")
            print(f"Data Valid Dipakai   : {jumlah_data_valid}")
            print(f"Rerata Latensi       : {rerata_latensi} ms")
            print(f"Rerata Bandwidth     : {rerata_bandwidth} bytes")
            print(f"Rerata Throughput    : {rerata_throughput} bytes/s")
        else:
            print("Tidak ada data performa valid yang tersedia untuk dihitung.")

    except mysql.connector.Error as e:
        print(f"❌ Gagal menghitung rerata performa (filtered): {e}")
    except Exception as e:
        print(f"❌ Terjadi kesalahan: {e}")
    finally:
        if 'db' in locals() and db.is_connected():
            cursor.close()
            db.close()
            print("Koneksi ke Database MySQL (filtered) ditutup.")


def hitung_rerata_per_slot():
    """
    Menghitung rerata latensi, bandwidth, throughput per id_slot (Slot_A1, Slot_A2, Slot_A3, dst).
    Anomali (latensi > 60000 ms) dikecualikan, sama seperti hitung_rerata_performa_filtered().
    """
    try:
        db = mysql.connector.connect(
            host="103.175.219.228",
            user="smartparking_db",
            password="ABC123SmartParking",
            database="db_smartparking_usm"
        )
        cursor = db.cursor()
        print("=>> Berhasil terhubung ke Database MySQL untuk hitung rerata per slot!")

        sql = """
            SELECT 
                id_slot,
                COUNT(*) AS jumlah_data,
                AVG(latensi) AS rerata_latensi,
                AVG(bandwidth) AS rerata_bandwidth,
                AVG(throughput) AS rerata_throughput
            FROM performa
            WHERE latensi <= 60000
            GROUP BY id_slot
            ORDER BY id_slot
        """
        cursor.execute(sql)
        rows = cursor.fetchall()

        if rows:
            print("\n LAPORAN RATA-RATA PERFORMA PER SLOT (SETELAH FILTER ANOMALI) ")
            for id_slot, jumlah_data, rerata_latensi, rerata_bandwidth, rerata_throughput in rows:
                print(f"\n--- {id_slot} ---")
                print(f"Jumlah Data       : {jumlah_data}")
                print(f"Rerata Latensi    : {round(float(rerata_latensi), 2)} ms")
                print(f"Rerata Bandwidth  : {round(float(rerata_bandwidth), 2)} bytes")
                print(f"Rerata Throughput : {round(float(rerata_throughput), 2)} bytes/s")
        else:
            print("Tidak ada data performa yang tersedia untuk dihitung per slot.")

    except mysql.connector.Error as e:
        print(f"❌ Gagal menghitung rerata per slot: {e}")
    except Exception as e:
        print(f"❌ Terjadi kesalahan: {e}")
    finally:
        if 'db' in locals() and db.is_connected():
            cursor.close()
            db.close()
            print("Koneksi ke Database MySQL (per slot) ditutup.")


def cek_slot_tidak_responsif(batas_detik=30):
    """
    Mengecek slot yang seharusnya mengirim data tiap 10 detik, tapi sudah tidak
    mengirim data selama lebih dari `batas_detik` detik (default 30 detik = 3x interval normal).
    Membandingkan waktu_terima terakhir tiap slot dengan waktu sekarang (NOW() di MySQL).
    """
    try:
        db = mysql.connector.connect(
            host="103.175.219.228",
            user="smartparking_db",
            password="ABC123SmartParking",
            database="db_smartparking_usm"
        )
        cursor = db.cursor()
        cursor.execute("SET time_zone = '+07:00'")
        print("=>> Berhasil terhubung ke Database MySQL untuk cek slot tidak responsif!")

        sql = """
            SELECT 
                id_slot,
                MAX(waktu_terima) AS waktu_terakhir,
                TIMESTAMPDIFF(SECOND, MAX(waktu_terima), NOW()) AS detik_sejak_terakhir
            FROM performa
            GROUP BY id_slot
            ORDER BY id_slot
        """
        cursor.execute(sql)
        rows = cursor.fetchall()

        if rows:
            print(f"\n LAPORAN STATUS KONEKSI SLOT (ambang batas: {batas_detik} detik) ")
            ada_yang_bermasalah = False
            for id_slot, waktu_terakhir, detik_sejak_terakhir in rows:
                if detik_sejak_terakhir is None:
                    continue
                if detik_sejak_terakhir > batas_detik:
                    ada_yang_bermasalah = True
                    print(f"⚠️  {id_slot} TIDAK RESPONSIF! Data terakhir: {waktu_terakhir} "
                          f"({detik_sejak_terakhir} detik lalu)")
                else:
                    print(f"✅ {id_slot} normal. Data terakhir: {waktu_terakhir} "
                          f"({detik_sejak_terakhir} detik lalu)")

            if not ada_yang_bermasalah:
                print("Semua slot mengirim data secara normal.")
        else:
            print("Tidak ada data performa yang tersedia untuk dicek.")

    except mysql.connector.Error as e:
        print(f"❌ Gagal mengecek slot tidak responsif: {e}")
    except Exception as e:
        print(f"❌ Terjadi kesalahan: {e}")
    finally:
        if 'db' in locals() and db.is_connected():
            cursor.close()
            db.close()
            print("Koneksi ke Database MySQL (cek slot) ditutup.")


def cek_packet_loss_per_slot(interval_normal_detik=10):
    """
    Menghitung estimasi packet loss per slot dengan cara:
    1. Ambil waktu_terima paling awal dan paling akhir per slot -> dapat durasi total.
    2. Hitung berapa data yang SEHARUSNYA masuk dalam durasi itu (durasi / interval_normal_detik).
    3. Bandingkan dengan jumlah data yang BENAR-BENAR masuk (actual).
    4. Selisihnya adalah estimasi paket yang hilang (packet loss), beserta persentasenya.

    Catatan: ini estimasi berbasis rentang waktu keseluruhan, bukan pengecekan gap satu-satu.
    Asumsi: device mengirim data tiap `interval_normal_detik` detik sekali secara konsisten.
    """
    try:
        db = mysql.connector.connect(
            host="103.175.219.228",
            user="smartparking_db",
            password="ABC123SmartParking",
            database="db_smartparking_usm"
        )
        cursor = db.cursor()
        cursor.execute("SET time_zone = '+07:00'")
        print("=>> Berhasil terhubung ke Database MySQL untuk cek packet loss!")

        sql = """
            SELECT 
                id_slot,
                MIN(waktu_terima) AS waktu_awal,
                MAX(waktu_terima) AS waktu_akhir,
                TIMESTAMPDIFF(SECOND, MIN(waktu_terima), MAX(waktu_terima)) AS durasi_detik,
                COUNT(*) AS jumlah_data_aktual
            FROM performa
            GROUP BY id_slot
            ORDER BY id_slot
        """
        cursor.execute(sql)
        rows = cursor.fetchall()

        if rows:
            print(f"\n LAPORAN ESTIMASI PACKET LOSS PER SLOT (interval normal: {interval_normal_detik} detik) ")
            for id_slot, waktu_awal, waktu_akhir, durasi_detik, jumlah_aktual in rows:
                if durasi_detik is None or durasi_detik <= 0:
                    print(f"\n--- {id_slot} ---")
                    print("Durasi data tidak cukup untuk dihitung (hanya 1 data atau kurang).")
                    continue

                jumlah_seharusnya = (durasi_detik // interval_normal_detik) + 1
                packet_loss = jumlah_seharusnya - jumlah_aktual
                if packet_loss < 0:
                    packet_loss = 0  

                persentase_loss = round((packet_loss / jumlah_seharusnya) * 100, 2) if jumlah_seharusnya > 0 else 0

                print(f"\n--- {id_slot} ---")
                print(f"Waktu Awal           : {waktu_awal}")
                print(f"Waktu Akhir          : {waktu_akhir}")
                print(f"Durasi               : {durasi_detik} detik (~{round(durasi_detik/3600, 2)} jam)")
                print(f"Data Seharusnya      : {jumlah_seharusnya}")
                print(f"Data Aktual          : {jumlah_aktual}")
                print(f"Estimasi Packet Loss : {packet_loss} ({persentase_loss}%)")
        else:
            print("Tidak ada data performa yang tersedia untuk dicek packet loss.")

    except mysql.connector.Error as e:
        print(f"❌ Gagal menghitung packet loss: {e}")
    except Exception as e:
        print(f"❌ Terjadi kesalahan: {e}")
    finally:
        if 'db' in locals() and db.is_connected():
            cursor.close()
            db.close()
            print("Koneksi ke Database MySQL (packet loss) ditutup.")


def cek_gap_downtime_per_slot(interval_normal_detik=10, toleransi_detik=20, gap_signifikan_menit=5):
    """
    Mendeteksi gap (jeda) antar data yang masuk berurutan per slot, menggunakan LAG()
    untuk membandingkan tiap baris dengan baris sebelumnya (per id_slot).

    Berbeda dari cek_packet_loss_per_slot() yang menghitung estimasi global,
    fungsi ini mendeteksi gap SATU PER SATU sehingga bisa menunjukkan persis
    kapan dan berapa lama tiap gap terjadi.

    Catatan penting: gap di sini BISA disebabkan oleh:
    1. Device (ESP32) mati / disconnect WiFi -> data memang tidak terkirim ke broker.
    2. Script Python (subscriber) mati / restart -> data terkirim ke broker tapi
       tidak ada yang menampung & menyimpan ke DB.
    Kedua penyebab ini TIDAK BISA dibedakan hanya dari data di tabel performa.
    Karena itu fungsi ini melaporkan sebagai "gap/downtime", bukan diklaim sebagai
    packet loss jaringan murni. Cocokkan waktu gap dengan log restart Python kamu
    untuk memastikan penyebabnya.

    Parameter:
    - interval_normal_detik : interval pengiriman normal (default 10 detik)
    - toleransi_detik       : gap di bawah ini dianggap normal/jitter biasa (default 20 detik)
    - gap_signifikan_menit  : gap di atas ini dicatat sebagai daftar downtime terpisah (default 5 menit)
    """
    try:
        db = mysql.connector.connect(
            host="103.175.219.228",
            user="smartparking_db",
            password="ABC123SmartParking",
            database="db_smartparking_usm"
        )
        cursor = db.cursor()
        cursor.execute("SET time_zone = '+07:00'")
        print("=>> Berhasil terhubung ke Database MySQL untuk cek gap/downtime!")

        sql = """
            SELECT 
                id_slot,
                waktu_terima,
                TIMESTAMPDIFF(SECOND, 
                    LAG(waktu_terima) OVER (PARTITION BY id_slot ORDER BY waktu_terima), 
                    waktu_terima
                ) AS selisih_detik
            FROM performa
            ORDER BY id_slot, waktu_terima
        """
        cursor.execute(sql)
        rows = cursor.fetchall()

        if not rows:
            print("Tidak ada data performa yang tersedia untuk dicek gap.")
            return

        data_per_slot = {}
        for id_slot, waktu_terima, selisih_detik in rows:
            data_per_slot.setdefault(id_slot, []).append((waktu_terima, selisih_detik))

        print(f"\n LAPORAN GAP/DOWNTIME PER SLOT (toleransi normal: {toleransi_detik} detik) ")

        for id_slot in sorted(data_per_slot.keys()):
            entries = data_per_slot[id_slot]

            total_gap_count = 0        
            total_waktu_hilang = 0    
            daftar_downtime_signifikan = []

            for waktu_terima, selisih_detik in entries:
                if selisih_detik is None:
                    continue  
                if selisih_detik > toleransi_detik:
                    total_gap_count += 1
                    total_waktu_hilang += (selisih_detik - interval_normal_detik)
                    if selisih_detik >= gap_signifikan_menit * 60:
                        daftar_downtime_signifikan.append((waktu_terima, selisih_detik))

            jumlah_data = len(entries)
            print(f"\n--- {id_slot} ---")
            print(f"Jumlah Data Tercatat      : {jumlah_data}")
            print(f"Jumlah Gap (>{toleransi_detik} detik)   : {total_gap_count}")
            print(f"Estimasi Total Waktu Hilang Akibat Gap : {total_waktu_hilang} detik (~{round(total_waktu_hilang/60, 1)} menit)")

            if daftar_downtime_signifikan:
                print(f"Downtime Signifikan (>= {gap_signifikan_menit} menit): {len(daftar_downtime_signifikan)} kejadian")
                for waktu_terima, selisih_detik in daftar_downtime_signifikan:
                    durasi_menit = round(selisih_detik / 60, 1)
                    waktu_mulai_gap = waktu_terima - __import__('datetime').timedelta(seconds=selisih_detik)
                    print(f"  ⚠️  Gap {durasi_menit} menit, dari {waktu_mulai_gap} sampai {waktu_terima}")
            else:
                print(f"Tidak ada downtime signifikan (>= {gap_signifikan_menit} menit) yang tercatat.")

    except mysql.connector.Error as e:
        print(f"❌ Gagal menghitung gap/downtime: {e}")
    except Exception as e:
        print(f"❌ Terjadi kesalahan: {e}")
    finally:
        if 'db' in locals() and db.is_connected():
            cursor.close()
            db.close()
            print("Koneksi ke Database MySQL (gap/downtime) ditutup.")

def hitung_statistik_keakuratan():
    """
    Menghitung statistik keakuratan (confidence level) hasil klasifikasi fuzzy
    dari tabel log: nilai terendah, tertinggi, rata-rata, dan distribusi per slot.

    Catatan: kolom `keakuratan` di-CAST ke DECIMAL agar MIN/MAX/AVG dihitung
    secara numerik, bukan dibandingkan sebagai string (yang menyebabkan hasil
    MIN/MAX salah urut jika kolom tersimpan sebagai VARCHAR).
    """
    try:
        db = mysql.connector.connect(
            host="103.175.219.228",
            user="smartparking_db",
            password="ABC123SmartParking",
            database="db_smartparking_usm"
        )
        cursor = db.cursor()
        print("=>> Berhasil terhubung ke Database MySQL untuk hitung statistik keakuratan!")

        sql = """
            SELECT 
                MIN(CAST(keakuratan AS DECIMAL(5,2))) AS keakuratan_min,
                MAX(CAST(keakuratan AS DECIMAL(5,2))) AS keakuratan_max,
                AVG(CAST(keakuratan AS DECIMAL(5,2))) AS keakuratan_avg,
                COUNT(*) AS total_data
            FROM log
        """
        cursor.execute(sql)
        result = cursor.fetchone()

        if result and result[0] is not None:
            print("\n LAPORAN STATISTIK KEAKURATAN FUZZY (TABEL LOG) ")
            print(f"Keakuratan Minimum  : {result[0]}%")
            print(f"Keakuratan Maksimum : {result[1]}%")
            print(f"Keakuratan Rata-rata: {round(float(result[2]), 2)}%")
            print(f"Total Data Dihitung : {result[3]}")
        else:
            print("Tidak ada data pada tabel log untuk dihitung.")
            return

        sql_per_slot = """
            SELECT 
                id_slot,
                MIN(CAST(keakuratan AS DECIMAL(5,2))) AS min_k,
                MAX(CAST(keakuratan AS DECIMAL(5,2))) AS max_k,
                AVG(CAST(keakuratan AS DECIMAL(5,2))) AS avg_k,
                COUNT(*) AS jumlah
            FROM log
            GROUP BY id_slot
            ORDER BY id_slot
        """
        cursor.execute(sql_per_slot)
        rows = cursor.fetchall()
        print("\n DISTRIBUSI KEAKURATAN PER SLOT ")
        for id_slot, min_k, max_k, avg_k, jumlah in rows:
            print(f"{id_slot}: min={min_k}%, max={max_k}%, avg={round(float(avg_k), 2)}%, jumlah_data={jumlah}")

        sql_rendah = """
            SELECT id_slot, COUNT(*) AS jumlah_rendah
            FROM log
            WHERE CAST(keakuratan AS DECIMAL(5,2)) < 50
            GROUP BY id_slot
            ORDER BY jumlah_rendah DESC
        """
        cursor.execute(sql_rendah)
        rows_rendah = cursor.fetchall()
        print("\n JUMLAH DATA DENGAN KEAKURATAN RENDAH (<50%) PER SLOT ")
        if rows_rendah:
            for id_slot, jumlah_rendah in rows_rendah:
                print(f"{id_slot}: {jumlah_rendah} data")
        else:
            print("Tidak ada data dengan keakuratan di bawah 50%.")

    except mysql.connector.Error as e:
        print(f"❌ Gagal menghitung statistik keakuratan: {e}")
    except Exception as e:
        print(f"❌ Terjadi kesalahan: {e}")
    finally:
        if 'db' in locals() and db.is_connected():
            cursor.close()
            db.close()
            print("Koneksi ke Database MySQL (keakuratan) ditutup.")

if __name__ == "__main__":
    thread = threading.Thread(target=scheduler_loop, daemon=True)
    thread.start()

    print("Scheduler sudah dijalankan di background...")

    while True:
        time.sleep(1)