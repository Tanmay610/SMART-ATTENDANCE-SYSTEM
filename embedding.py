import json
import threading
import h5py
import warnings
import cv2
import numpy as np
from tensorflow.keras.layers import Layer
from tensorflow.keras import Model
from tensorflow.keras.saving import register_keras_serializable
from app_paths import resource_path

warnings.filterwarnings("ignore")

@register_keras_serializable(package="Custom", name="ScaleSum")
class ScaleSum(Layer):
    def __init__(self, scale=1.0, **kwargs):
        super(ScaleSum, self).__init__(**kwargs)
        self.scale = scale

    def call(self, inputs):
        return inputs[0] + inputs[1] * self.scale

    def get_config(self):
        cfg = super(ScaleSum, self).get_config()
        cfg.update({"scale": self.scale})
        return cfg

class emb:
    _model = None
    _lock = threading.Lock()

    def __init__(self):
        with emb._lock:
            if emb._model is None:
                weights_path = resource_path("PreTrained_model/facenet_keras.h5")
                with h5py.File(weights_path, "r") as f:
                    cfg = json.loads(f.attrs["model_config"])

                for l in cfg["config"]["layers"]:
                    if l["class_name"] == "Lambda" and "ScaleSum" in l["name"]:
                        scale_val = l["config"].get("arguments", {}).get("scale", 1.0)
                        l["class_name"] = "ScaleSum"
                        l["module"] = "Custom"
                        l["config"] = {
                            "name": l["name"],
                            "trainable": l["config"].get("trainable", True),
                            "dtype": "float32",
                            "scale": scale_val,
                        }

                emb._model = Model.from_config(cfg["config"], custom_objects={"ScaleSum": ScaleSum})
                emb._model.load_weights(weights_path)
        self.model = emb._model

    def calculate(self, img):
        return self.model(img, training=False).numpy()[0]

    @staticmethod
    def preprocess_face(bgr_img):
        """Resize to 160x160 RGB and apply FaceNet per-image standardization."""
        resized = cv2.resize(bgr_img, (160, 160))
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB).astype("float32")
        mean = rgb.mean()
        std = rgb.std()
        std_adj = max(float(std), 1.0 / np.sqrt(rgb.size))
        return (rgb - mean) / std_adj

    def embed_face(self, bgr_img):
        """Compute L2-normalized 128-d FaceNet embedding from a BGR face crop."""
        standardized = self.preprocess_face(bgr_img)
        vec = self.model(np.expand_dims(standardized, axis=0), training=False).numpy()[0]
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return vec

    def embed_batch(self, bgr_images, batch_size=64):
        """Compute L2-normalized 128-d FaceNet embeddings for a list of BGR crops."""
        if not bgr_images:
            return np.empty((0, 128), dtype="float32")
        preprocessed = np.array([self.preprocess_face(im) for im in bgr_images], dtype="float32")
        chunks = []
        for start in range(0, len(preprocessed), batch_size):
            batch = preprocessed[start:start + batch_size]
            chunks.append(self.model(batch, training=False).numpy())
        vecs = np.vstack(chunks).astype("float32")
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        return np.divide(vecs, norms, out=np.zeros_like(vecs), where=norms > 0)
