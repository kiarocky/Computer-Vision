import numpy as np
import cv2
import glob
import matplotlib.pyplot as plt
#%matplotlib qt
#%matplotlib inline

objp = np.zeros((6*8,3), np.float32)
#print ("objp\n", objp)
objp[:,:2] = np.mgrid[0:8, 0:6].T.reshape(-1,2)
#print ("\n np.mgrid\n",np.mgrid[0:8, 0:6],"\n np.mgrid.T\n",np.mgrid[0:8, 0:6].T,"\n Reshape \n", objp)

# Arrays to store object points and image points from all the images.
objpoints = [] # 3d points in real world space
imgpoints = [] # 2d points in image plane.

# Make a list of calibration images
#images = glob.glob('calibration_wide/GOPR*.jpg')
images = glob.glob('Kia/IMG_*.jpg')
#print ("\n Images: ",images)

#f, (ax1) = plt.subplots(1, figsize=(10,10))
#f, (ax2) = plt.subplots(1, figsize=(10,10))


# Step through the list and search for chessboard corners
for idx, fname in enumerate(images):
#    print ("\n", idx,"--", fname,"--",enumerate(images))
    img = cv2.imread(fname)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#    cv2.imshow('img', img)
#    cv2.waitKey(1000)
#    cv2.imshow('gray', gray)
#    cv2.waitKey(1000)

    f, (ax1, ax2) = plt.subplots(1, 2, figsize=(20,10))
    ax1.imshow(img)
    ax1.set_title('Original Image', fontsize=30)
    ax2.imshow(gray, cmap='gray')
    ax2.set_title('Gray Image', fontsize=30)
    # Find the chessboard corners
    ret, corners = cv2.findChessboardCorners(gray, (8,6), None)
#    print ("\n -----------------------------------------\n", ret,' -- ', corners)

    # If found, add object points, image points
    if ret == True:
        objpoints.append(objp)
        imgpoints.append(corners)

        # Draw and display the corners
        cv2.drawChessboardCorners(img, (8,6), corners, ret)
        write_name = 'corners_found'+str(idx)+'.jpg'
        cv2.imwrite(write_name, img)
#        cv2.imshow('img', img)
#        cv2.waitKey(500)
        f, (ax3) = plt.subplots(1, figsize=(20,20))
        ax3.imshow(img)
        ax3.set_title(write_name+' Corners', fontsize=30)
      
        
cv2.destroyAllWindows()