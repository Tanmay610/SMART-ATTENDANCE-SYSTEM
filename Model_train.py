import json
import os
import re
import warnings
import cv2
import numpy as np
import pandas as pd
from keras.callbacks import Callback, EarlyStopping
from keras.optimizers import Adam
from keras.utils import to_categorical

from Model_architecture.modelArch import DenseArchs
from app_paths import data_path, ensure_writable_data
from embedding import emb

warnings.filterwarnings("ignore")

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")


def _build_enrollment_lookup():
    """Map folder keys (<roll><name> and <roll><name_with_underscores>) to (roll_no, name)."""
    lookup = {}
    csv_path = data_path("Students_Enrollment.csv")
    if not os.path.exists(csv_path):
        return lookup

    df = pd.read_csv(csv_path, dtype=str).fillna("")
    for _, row in df.iterrows():
        name = str(row.get("Name", "")).strip()
        roll = str(row.get("Roll Number", "")).strip()
        if not name:
            continue
        info = {"roll_no": roll, "name": name}
        lookup[f"{roll}{name}"] = info
        lookup[f"{roll}{name.replace(' ', '_')}"] = info
    return lookup


def resolve_student_info(folder_name, enrollment_lookup=None):
    """Resolve (roll_no, name) from a people/<folder_name> entry."""
    if enrollment_lookup and folder_name in enrollment_lookup:
        return enrollment_lookup[folder_name]

    match = re.match(r"^(\d+)(.+)$", folder_name)
    if match:
        roll_no, raw_name = match.group(1), match.group(2)
        return {"roll_no": roll_no, "name": raw_name.replace("_", " ").strip()}
    return {"roll_no": "", "name": folder_name.replace("_", " ").strip()}


def _load_embedding_cache(model_dir):
    idx_path = os.path.join(model_dir, "embedding_cache_index.json")
    vec_path = os.path.join(model_dir, "embedding_cache.npz")
    if os.path.exists(idx_path) and os.path.exists(vec_path):
        try:
            with open(idx_path, "r", encoding="utf-8") as f:
                index = json.load(f)
            vectors = np.load(vec_path)["vectors"]
            return index, vectors
        except Exception:
            pass
    return {}, None


def _save_embedding_cache(model_dir, cache_records):
    idx_path = os.path.join(model_dir, "embedding_cache_index.json")
    vec_path = os.path.join(model_dir, "embedding_cache.npz")
    if not cache_records:
        return
    index = {}
    vectors = []
    for pos, (key, meta) in enumerate(cache_records.items()):
        index[key] = {"mtime_ns": meta["mtime_ns"], "size": meta["size"], "idx": pos}
        vectors.append(meta["vec"])
    np.savez(vec_path, vectors=np.vstack(vectors).astype("float32"))
    with open(idx_path, "w", encoding="utf-8") as f:
        json.dump(index, f)


class _ProgressCallback(Callback):
    def __init__(self, total_epochs, report_fn):
        super().__init__()
        self.total_epochs = max(total_epochs, 1)
        self.report_fn = report_fn

    def on_epoch_end(self, epoch, logs=None):
        pct = 60 + int(((epoch + 1) / self.total_epochs) * 30)
        acc = (logs or {}).get("accuracy")
        acc_str = f" — Acc: {acc * 100:.1f}%" if acc is not None else ""
        self.report_fn(min(pct, 90), f"Training classifier ({epoch + 1}/{self.total_epochs}{acc_str})...")


