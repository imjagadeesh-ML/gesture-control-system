import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import time
import numpy as np
import os
import math

class HandDetector():
    def __init__(self, mode=False, maxHands=2, detectionCon=0.8, trackCon=0.8):
        # MediaPipe Tasks setup
        # Use absolute path for the model file
        model_path = os.path.join(os.path.dirname(__file__), 'hand_landmarker.task')
        base_options = python.BaseOptions(model_asset_path=model_path)
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_hands=maxHands,
            min_hand_detection_confidence=detectionCon,
            min_hand_presence_confidence=trackCon,
            min_tracking_confidence=trackCon
        )
        self.detector = vision.HandLandmarker.create_from_options(options)
        self.results = None
        self.lmList = []
        self.tipIds = [4, 8, 12, 16, 20]

    def findHands(self, img, draw=True):
        # Convert image to MediaPipe Image object
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=img_rgb)
        
        # Get frame timestamp (milliseconds)
        timestamp = int(time.time() * 1000)
        
        # Process the image
        self.results = self.detector.detect_for_video(mp_image, timestamp)

        if self.results.hand_landmarks:
            for hand_lms in self.results.hand_landmarks:
                if draw:
                    # Draw landmarks manually since solutions.drawing_utils might be missing
                    h, w, _ = img.shape
                    for lm in hand_lms:
                        cx, cy = int(lm.x * w), int(lm.y * h)
                        cv2.circle(img, (cx, cy), 5, (255, 0, 255), cv2.FILLED)
                    
                    # Draw connections (simplified)
                    connections = [
                        (0, 1), (1, 2), (2, 3), (3, 4), # Thumb
                        (0, 5), (5, 6), (6, 7), (7, 8), # Index
                        (0, 9), (9, 10), (10, 11), (11, 12), # Middle
                        (0, 13), (13, 14), (14, 15), (15, 16), # Ring
                        (0, 17), (17, 18), (18, 19), (19, 20), # Pinky
                        (5, 9), (9, 13), (13, 17) # Palm
                    ]
                    for start, end in connections:
                        p1 = hand_lms[start]
                        p2 = hand_lms[end]
                        cv2.line(img, (int(p1.x * w), int(p1.y * h)), 
                                 (int(p2.x * w), int(p2.y * h)), (255, 0, 255), 2)
        return img

    def findPosition(self, img, handNo=0, draw=True):
        self.lmList = []
        hand_label = None
        if self.results and self.results.hand_landmarks:
            if handNo < len(self.results.hand_landmarks):
                myHand = self.results.hand_landmarks[handNo]
                # MediaPipe gives labels like "Left" or "Right"
                if self.results.handedness:
                    hand_label = self.results.handedness[handNo][0].category_name
                
                h, w, _ = img.shape
                for id, lm in enumerate(myHand):
                    cx, cy = int(lm.x * w), int(lm.y * h)
                    self.lmList.append([id, cx, cy])
                    if draw:
                        cv2.circle(img, (cx, cy), 5, (255, 0, 255), cv2.FILLED)
        return self.lmList, hand_label

    def fingersUp(self, lmList, hand_label, handNo=0):
        fingers = []
        if len(lmList) != 0:
            # 1. Thumb State: Use distance-based logic (very stable)
            # Distance from tip(4) to pinky base(17) vs MCP(2) to pinky base(17)
            d_tip = math.hypot(lmList[4][1] - lmList[17][1], lmList[4][2] - lmList[17][2])
            d_joint = math.hypot(lmList[2][1] - lmList[17][1], lmList[2][2] - lmList[17][2])
            fingers.append(1 if d_tip > d_joint else 0)

            # 2. 4 Fingers State: Combine Y-coord, Distance, and Z-axis logic
            for id in range(1, 5):
                tip_id = self.tipIds[id]
                # Tip must be higher (lower Y) than MCP and PIP joints
                tip_y = lmList[tip_id][2]
                pip_y = lmList[tip_id - 2][2]
                mcp_y = lmList[tip_id - 3][2]
                
                # Distance Tracking (Tip should be further from wrist than PIP)
                d_tip = math.hypot(lmList[tip_id][1] - lmList[0][1], lmList[tip_id][2] - lmList[0][2])
                d_pip = math.hypot(lmList[tip_id-2][1] - lmList[0][1], lmList[tip_id-2][2] - lmList[0][2])
                
                # Z-Axis Validation (Is the tip closer to the camera than the PIP?)
                # In MediaPipe, more negative Z means closer to camera
                # We use this as a tie-breaker for ambiguous flattened-hand gestures
                tip_z = 0
                pip_z = 0
                if self.results and self.results.hand_landmarks and handNo < len(self.results.hand_landmarks):
                    tip_z = self.results.hand_landmarks[handNo][tip_id].z
                    pip_z = self.results.hand_landmarks[handNo][tip_id - 2].z
                
                is_up = False
                if tip_y < pip_y and tip_y < mcp_y and d_tip > d_pip:
                    is_up = True
                
                # If ambiguity exists (e.g. hand far away), check Z-axis
                if not is_up and tip_z < pip_z - 0.05: # Threshold of 0.05 for depth
                    is_up = True
                    
                fingers.append(1 if is_up else 0)
        return fingers

def main():
    cap = cv2.VideoCapture(0)
    detector = HandDetector()
    prev_time = 0
    while True:
        success, img = cap.read()
        if not success: break
        
        img = detector.findHands(img)
        lmList, label = detector.findPosition(img)
        if len(lmList) != 0:
            fingers = detector.fingersUp(lmList, label)
            print(fingers)

        curr_time = time.time()
        fps = 1 / (curr_time - prev_time)
        prev_time = curr_time
        cv2.putText(img, str(int(fps)), (10, 70), cv2.FONT_HERSHEY_PLAIN, 3, (255, 0, 255), 3)
        cv2.imshow("Image", img)
        if cv2.waitKey(1) & 0xFF == ord('q'): break
    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
