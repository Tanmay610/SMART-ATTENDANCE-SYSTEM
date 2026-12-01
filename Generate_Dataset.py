import os
import threading
import time
import warnings
import cv2
import pandas as pd
import pymongo
from app_paths import data_path, ensure_writable_data, resource_path
from MongoDB.config import MONGO_SERVER_SELECTION_TIMEOUT_MS, get_mongodb_uri

warnings.filterwarnings("ignore")

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
TARGET_SAMPLES = 30
CAPTURE_INTERVAL_SEC = 0.12


def _upsert_enrollment_csv(name, roll_no):
    csv_path = data_path("Students_Enrollment.csv")
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path, dtype=str).fillna("")
    else:
        df = pd.DataFrame(columns=["Name", "Roll Number"])

    exists = (
        (df["Name"].astype(str).str.strip() == name.strip())
        & (df["Roll Number"].astype(str).str.strip() == str(roll_no).strip())
    ).any()
    if not exists:
        new_row = pd.DataFrame([{"Name": name.strip(), "Roll Number": str(roll_no).strip()}])
        df = pd.concat([df, new_row], ignore_index=True)
        df.to_csv(csv_path, index=False)


def _upsert_mongo_student(name, roll_no):
    try:
        client = pymongo.MongoClient(
            get_mongodb_uri(),
            serverSelectionTimeoutMS=MONGO_SERVER_SELECTION_TIMEOUT_MS,
        )
        client.admin.command("ping")
        db = client["students"]
        for subject in ("Hindi", "English"):
            col = db[subject]
            existing = col.find_one({"Name": name.strip(), "Roll_number": str(roll_no).strip()})
            if not existing:
                col.insert_one({"Name": name.strip(), "Roll_number": str(roll_no).strip(), "Attendance": 0})
        print("Student Enrolled Successfully in Hindi and English Subjects")
    except Exception as exc:
        print(f"MongoDB offline; skipped database sync during enrollment: {exc}")


def _prepare_student_folder(name, roll_no, async_mongo=True):
    ensure_writable_data()
    clean_name = name.strip()
    clean_roll = str(roll_no).strip()
    parent_dir = data_path("people")
    folder_name = f"{clean_roll}{clean_name}"
    underscored = f"{clean_roll}{clean_name.replace(' ', '_')}"
    target = os.path.join(
        parent_dir,
        underscored if os.path.isdir(os.path.join(parent_dir, underscored)) else folder_name,
    )
    os.makedirs(target, exist_ok=True)
    _upsert_enrollment_csv(clean_name, clean_roll)
    if async_mongo:
        threading.Thread(
            target=_upsert_mongo_student,
            args=(clean_name, clean_roll),
            daemon=True,
        ).start()
    else:
        _upsert_mongo_student(clean_name, clean_roll)
    return target


def _largest_face(faces):
    if len(faces) == 0:
        return None
    return max(faces, key=lambda rect: int(rect[2]) * int(rect[3]))


def Generate_Data(Name, Roll_no, master=None):
    """Capture 30 clean face samples from the webcam for a student."""
    path = _prepare_student_folder(Name, Roll_no, async_mongo=(master is not None))
    fa = cv2.CascadeClassifier(resource_path("FaceDetection/faces.xml"))

    state = {"pic_no": 0, "last_capture": 0.0}

    def process_frame(frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        h_img, w_img = gray.shape[:2]
        if w_img >= 480:
            small = cv2.resize(gray, (w_img // 2, h_img // 2), interpolation=cv2.INTER_LINEAR)
            faces = fa.detectMultiScale(small, scaleFactor=1.25, minNeighbors=6, minSize=(50, 50))
            scale = 2
        else:
            faces = fa.detectMultiScale(gray, scaleFactor=1.25, minNeighbors=6, minSize=(100, 100))
            scale = 1

        best = _largest_face(faces)
        now = time.monotonic()
        overlays = []

        if best is not None:
            x, y, w, h = int(best[0] * scale), int(best[1] * scale), int(best[2] * scale), int(best[3] * scale)
            if state["pic_no"] < TARGET_SAMPLES and (now - state["last_capture"]) >= CAPTURE_INTERVAL_SEC:
                cropped = frame[y:y + h, x:x + w]
                if cropped.size > 0:
                    state["pic_no"] += 1
                    state["last_capture"] = now
                    cv2.imwrite(os.path.join(path, f"{state['pic_no']}.jpg"), cropped)
            overlays.append((x, y, w, h, (34, 197, 94), f"Sample {state['pic_no']}/{TARGET_SAMPLES}"))
            status = f"Capturing {Name}: {state['pic_no']} / {TARGET_SAMPLES} samples"
        else:
            status = f"Position face in camera ({state['pic_no']} / {TARGET_SAMPLES})"

        pct = int((state["pic_no"] / TARGET_SAMPLES) * 100)
        done = state["pic_no"] >= TARGET_SAMPLES
        if done:
            status = f"Captured all {TARGET_SAMPLES} samples for {Name}!"
        return overlays, status, pct, done

    if master is not None:
        from ui_widgets import open_camera_modal

        open_camera_modal(
            master,
            title=f"Take Images — {Name} (Roll: {Roll_no})",
            on_frame=process_frame,
            stop_button_text="Stop Capture",
            show_progress=True,
        )
        return state["pic_no"]

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        raise RuntimeError("Unable to access webcam. Check camera permissions.")

    try:
        while state["pic_no"] < TARGET_SAMPLES:
            ret, frame = cap.read()
            if not ret or frame is None:
                break
            frame = cv2.flip(frame, 1)
            overlays, status, _, done = process_frame(frame)
            for (x, y, w, h, color, label) in overlays:
                cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2, cv2.LINE_AA)
            cv2.putText(frame, status, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.imshow("Capture Face Samples", frame)
            key = cv2.waitKey(30) & 0xFF
            if done or key in (ord("a"), ord("q"), 27):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()

    return state["pic_no"]


def Enroll_From_Images(Name, Roll_no, image_paths):
    """Enroll a student from one or more uploaded image files (detecting/cropping faces)."""
    path = _prepare_student_folder(Name, Roll_no, async_mongo=False)
    fa = cv2.CascadeClassifier(resource_path("FaceDetection/faces.xml"))
    existing = [
        f for f in os.listdir(path)
        if not f.startswith(".") and f.lower().endswith(IMAGE_EXTENSIONS)
    ]
    pic_no = len(existing)
    saved = 0

    for img_path in image_paths:
        img = cv2.imread(img_path)
        if img is None:
            continue
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = fa.detectMultiScale(gray, 1.2, 5, minSize=(80, 80))
        best = _largest_face(faces)
        crop = img[best[1]:best[1] + best[3], best[0]:best[0] + best[2]] if best is not None else img
        if crop.size == 0:
            continue
        pic_no += 1
        cv2.imwrite(os.path.join(path, f"{pic_no}.jpg"), crop)
        saved += 1

    return saved
