import json
import mysql.connector
from datetime import datetime
import paho.mqtt.client as mqtt
import numpy as np
import skfuzzy as fuzz

x_jarak = np.arange(0, 401, 1)

jarak_dekat = fuzz.trapmf(x_jarak, [0, 0, 20, 30])
jarak_sedang = fuzz.trimf(x_jarak, [22, 35, 50])
jarak_jauh = fuzz.trapmf(x_jarak, [40, 60, 400, 400])

def hitung_status_fuzzy(jarak_input):
    """ Fungsi untuk menentukan status dan keakuratan berdasarkan jarak """
    if jarak_input >= 400 or jarak_input <= 0 or jarak_input == 999:
        return "Kosong", 100.0
    
    derajat_dekat = fuzz.interp_membership(x_jarak, jarak_dekat, jarak_input)
    derajat_sedang = fuzz.interp_membership(x_jarak, jarak_sedang, jarak_input)
    derajat_jauh = fuzz.interp_membership(x_jarak, jarak_jauh, jarak_input)

    maks_derajat = max(derajat_dekat, derajat_sedang, derajat_jauh)
    
    if maks_derajat == derajat_dekat:
        status = "Terisi"
        keakuratan = derajat_dekat * 100
    elif maks_derajat == derajat_sedang:
        status = "Terisi"
        keakuratan = derajat_sedang * 100
    else:
        status = "Kosong"
        keakuratan = derajat_jauh * 100

    return status, round(keakuratan, 2)

# 1. KONEKSI KE DATABASE MYSQL
try:
    db = mysql.connector.connect(
        host="103.175.219.228",
        user="smartparking_db",       
        password="ABC123SmartParking",       
        database="db_smartparking_usm"
    )
    cursor = db.cursor()
    cursor.execute("SET time_zone = '+07:00'")
    print("=>> Berhasil terhubung ke Database MySQL!")
except Exception as e:
    print(f"❌ Gagal terhubung ke Database: {e}")
    exit()

# 2. CALLBACK SAAT TERHUBUNG KE MQTT BROKER
def on_connect(client, userdata, flags, reason_code, properties=None):
    if reason_code == 0:
        print("=>> Python BERHASIL konek ke Mosquitto Broker!")
        print("=>> Sekarang memantau topik 'usm/parkir'...")
        client.subscribe("usm/parkir")
    else:
        print(f"❌ Python gagal konek ke Broker, kode error: {reason_code}")

