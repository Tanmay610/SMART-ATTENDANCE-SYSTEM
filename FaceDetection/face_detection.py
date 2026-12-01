import cv2
from app_paths import resource_path

class face:
    def __init__(self):
        self.cascade=cv2.CascadeClassifier(resource_path('FaceDetection/faces.xml'))
        self.x=None
        self.y=None
        self.w=None
        self.h=None

    def detectFace(self, img):
        grey = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        h_img, w_img = grey.shape[:2]
        if w_img >= 480:
            small = cv2.resize(grey, (w_img // 2, h_img // 2), interpolation=cv2.INTER_LINEAR)
            faces = self.cascade.detectMultiScale(small, 1.25, 6, minSize=(50, 50))
            scale = 2
        else:
            faces = self.cascade.detectMultiScale(grey, 1.25, 6, minSize=(60, 60))
            scale = 1

        cropped = []
        coor = []
        for (fx, fy, fw, fh) in faces:
            x, y, w, h = int(fx * scale), int(fy * scale), int(fw * scale), int(fh * scale)
            self.x, self.y, self.w, self.h = x, y, w, h
            cropped.append(img[y:y + h, x:x + w])
            coor.append([x, y, w, h])
        return cropped, coor
