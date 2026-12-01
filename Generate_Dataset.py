import os #python operating system
import pymongo # python code to mongodb database
import cv2 # python code to opencv
import numpy as np # python code to create numpy array
import pandas as pd # python code to create pandas dataframe
import warnings
import tkinter as tk
from app_paths import data_path, resource_path, ensure_writable_data
warnings.filterwarnings("ignore")


def Generate_Data(Name,Roll_no):
    ensure_writable_data()

    def pushmongo(key,value):
        try:
            myclient = pymongo.MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=2000)
            myclient.admin.command("ping")
            mydb = myclient["students"]

            hindi_subject = mydb["Hindi"]
            english_subject= mydb["English"]

            mydict = [{"Name":key,"Roll_number":value,"Attendance":0}]
            hindi_subject.insert_many(mydict)
            english_subject.insert_many(mydict)

            print("Student Enrolled Successfully in Hindi and English Subjects")
        except Exception as exc:
            print(f"MongoDB offline; skipped database sync during enrollment: {exc}")


    def input_information():
        name=Name
        roll_no=Roll_no
        parent_dir=data_path("people")
        final_path=roll_no+name
        path=os.path.join(parent_dir,final_path)
        enter_CSV(name,roll_no)   ## pushing in CSV File
        pushmongo(name,roll_no)   ## Pushing in mongoDB database
        return path
        

    def enter_CSV(name,roll_no):
        csv_path = data_path("Students_Enrollment.csv")
        os.makedirs(os.path.dirname(csv_path), exist_ok=True)
        if os.path.exists(csv_path):
            df=pd.read_csv(csv_path)
        else:
            df=pd.DataFrame(columns=['Name', 'Roll Number'])
        new_row = pd.DataFrame([{'Name': name, 'Roll Number': roll_no}])
        df = pd.concat([df, new_row], ignore_index=True)
        df.to_csv(csv_path,index=False)
        return

    ######## Entering the required details#################
    path=input_information()

    os.makedirs(path, exist_ok=True)   ##Creating the path
    #########################Joining the paths#######################

    pic_no=0

    #####################Loading the harcascade classifier#################
    fa=cv2.CascadeClassifier(resource_path('FaceDetection/faces.xml'))
    cap=cv2.VideoCapture(0)

    ret=True

    while ret:
        ret,frame=cap.read()
        #######Detecting the Faces##################
        frame=cv2.flip(frame,1)
        gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        faces=fa.detectMultiScale(gray,1.3,5)

        #
        for (x,y,w,h) in faces:
            cropped=frame[y:y+h,x:x+w]
            cv2.rectangle(frame,(x,y),(x+w,y+h),(255,0,0),2,cv2.LINE_AA)
            #face_aligned = face_aligner.align(frame, frame_gray, face)
            pic_no=pic_no+1
            cv2.imwrite(path+'/'+str(pic_no)+'.jpg',cropped)
        cv2.imshow('frame',frame)
        cv2.waitKey(100)

        if( (pic_no>30) | (0XFF==ord('a'))):
            break

    cap.release()
    cv2.destroyAllWindows()
    return
