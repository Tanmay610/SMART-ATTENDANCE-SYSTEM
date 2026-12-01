
import os
from pymongo import MongoClient
import pandas as pd
from app_paths import data_path

class database:
    def __init__(self):
        self.client=MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=2000)
        self.db=self.client.students

    def update(self,name,lecture):
        try:
            if(str(lecture)=='1'):
                self.db.Hindi.update_one({"Name":name},{"$inc":{"Attendance":1}})
            else:
                self.db.English.update_one({"Name":name},{"$inc":{"Attendance":1}})
        except Exception as exc:
            print(f"MongoDB offline; could not update attendance: {exc}")

    def export_csv(self,lecture):
        df=pd.DataFrame(columns=["Roll Number","Name","Attendance"])

        if(str(lecture)=='1'):
            Temp_name="Hindi"
            path=data_path("Hindi_attendance")
        else:
            Temp_name="English"
            path=data_path("English_attendance")

        try:
            records=self.db[Temp_name].find()
            rows = []
            for i in records:
                rows.append({
                    "Roll Number": i.get("Roll_number", ""),
                    "Name": i.get("Name", ""),
                    "Attendance": i.get("Attendance", 0)
                })
            if rows:
                df = pd.DataFrame(rows)
        except Exception as exc:
            print(f"MongoDB offline; skipped CSV export: {exc}")
            return

        os.makedirs(path, exist_ok=True)
        CSV_Name=os.path.join(path, Temp_name+"_Attendance.csv")
        df.to_csv(CSV_Name,index=True)
   