def Model_Training(progress_callback=None):
    """Train the face classifier quickly with batched/cached FaceNet embeddings."""
    ensure_writable_data()

    def report(pct, msg):
        if progress_callback:
            progress_callback(pct, msg)

    report(5, "Preparing FaceNet model...")
    embedder = emb()
    enrollment_lookup = _build_enrollment_lookup()
    model_dir = data_path("Model")
    os.makedirs(model_dir, exist_ok=True)
    cache_index, cache_vectors = _load_embedding_cache(model_dir)

    people_dir = data_path("people")
    candidate_folders = [
        d for d in sorted(os.listdir(people_dir))
        if not d.startswith(".") and os.path.isdir(os.path.join(people_dir, d))
    ]

    class_labels = []
    sample_entries = []
    uncached_imgs = []
    uncached_positions = []
    new_cache_records = {}

    report(15, "Scanning enrolled student photos...")
    for folder in candidate_folders:
        person_dir = os.path.join(people_dir, folder)
        img_files = [
            f for f in sorted(os.listdir(person_dir))
            if not f.startswith(".") and f.lower().endswith(IMAGE_EXTENSIONS)
        ]
        if not img_files:
            continue

        class_id = len(class_labels)
        info = resolve_student_info(folder, enrollment_lookup)
        class_labels.append({
            "class_id": class_id,
            "folder": folder,
            "roll_no": info["roll_no"],
            "name": info["name"],
        })

        for img_file in img_files:
            full_path = os.path.join(person_dir, img_file)
            rel_key = f"{folder}/{img_file}"
            stat = os.stat(full_path)
            cached = cache_index.get(rel_key)
            if (
                cached is not None
                and cache_vectors is not None
                and cached.get("mtime_ns") == stat.st_mtime_ns
                and cached.get("size") == stat.st_size
                and 0 <= cached.get("idx", -1) < len(cache_vectors)
            ):
                vec = cache_vectors[cached["idx"]]
                sample_entries.append((class_id, rel_key, stat.st_mtime_ns, stat.st_size, vec))
                new_cache_records[rel_key] = {"mtime_ns": stat.st_mtime_ns, "size": stat.st_size, "vec": vec}
                continue

            img = cv2.imread(full_path, 1)
            if img is None:
                continue
            pos = len(sample_entries)
            sample_entries.append((class_id, rel_key, stat.st_mtime_ns, stat.st_size, None))
            uncached_imgs.append(img)
            uncached_positions.append(pos)

    if uncached_imgs:
        report(35, f"Extracting embeddings for {len(uncached_imgs)} new photo(s)...")
        new_vecs = embedder.embed_batch(uncached_imgs, batch_size=64)
        for pos, vec in zip(uncached_positions, new_vecs):
            class_id, rel_key, mtime_ns, size, _ = sample_entries[pos]
            sample_entries[pos] = (class_id, rel_key, mtime_ns, size, vec)
            new_cache_records[rel_key] = {"mtime_ns": mtime_ns, "size": size, "vec": vec}
    else:
        report(45, "Using cached FaceNet embeddings...")

    n_classes = len(class_labels)
    if n_classes == 0 or not sample_entries:
        raise RuntimeError("No valid face images found in people/. Please capture or upload student images first.")

    _save_embedding_cache(model_dir, new_cache_records)

    x_data = np.array([entry[4] for entry in sample_entries], dtype="float32")
    y_data = np.array([entry[0] for entry in sample_entries], dtype="int32").reshape(-1, 1)

    class_embeddings = {cid: [] for cid in range(n_classes)}
    for cid, _, _, _, vec in sample_entries:
        class_embeddings[cid].append(vec)

    report(60, f"Training classifier for {n_classes} enrolled student(s)...")
    arc = DenseArchs(n_classes)
    face_model = arc.arch()

    y = to_categorical(y_data, num_classes=n_classes)
    epochs = 80
    optimizer = Adam(learning_rate=0.002)
    face_model.compile(optimizer=optimizer, loss="categorical_crossentropy", metrics=["accuracy"])

    callbacks = [
        EarlyStopping(monitor="loss", patience=10, min_delta=1e-4, restore_best_weights=True),
        _ProgressCallback(epochs, report),
    ]
    face_model.fit(X := x_data, y, batch_size=32, epochs=epochs, shuffle=True, verbose=0, callbacks=callbacks)

    report(92, "Saving trained model and biometric centroids...")
    centroids = []
    for cid in range(n_classes):
        vecs = np.array(class_embeddings[cid], dtype="float32")
        mean_vec = vecs.mean(axis=0)
        norm = np.linalg.norm(mean_vec)
        if norm > 0:
            mean_vec = mean_vec / norm
        centroids.append(mean_vec)
    centroids_arr = np.vstack(centroids).astype("float32")

    face_model.save(os.path.join(model_dir, "Face_recognition.h5"))
    with open(os.path.join(model_dir, "class_labels.json"), "w", encoding="utf-8") as f:
        json.dump(class_labels, f, indent=2)
    np.savez(os.path.join(model_dir, "face_centroids.npz"), centroids=centroids_arr)

    report(100, f"Training completed ({n_classes} students).")
    print(f"Training Completed for {n_classes} students")
    return n_classes
