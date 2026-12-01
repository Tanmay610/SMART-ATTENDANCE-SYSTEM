import os
import time
from pymongo import MongoClient
import pandas as pd
from app_paths import data_path
from MongoDB.config import MONGO_SERVER_SELECTION_TIMEOUT_MS, get_mongodb_uri


class AdminService:
    """Backend service for Admin/Teacher profile, subject analytics, and attendance management."""

    SUBJECTS = ("Hindi", "English")

    def __init__(self, uri=None, db_name="students"):
        self.uri = uri or get_mongodb_uri()
        self.db_name = db_name
        self.client = None
        self.db = None
        self._last_ping_ok = 0.0
        self.connect()

    def connect(self):
        try:
            self.client = MongoClient(
                self.uri,
                serverSelectionTimeoutMS=MONGO_SERVER_SELECTION_TIMEOUT_MS,
            )
            self.client.admin.command("ping")
            self.db = self.client[self.db_name]
            self._last_ping_ok = time.monotonic()
            self.seed_from_csvs_if_empty()
            return True
        except Exception:
            self.db = None
            self._last_ping_ok = 0.0
            return False

    def is_connected(self, force_ping=False):
        if self.client is None or self.db is None:
            return self.connect()
        if not force_ping and (time.monotonic() - self._last_ping_ok) < 5.0:
            return True
        try:
            self.client.admin.command("ping")
            self._last_ping_ok = time.monotonic()
            return True
        except Exception:
            self.db = None
            self._last_ping_ok = 0.0
            return False

    def seed_from_csvs_if_empty(self):
        """Seed empty MongoDB subject collections from existing local CSVs (one-time Atlas sync)."""
        if self.db is None:
            return
        for subj in self.SUBJECTS:
            col = self.db[subj]
            if col.estimated_document_count() > 0:
                continue
            csv_path = data_path(f"{subj}_attendance/{subj}_Attendance.csv")
            docs = []
            if os.path.exists(csv_path):
                df = pd.read_csv(csv_path, dtype=str).fillna("")
                for _, row in df.iterrows():
                    name = str(row.get("Name", "")).strip()
                    roll = str(row.get("Roll Number", "")).strip()
                    if not name:
                        continue
                    try:
                        att = int(float(row.get("Attendance", 0) or 0))
                    except ValueError:
                        att = 0
                    docs.append({"Name": name, "Roll_number": roll, "Attendance": max(0, att)})
            if not docs:
                enroll_csv = data_path("Students_Enrollment.csv")
                if os.path.exists(enroll_csv):
                    df = pd.read_csv(enroll_csv, dtype=str).fillna("")
                    for _, row in df.iterrows():
                        name = str(row.get("Name", "")).strip()
                        roll = str(row.get("Roll Number", "")).strip()
                        if name:
                            docs.append({"Name": name, "Roll_number": roll, "Attendance": 0})
            if docs:
                col.insert_many(docs)

    def get_profile(self):
        """Return the saved teacher/admin profile or sensible defaults."""
        default_profile = {
            "name": "Tanmay Khosla",
            "role": "Admin / Senior Lecturer",
            "department": "Computer Science & AI",
            "email": "admin@smartattendance.edu",
            "subjects": "Hindi, English",
        }
        if not self.is_connected():
            return default_profile
        doc = self.db["admin_profile"].find_one({"_id": "default_admin"})
        if not doc:
            self.db["admin_profile"].insert_one({"_id": "default_admin", **default_profile})
            return default_profile
        doc.pop("_id", None)
        return {**default_profile, **doc}

    def save_profile(self, name, role, department, email, subjects):
        if not self.is_connected():
            return False
        payload = {
            "name": name.strip() or "Admin",
            "role": role.strip() or "Teacher",
            "department": department.strip() or "General",
            "email": email.strip() or "admin@school.edu",
            "subjects": subjects.strip() or "Hindi, English",
        }
        self.db["admin_profile"].update_one(
            {"_id": "default_admin"},
            {"$set": payload},
            upsert=True,
        )
        return True

    def _count_face_samples(self, roll_no, name):
        """Count captured face images in people/ matching roll_no+name."""
        people_dir = data_path("people")
        if not os.path.isdir(people_dir):
            return 0
        target_exact = f"{roll_no}{name}"
        target_underscored = f"{roll_no}{name.replace(' ', '_')}"
        for folder in os.listdir(people_dir):
            if folder == target_exact or folder == target_underscored:
                full = os.path.join(people_dir, folder)
                if os.path.isdir(full):
                    return len([f for f in os.listdir(full) if f.lower().endswith((".jpg", ".jpeg", ".png"))])
        return 0

    def get_subject_records(self, subject):
        """Fetch student attendance records for a specific subject ('Hindi' or 'English')."""
        if not self.is_connected() or subject not in self.SUBJECTS:
            return []
        records = list(self.db[subject].find())
        max_att = max((int(r.get("Attendance", 0)) for r in records), default=0)
        baseline = max(max_att, 1)

        formatted = []
        for r in records:
            roll = str(r.get("Roll_number", ""))
            name = str(r.get("Name", ""))
            att = int(r.get("Attendance", 0))
            pct = round((att / baseline) * 100, 1) if max_att > 0 else 0.0
            if att == 0:
                status = "No Attendance"
            elif pct >= 75:
                status = "Regular"
            else:
                status = "Low"
            samples = self._count_face_samples(roll, name)
            formatted.append({
                "_id": str(r.get("_id")),
                "roll_no": roll,
                "name": name,
                "attendance": att,
                "percentage": pct,
                "status": status,
                "samples": samples,
                "subject": subject,
            })
        return formatted

    def get_all_subjects_summary(self):
        """Return aggregate stats per subject and combined overview."""
        summary = {}
        for subj in self.SUBJECTS:
            recs = self.get_subject_records(subj)
            total_students = len(recs)
            total_marks = sum(r["attendance"] for r in recs)
            max_sessions = max((r["attendance"] for r in recs), default=0)
            avg_att = round(total_marks / total_students, 2) if total_students else 0.0
            active_count = sum(1 for r in recs if r["attendance"] > 0)
            zero_count = sum(1 for r in recs if r["attendance"] == 0)
            top_student = max(recs, key=lambda x: x["attendance"])["name"] if recs and max_sessions > 0 else "—"
            summary[subj] = {
                "total_students": total_students,
                "total_marks": total_marks,
                "max_sessions": max_sessions,
                "avg_attendance": avg_att,
                "active_count": active_count,
                "zero_count": zero_count,
                "top_student": top_student,
                "records": recs,
            }
        return summary

    def update_attendance(self, subject, roll_no, name, new_value):
        """Set a student's attendance to new_value (>= 0) and sync CSV."""
        if not self.is_connected() or subject not in self.SUBJECTS:
            return False
        new_value = max(0, int(new_value))
        self.db[subject].update_one(
            {"Name": name, "Roll_number": roll_no},
            {"$set": {"Attendance": new_value}},
        )
        self.sync_subject_csv(subject)
        return True

    def delete_student(self, subject, roll_no, name, all_subjects=True):
        """Delete student record from selected subject (or all subjects) and sync CSV."""
        if not self.is_connected():
            return False
        targets = self.SUBJECTS if all_subjects else (subject,)
        for subj in targets:
            if subj in self.SUBJECTS:
                self.db[subj].delete_one({"Name": name, "Roll_number": roll_no})
                self.sync_subject_csv(subj)
        return True

    def reset_subject_attendance(self, subject):
        """Reset all attendance counts in a subject to 0 and sync CSV."""
        if not self.is_connected() or subject not in self.SUBJECTS:
            return False
        self.db[subject].update_many({}, {"$set": {"Attendance": 0}})
        self.sync_subject_csv(subject)
        return True

    def sync_subject_csv(self, subject, custom_path=None):
        """Export subject attendance from MongoDB to CSV."""
        if not self.is_connected() or subject not in self.SUBJECTS:
            return None
        records = list(self.db[subject].find())
        rows = [
            {
                "Roll Number": r.get("Roll_number", ""),
                "Name": r.get("Name", ""),
                "Attendance": r.get("Attendance", 0),
            }
            for r in records
        ]
        df = pd.DataFrame(rows, columns=["Roll Number", "Name", "Attendance"])
        if custom_path:
            df.to_csv(custom_path, index=False)
            return custom_path
        folder = data_path(f"{subject}_attendance")
        os.makedirs(folder, exist_ok=True)
        out_path = os.path.join(folder, f"{subject}_Attendance.csv")
        df.to_csv(out_path, index=True)
        return out_path
