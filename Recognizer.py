import json
import os
import threading
import warnings
import cv2
import numpy as np
from keras.models import load_model

from FaceDetection.face_detection import face
from Model_train import Model_Training
from MongoDB.retrieve_pymongo_data import database
from app_paths import data_path, ensure_writable_data
from embedding import emb

warnings.filterwarnings("ignore")

CONFIRM_FRAMES = 5
NN_CONF_THRESHOLD = 0.70
COSINE_THRESHOLD = 0.52
STRONG_COSINE_THRESHOLD = 0.65

_BUNDLE_LOCK = threading.Lock()
_BUNDLE_CACHE = {"mtime_ns": None, "model": None, "labels": None, "centroids": None}
_DETECTOR_CACHE = None
_DB_CACHE = None


def _get_detector():
    global _DETECTOR_CACHE
    if _DETECTOR_CACHE is None:
        _DETECTOR_CACHE = face()
    return _DETECTOR_CACHE


def _get_database():
    global _DB_CACHE
    if _DB_CACHE is None:
        _DB_CACHE = database()
    return _DB_CACHE


def _load_recognition_bundle():
    """Load trained classifier, class label mapping, and centroids (cached until retrained)."""
    ensure_writable_data()
    model_path = data_path("Model/Face_recognition.h5")
    labels_path = data_path("Model/class_labels.json")
    centroids_path = data_path("Model/face_centroids.npz")

    if not os.path.exists(labels_path) or not os.path.exists(centroids_path) or not os.path.exists(model_path):
        Model_Training()

    mtime_ns = os.stat(model_path).st_mtime_ns

    with _BUNDLE_LOCK:
        if _BUNDLE_CACHE["model"] is not None and _BUNDLE_CACHE["mtime_ns"] == mtime_ns:
            return _BUNDLE_CACHE["model"], _BUNDLE_CACHE["labels"], _BUNDLE_CACHE["centroids"]

        model = load_model(model_path)
        with open(labels_path, "r", encoding="utf-8") as f:
            labels = json.load(f)
        centroids = np.load(centroids_path)["centroids"]

        _BUNDLE_CACHE["mtime_ns"] = mtime_ns
        _BUNDLE_CACHE["model"] = model
        _BUNDLE_CACHE["labels"] = labels
        _BUNDLE_CACHE["centroids"] = centroids
        return model, labels, centroids


def warmup_recognition():
    """Pre-load FaceNet, classifier, detector, and DB client in background."""
    emb()
    _load_recognition_bundle()
    _get_detector()
    _get_database()


def _predict_face(bgr_face, embedder, model, labels, centroids):
    """Identify a cropped BGR face using both neural classifier and centroid cosine similarity."""
    vec = embedder.embed_face(bgr_face)
    probs = model(np.expand_dims(vec, axis=0), training=False).numpy()[0]
    nn_cls = int(np.argmax(probs))
    nn_conf = float(probs[nn_cls])

    sims = centroids @ vec
    cos_cls = int(np.argmax(sims))
    cos_sim = float(sims[cos_cls])

    if nn_cls == cos_cls and nn_conf >= NN_CONF_THRESHOLD and cos_sim >= COSINE_THRESHOLD:
        return nn_cls, labels[nn_cls], max(nn_conf, cos_sim)

    if cos_sim >= STRONG_COSINE_THRESHOLD and float(probs[cos_cls]) >= 0.40:
        return cos_cls, labels[cos_cls], cos_sim

    return None, None, max(nn_conf, cos_sim)


def Recognition(subject, master=None):
    """Run live webcam recognition and mark attendance for recognized students."""
    model, labels, centroids = _load_recognition_bundle()
    embedder = emb()
    fd = _get_detector()
    data = _get_database()

    confirm_counts = {item["class_id"]: 0 for item in labels}
    marked_ids = set()
    marked_students = []
    db_threads = []
    subj_name = "Hindi" if str(subject) == "1" else "English"

    def process_frame(frame):
        det, coor = fd.detectFace(frame)
        overlays = []
        if det:
            for idx, detected in enumerate(det):
                if detected.size == 0:
                    continue
                x, y, w, h = coor[idx]
                cid, info, _ = _predict_face(detected, embedder, model, labels, centroids)

                if cid is not None:
                    name = info["name"]
                    roll_no = info["roll_no"]
                    if cid not in marked_ids:
                        confirm_counts[cid] = confirm_counts.get(cid, 0) + 1
                        if confirm_counts[cid] >= CONFIRM_FRAMES:
                            marked_ids.add(cid)
                            marked_students.append({"roll_no": roll_no, "name": name})
                            t = threading.Thread(
                                target=data.update,
                                args=(name, subject),
                                kwargs={"roll_no": roll_no},
                                daemon=True,
                            )
                            t.start()
                            db_threads.append(t)

                    if cid in marked_ids:
                        text = f"{name} - Marked!"
                        box_color = (34, 197, 94)
                    else:
                        text = f"{name} ({confirm_counts[cid]}/{CONFIRM_FRAMES})"
                        box_color = (245, 158, 11)
                else:
                    text = "Unknown"
                    box_color = (239, 68, 68)

                overlays.append((x, y, w, h, box_color, text))

        if marked_students:
            names = ", ".join(m["name"] for m in marked_students)
            status = f"{subj_name} Attendance — Marked ({len(marked_students)}): {names}"
        else:
            status = f"{subj_name} Attendance — Look at the camera (press 'q' or Finish when done)"
        return overlays, status, None, False

    if master is not None:
        from ui_widgets import open_camera_modal

        try:
            open_camera_modal(
                master,
                title=f"Take Attendance — {subj_name}",
                on_frame=process_frame,
                stop_button_text="Finish & Save Attendance",
                show_progress=False,
            )
        finally:
            for t in db_threads:
                t.join(timeout=5.0)
            data.export_csv(subject)
        return marked_students

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        raise RuntimeError("Unable to access webcam. Check camera permissions.")

    try:
        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                break
            frame = cv2.flip(frame, 1)
            overlays, status, _, _ = process_frame(frame)
            for (x, y, w, h, color, label) in overlays:
                cv2.rectangle(frame, (x, y), (x + w, y + h), color, 3)
                cv2.putText(frame, label, (x, max(25, y - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            cv2.putText(frame, status, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2)
            cv2.imshow('Say Cheese and Press "Q" to Quit', frame)
            if (cv2.waitKey(1) & 0xFF) in (ord("q"), 27):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()
        for t in db_threads:
            t.join(timeout=5.0)
        data.export_csv(subject)

    return marked_students


def recognize_image_file(subject, image_path):
    """Detect faces in an uploaded image file and immediately mark attendance."""
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Could not read image file: {image_path}")

    model, labels, centroids = _load_recognition_bundle()
    embedder = emb()
    fd = _get_detector()
    data = _get_database()

    det, _ = fd.detectFace(img)
    crops = [d for d in det if d.size > 0] if det else []
    if not crops:
        crops = [img]

    marked_ids = set()
    marked_students = []
    for crop in crops:
        cid, info, score = _predict_face(crop, embedder, model, labels, centroids)
        if cid is not None and cid not in marked_ids:
            marked_ids.add(cid)
            data.update(info["name"], subject, roll_no=info["roll_no"])
            marked_students.append({"roll_no": info["roll_no"], "name": info["name"], "score": round(score, 3)})

    data.export_csv(subject)
    return marked_students, len(crops)
