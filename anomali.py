import mysql.connector

db = mysql.connector.connect(
    host="103.175.219.228",
    user="smartparking_db",
    password="ABC123SmartParking",
    database="db_smartparking_usm"
)
cursor = db.cursor()

sql = """
    SELECT id_performa, id_slot, waktu_kirim, waktu_terima, latensi
    FROM performa
    WHERE CAST(latensi AS DECIMAL(20,2)) > 60000
    ORDER BY CAST(latensi AS DECIMAL(20,2)) DESC
"""
cursor.execute(sql)
hasil = cursor.fetchall()

print(f"Ditemukan {len(hasil)} baris dengan latensi tidak wajar (>60.000 ms):")
print("-" * 80)
for baris in hasil:
    print(baris)

cursor.close()
db.close()