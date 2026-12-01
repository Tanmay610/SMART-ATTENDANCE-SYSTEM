from Model_architecture.modelArch import DenseArchs
import cv2
from keras.optimizers import Adam
from sklearn.model_selection import train_test_split
from keras.utils import to_categorical
import numpy as np
import os
import pandas as pd
from embedding import emb
from app_paths import data_path, ensure_writable_data

import warnings
warnings.filterwarnings("ignore")


def Model_Training():
    ensure_writable_data()

    def get_classes():
        df=pd.read_csv(data_path("Students_Enrollment.csv"))
        n_classes = df.shape[0]
        return(n_classes)


    n_classes=get_classes()

    e=emb()  ## Calling trained model saved as a pickle file to extract embeddings

    arc=DenseArchs(n_classes) 

    face_model=arc.arch()


    x_data=[]
    y_data=[]

    learning_rate=0.01
    epochs=400
    batch_size=16

    people_dir = data_path('people')
    people = [
        d for d in sorted(os.listdir(people_dir))
        if not d.startswith('.') and os.path.isdir(os.path.join(people_dir, d))
    ]

    for x in people:
        person_dir = os.path.join(people_dir, x)
        for i in os.listdir(person_dir):
            if i.startswith('.') or not i.lower().endswith(('.jpg', '.jpeg', '.png')):
                continue
            img=cv2.imread(os.path.join(person_dir, i),1)
            if img is None:
                continue
            img=cv2.resize(img,(160,160))
            img=img.astype('float')/255.0
            img=np.expand_dims(img,axis=0)
            embs=e.calculate(img)
            x_data.append(embs)
            y_data.append(int(x[0])-1)


    x_data=np.array(x_data,dtype='float')
    y_data=np.array(y_data)
    y_data=y_data.reshape(len(y_data),1)

    X=x_data
    y=to_categorical(y_data,num_classes=n_classes)

    o=Adam(decay=learning_rate/epochs)
    face_model.compile(optimizer=o,loss='categorical_crossentropy')

    face_model.fit(X,y,batch_size=batch_size,epochs=epochs,shuffle='true')
    model_path = data_path('Model/Face_recognition.h5')
    os.makedirs(os.path.dirname(model_path), exist_ok=True)
    face_model.save(model_path)
    print("Training Completed")
    return

