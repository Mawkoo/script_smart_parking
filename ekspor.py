import pandas as pd
from sqlalchemy import create_engine

user = "smartparking_db"
password = "ABC123SmartParking"
host = "103.175.219.228"
database = "db_smartparking_usm"

engine = create_engine(f"mysql+mysqlconnector://{user}:{password}@{host}/{database}")

df = pd.read_sql("SELECT * FROM slot", engine)

df.to_csv('tabel_slot.csv', index=False)
df.to_excel('tabel_slot.xlsx', index=False)

print("✅ Data dari server berhasil diekspor ke CSV dan Excel tanpa peringatan!")