# 3. CALLBACK SAAT MENERIMA DATA DARI ESP32
def on_message(client, userdata, msg):
    waktu_terima_dt = datetime.now()

    payload_raw = msg.payload
    payload = payload_raw.decode("utf-8")

    bandwidth_bytes = len(payload_raw)

    print(f"\n[Data Masuk]: {payload} (Ukuran: {bandwidth_bytes} bytes)")
    
    try:
        data = json.loads(payload)
        id_slot = data['id_slot']
        lokasi = data['lokasi']
        jarak = int(data['jarak'])
        waktu_kirim_epoch = int(data['waktu_kirim'])

        if waktu_kirim_epoch < 9999999999:
            waktu_kirim_dt = datetime.fromtimestamp(waktu_kirim_epoch)
            latensi_ms = (waktu_terima_dt - waktu_kirim_dt).total_seconds() * 1000
        else:
            waktu_kirim_dt = datetime.fromtimestamp(waktu_kirim_epoch / 1000.0)
            latensi_ms = (waktu_terima_dt.timestamp() * 1000) - waktu_kirim_epoch

        if latensi_ms < 0:
            latensi_ms = 0.00
        else:
            latensi_ms = round(latensi_ms, 2)

        if latensi_ms > 0:
            throughput = round((bandwidth_bytes / (latensi_ms / 1000)), 2)
        else:
            throughput = 0.0

        waktu_kirim_str = waktu_kirim_dt.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        waktu_terima_str = waktu_terima_dt.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        waktu_rekam_str = waktu_terima_dt.strftime('%Y-%m-%d %H:%M:%S')
        tanggal_sekarang = waktu_terima_dt.strftime('%Y-%m-%d')

        status, keakuratan = hitung_status_fuzzy(jarak)

        cursor.execute(
            "SELECT status, status_menginap FROM slot WHERE id_slot = %s",
            (id_slot,)
        )
        result = cursor.fetchone()
        status_lama = result[0] if result else "Kosong"
        status_menginap_lama = result[1] if result else "Tidak"

        status_menginap = "Tidak"
        jam_batas_operasi = datetime.strptime("21:00:00", "%H:%M:%S").time()

        if status == "Terisi":
            if waktu_terima_dt.time() > jam_batas_operasi:
                # Jam sudah lewat batas operasi, tandai menginap
                status_menginap = "Ya"
                print("⚠️ Peringatan: Kendaraan terdeteksi Menginap (melewati pukul 21.00 WIB)!")
            elif status_menginap_lama == "Ya":
                # Pagi hari, tapi kendaraan masih di sana sejak semalam
                status_menginap = "Ya"
                print("⚠️ Peringatan: Kendaraan masih menginap dari hari sebelumnya!")
        # Jika status == "Kosong", status_menginap tetap "Tidak" (kendaraan sudah pergi)

        # 4. MEMASUKKAN DATA KE TABEL SLOT
        sql_slot = """INSERT INTO slot (id_slot, status, waktu_rekam, status_menginap, keakuratan, waktu_kirim, waktu_terima, lokasi) 
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s) ON DUPLICATE 
                    KEY UPDATE status = VALUES(status), 
                    waktu_rekam = VALUES(waktu_rekam), 
                    status_menginap = VALUES(status_menginap), 
                    keakuratan = VALUES(keakuratan), 
                    waktu_kirim = VALUES(waktu_kirim), 
                    waktu_terima = VALUES(waktu_terima), 
                    lokasi = VALUES(lokasi)"""
        
        val_slot = (id_slot, status, waktu_rekam_str, status_menginap, keakuratan, waktu_kirim_str, waktu_terima_str, lokasi)
        
        cursor.execute(sql_slot, val_slot)
        
        print(f"✅ Data Tabel Slot Diperbarui! Slot: {id_slot}, Status: {status}, Keakuratan: {keakuratan}%, "
              f"Status Menginap: {status_menginap}, Waktu Kirim: {waktu_kirim_str}, "
              f"Waktu Terima: {waktu_terima_str}, Lokasi: {lokasi}")

        # Logika untuk tabel log (histori parkir)
        # Kondisi A: Kendaraan Baru Masuk (dulu kosong, sekarang terisi)
        if status_lama == "Kosong" and status == "Terisi":
            sql_log = """INSERT INTO log (id_slot, waktu_masuk, waktu_keluar, tanggal, status_menginap, keakuratan, lokasi) 
                         VALUES (%s, %s, NULL, %s, %s, %s, %s)"""
            val_log = (id_slot, waktu_rekam_str, tanggal_sekarang, status_menginap, keakuratan, lokasi)
            cursor.execute(sql_log, val_log)
            print(f"📥 Log Masuk: Slot {id_slot} tercatat masuk pada {waktu_rekam_str} di lokasi {lokasi}. Log baru dibuat untuk {id_slot}.")
        
        # Kondisi B: Kendaraan Keluar (dulu terisi, sekarang kosong)
        elif status_lama == "Terisi" and status == "Kosong":
            sql_log_update = """UPDATE log SET waktu_keluar = %s 
                                WHERE id_slot = %s AND waktu_keluar IS NULL 
                                ORDER BY id_log DESC LIMIT 1"""
            val_log_update = (waktu_rekam_str, id_slot)
            cursor.execute(sql_log_update, val_log_update)
            print(f"📤 Log Keluar: Slot {id_slot} tercatat keluar pada {waktu_rekam_str} di lokasi {lokasi}. Log diperbarui untuk {id_slot}.")

        # Memasukkan data ke tabel performa (+ throughput)
        sql_performa = """INSERT INTO performa (id_slot, waktu_kirim, waktu_terima, latensi, bandwidth, throughput) 
                          VALUES (%s, %s, %s, %s, %s, %s)"""
        val_performa = (id_slot, waktu_kirim_str, waktu_terima_str, latensi_ms, bandwidth_bytes, throughput)
        cursor.execute(sql_performa, val_performa)

        print(f"📊 Data Performa Diperbarui! Slot: {id_slot}, Latensi: {latensi_ms} ms | "
              f"Bandwidth: {bandwidth_bytes} bytes | Throughput: {throughput} bytes/s")
        print(f"✅ Sinkronisasi Selesai untuk Slot: {id_slot}")

        db.commit()

    except json.JSONDecodeError:
        print("❌ Gagal memparsing JSON dari MQTT.")
    except Exception as e:
        print(f"❌ Gagal memproses data: {e}")

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

client.on_connect = on_connect
client.on_message = on_message

# Hubungkan ke broker
broker_ip = "103.175.219.228"
client.connect(broker_ip, 1883, 60)

# Menjaga script tetap berjalan terus-menerus
client.loop_forever()