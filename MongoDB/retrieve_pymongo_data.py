import os
from pymongo import MongoClient
import pandas as pd
from app_paths import data_path
from MongoDB.config import MONGO_SERVER_SELECTION_TIMEOUT_MS, get_mongodb_uri


class database:
    def __init__(self, uri=None):
        self.uri = uri or get_mongodb_uri()
        self.client = MongoClient(
            self.uri,
            serverSelectionTimeoutMS=MONGO_SERVER_SELECTION_TIMEOUT_MS,
        )
        self.db = self.client.students

    @staticmethod
    def _subject_meta(lecture):
        if str(lecture) == "1":
            return "Hindi", data_path("Hindi_attendance"), "Hindi_Attendance.csv"
        return "English", data_path("English_attendance"), "English_Attendance.csv"

    def _is_connected(self):
        try:
            self.client.admin.command("ping")
            return True
        except Exception:
            return False

    def update(self, name, lecture, roll_no=None):
        """Increment attendance for the matching student in MongoDB (or CSV fallback if offline)."""
        subject, folder, filename = self._subject_meta(lecture)
        if self._is_connected():
            col = self.db[subject]
            query = None
            if roll_no is not None and str(roll_no).strip():
                query = {"Roll_number": str(roll_no).strip(), "Name": name}
                if col.find_one(query) is None:
                    query = None
            if query is None:
                query = {"Name": name}

            res = col.update_one(query, {"$inc": {"Attendance": 1}})
            if res.matched_count == 0:
                col.insert_one({
                    "Name": name,
                    "Roll_number": str(roll_no or "").strip(),
                    "Attendance": 1,
                })
            self.export_csv(lecture)
            return True

        # Offline fallback: update the local subject CSV directly
        os.makedirs(folder, exist_ok=True)
        csv_path = os.path.join(folder, filename)
        if os.path.exists(csv_path):
            df = pd.read_csv(csv_path)
            if "Unnamed: 0" in df.columns:
                df = df.drop(columns=["Unnamed: 0"])
        else:
            df = pd.DataFrame(columns=["Roll Number", "Name", "Attendance"])

        df["Roll Number"] = df["Roll Number"].astype(str)
        df["Name"] = df["Name"].astype(str)
        mask = df["Name"].str.strip() == name.strip()
        if roll_no is not None and str(roll_no).strip():
            roll_mask = mask & (df["Roll Number"].str.strip() == str(roll_no).strip())
            if roll_mask.any():
                mask = roll_mask

        if mask.any():
            idx = df.index[mask][0]
            df.loc[idx, "Attendance"] = int(pd.to_numeric(df.loc[idx, "Attendance"], errors="coerce") or 0) + 1
        else:
            df = pd.concat(
                [df, pd.DataFrame([{"Roll Number": str(roll_no or "").strip(), "Name": name, "Attendance": 1}])],
                ignore_index=True,
            )
        df.to_csv(csv_path, index=True)
        return True

    def export_csv(self, lecture):
        subject, folder, filename = self._subject_meta(lecture)
        df = pd.DataFrame(columns=["Roll Number", "Name", "Attendance"])

        try:
            records = list(self.db[subject].find())
            rows = [
                {
                    "Roll Number": i.get("Roll_number", ""),
                    "Name": i.get("Name", ""),
                    "Attendance": i.get("Attendance", 0),
                }
                for i in records
            ]
            if rows:
                df = pd.DataFrame(rows)
        except Exception as exc:
            print(f"MongoDB offline; skipped CSV export: {exc}")
            return

        os.makedirs(folder, exist_ok=True)
        csv_path = os.path.join(folder, filename)
        df.to_csv(csv_path, index=True)
