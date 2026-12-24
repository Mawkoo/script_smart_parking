from flask import Flask, jsonify
from flask_cors import CORS
import mysql.connector

app = Flask(__name__)
CORS(app)

def get_db():
    return mysql.connector.connect(
        host="103.175.219.228",
        user="smartparking_db",
        password="ABC123SmartParking",
        database="db_smartparking_usm"
    )

@app.route('/api/slot', methods=['GET'])
def get_all_slot():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM slot")
    result = cursor.fetchall()
    cursor.close()
    db.close()
    return jsonify(result)

@app.route('/api/slot/<id_slot>', methods=['GET'])
def get_slot(id_slot):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM slot WHERE id_slot = %s", (id_slot,))
    result = cursor.fetchone()
    cursor.close()
    db.close()
    return jsonify(result)

@app.route('/api/log', methods=['GET'])
def get_log():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM log ORDER BY id_log DESC LIMIT 50")
    result = cursor.fetchall()
    cursor.close()
    db.close()
    return jsonify(result)

@app.route('/api/performa', methods=['GET'])
def get_performa():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM performa ORDER BY id_performa DESC LIMIT 50")
    result = cursor.fetchall()
    cursor.close()
    db.close()
    return jsonify(result)

@app.route('/api/rerata', methods=['GET'])
def get_rerata():
    try:
        db = get_db()
        cursor = db.cursor()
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
            return jsonify({
                "status": "success",
                "statistik_data": {
                    "total_data_db": total_data,
                    "data_anomali_dibuang": jumlah_anomali,
                    "data_valid_dipakai": result[3]
                },
                "rerata_performa": {
                    "latensi_ms": round(float(result[0]), 2),
                    "bandwidth_bytes": round(float(result[1]), 2),
                    "throughput_bytes_per_sec": round(float(result[2]), 2)
                }
            }), 200
        else:
            return jsonify({"status": "error", "message": "Tidak ada data performa valid yang tersedia"}), 404

    except Exception as e:
        print(f"❌ Terjadi kesalahan pada API /api/rerata: {e}")
        return jsonify({"status": "error", "message": "Terjadi kesalahan pada server database"}), 500

    finally:
        if 'cursor' in locals() and cursor is not None:
            cursor.close()
        if 'db' in locals() and db is not None:
            db.close()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)