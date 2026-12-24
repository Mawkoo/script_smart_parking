import numpy as np
import matplotlib.pyplot as plt

try:
    import skfuzzy as fuzz
    HAS_SKFUZZY = True
except ImportError:
    HAS_SKFUZZY = False

import mysql.connector

DB_CONFIG = {
    "host": "103.175.219.228",
    "user": "smartparking_db",
    "password": "ABC123SmartParking",
    "database": "db_smartparking_usm",
}

x_jarak = np.arange(0, 401, 1)

if HAS_SKFUZZY:
    jarak_dekat = fuzz.trapmf(x_jarak, [0, 0, 20, 30])
    jarak_sedang = fuzz.trimf(x_jarak, [22, 35, 50])
    jarak_jauh = fuzz.trapmf(x_jarak, [40, 60, 400, 400])
else:
    def trapmf(x, abcd):
        a, b, c, d = abcd
        y = np.zeros_like(x, dtype=float)
        if a != b:
            idx = (x > a) & (x < b)
            y[idx] = (x[idx] - a) / (b - a)
        if c != d:
            idx = (x > c) & (x < d)
            y[idx] = (d - x[idx]) / (d - c)
        y[(x >= b) & (x <= c)] = 1.0
        return y

    def trimf(x, abc):
        a, b, c = abc
        y = np.zeros_like(x, dtype=float)
        if a != b:
            idx = (x > a) & (x < b)
            y[idx] = (x[idx] - a) / (b - a)
        if b != c:
            idx = (x > b) & (x < c)
            y[idx] = (c - x[idx]) / (c - b)
        y[x == b] = 1.0
        return y

    jarak_dekat = trapmf(x_jarak, [0, 0, 20, 30])
    jarak_sedang = trimf(x_jarak, [22, 35, 50])
    jarak_jauh = trapmf(x_jarak, [40, 60, 400, 400])

def ambil_data_keakuratan():
    """
    Mengambil seluruh nilai keakuratan (confidence level fuzzy) per slot
    dari tabel log. Mengembalikan dict: {id_slot: [list nilai keakuratan]}
    """
    data_per_slot = {}
    try:
        db = mysql.connector.connect(**DB_CONFIG)
        cursor = db.cursor()
        cursor.execute("""
            SELECT id_slot, CAST(keakuratan AS DECIMAL(5,2)) AS keakuratan
            FROM log
            WHERE keakuratan IS NOT NULL
            ORDER BY id_slot
        """)
        rows = cursor.fetchall()
        for id_slot, keakuratan in rows:
            data_per_slot.setdefault(id_slot, []).append(float(keakuratan))
        cursor.close()
        db.close()
        print(f"=>> Berhasil mengambil {len(rows)} baris data keakuratan dari {len(data_per_slot)} slot.")
    except mysql.connector.Error as e:
        print(f"Gagal mengambil data dari database: {e}")
        print("Lanjut membuat grafik fuzzy murni tanpa overlay data.")
    return data_per_slot

def plot_fungsi_keanggotaan_murni():
    fig, ax = plt.subplots(figsize=(10, 5.5))

    ax.plot(x_jarak, jarak_dekat, label="Dekat (Terisi)", color="#C65D5B", linewidth=2.2)
    ax.plot(x_jarak, jarak_sedang, label="Sedang (Terisi)", color="#F59E0B", linewidth=2.2)
    ax.plot(x_jarak, jarak_jauh, label="Jauh (Kosong)", color="#5BB08C", linewidth=2.2)

    ax.axvline(x=25, color="gray", linestyle="--", linewidth=1, alpha=0.7)
    ax.text(26, 0.55, "Contoh titik\ntumpang tindih\n(25 cm)", fontsize=8.5, color="gray")

    ax.set_xlim(0, 100) 
    ax.set_ylim(0, 1.08)
    ax.set_xlabel("Jarak Objek (cm)", fontsize=11)
    ax.set_ylabel("Derajat Keanggotaan (μ)", fontsize=11)
    ax.set_title("Fungsi Keanggotaan Fuzzy untuk Klasifikasi Status Slot Parkir", fontsize=12, fontweight="bold")
    ax.legend(loc="upper right", fontsize=9.5, framealpha=0.95)
    ax.grid(True, alpha=0.25)

    plt.tight_layout()
    plt.savefig("fuzzy_membership_function.png", dpi=200)
    print("Tersimpan: fuzzy_membership_function.png")
    plt.close(fig)

def plot_fuzzy_dengan_data(data_per_slot):
    if not data_per_slot:
        print("Tidak ada data keakuratan untuk diplot. Membuat grafik fuzzy murni saja.")
        return

    n_slot = len(data_per_slot)
    fig, axes = plt.subplots(1, n_slot, figsize=(5.2 * n_slot, 5), sharey=False)
    if n_slot == 1:
        axes = [axes]

    warna_slot = {"Slot_A1": "#4A8594", "Slot_A2": "#C65D5B", "Slot_A3": "#5BB08C"}

    for ax, (id_slot, nilai_list) in zip(axes, sorted(data_per_slot.items())):
        warna = warna_slot.get(id_slot, "#888888")

        # Histogram keakuratan (sumbu kiri)
        ax.hist(nilai_list, bins=15, range=(0, 100), color=warna, alpha=0.55,
                edgecolor="white", label=f"Distribusi keakuratan\n(n={len(nilai_list)})")
        ax.set_xlabel("Keakuratan / Confidence Level (%)", fontsize=10)
        ax.set_ylabel("Jumlah Data (log)", fontsize=10)
        ax.set_title(f"{id_slot}", fontsize=11, fontweight="bold")
        ax.set_xlim(0, 105)
        ax.grid(True, alpha=0.25)

        # Garis rata-rata
        rerata = np.mean(nilai_list)
        ax.axvline(rerata, color="black", linestyle="--", linewidth=1.3)
        ax.text(rerata + 2, ax.get_ylim()[1] * 0.9, f"rata-rata\n{rerata:.2f}%",
                fontsize=8.5, color="black")

        ax.legend(loc="upper left", fontsize=8)

    fig.suptitle("Distribusi Keakuratan (Confidence Level) Klasifikasi Fuzzy per Slot",
                 fontsize=13, fontweight="bold", y=1.02)
    plt.tight_layout()
    plt.savefig("fuzzy_membership_with_data.png", dpi=200, bbox_inches="tight")
    print("Tersimpan: fuzzy_membership_with_data.png")
    plt.close(fig)

if __name__ == "__main__":
    print("=== Membuat grafik fungsi keanggotaan fuzzy murni ===")
    plot_fungsi_keanggotaan_murni()

    print("\n=== Mengambil data keakuratan dari database ===")
    data_keakuratan = ambil_data_keakuratan()

    print("\n=== Membuat grafik distribusi keakuratan per slot ===")
    plot_fuzzy_dengan_data(data_keakuratan)

    print("\nSelesai. Cek file PNG di folder ini untuk dimasukkan ke proceeding.")