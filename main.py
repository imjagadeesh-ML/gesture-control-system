import cv2
import time
import config
import pyautogui
import numpy as np
import math
import webbrowser
try:
    import screen_brightness_control as sbc
except ImportError:
    sbc = None
from hand_tracking_module import HandDetector

class GestureController:
    def __init__(self):
        # 1. Hardware & Tracking Setup
        self.detector = HandDetector(maxHands=2, detectionCon=0.8, trackCon=0.8)
        self.cap = cv2.VideoCapture(0)
        self.wScr, self.hScr = pyautogui.size()
        
        # 2. EMA Smoothing & Velocity
        self.currX, self.currY = 0, 0
        self.prevX, self.prevY = 0, 0
        self.prev_time = 0
        
        # 3. Gesture History & Buffers
        self.last_gestures = {"Left": [0,0,0,0,0], "Right": [0,0,0,0,0]}
        self.notifs = [] # Store notifications {text, time, color}
        self.pulses = [] # Store click pulses {pos, time, color}
        self.confidences = {"Left": 0.0, "Right": 0.0}
        
        # 4. Timer/State Management
        self.timers = {
            "fist": 0, "high_five": 0, "media": 0,
            "win_cooldown": 0, "swipe_cooldown": 0, "adj_last": 0,
            "tab_swipe": 0, "click_last": 0, "right_click": 0
        }
        self.flags = {
            "toggle_applied": False, "launch_applied": False,
            "media_applied": False, "alt_held": False,
            "dragging": False
        }
        self.history = {
            "scroll_y": 0, "win_y": 0, "swipe": [], "tab_swipe": [],
            "laser_trail": [], "dial_start_angle": None
        }

    def notify(self, text, color=(0, 255, 0), pos=None):
        """Add notification and optional pulse effect"""
        self.notifs.append({"text": text, "time": time.time(), "color": color})
        if len(self.notifs) > 3: self.notifs.pop(0)
        if pos: self.pulses.append({"pos": pos, "time": time.time(), "color": color})

    def draw_hud(self, img, left_gesture, right_gesture):
        h, w, _ = img.shape
        # Top Bar
        cv2.rectangle(img, (0,0), (w, 45), (40, 40, 40), cv2.FILLED)
        cv2.line(img, (0, 45), (w, 45), (100, 100, 100), 1)
        
        status_color = (0, 255, 0) if config.SYSTEM_ENABLED else (0, 0, 255)
        cv2.putText(img, f"SYSTEM: {'ACTIVE' if config.SYSTEM_ENABLED else 'PAUSED'}", (20, 30), 0, 0.6, status_color, 2)
        
        for label, conf in self.confidences.items():
            if conf > 0:
                x_start = w//2 - 150 if label == "Left" else w//2 + 50
                bar_w = int(100 * conf)
                bar_color = (0, 255, 0) if conf > 0.8 else (0, 255, 255) if conf > 0.6 else (0, 0, 255)
                cv2.rectangle(img, (x_start, 35), (x_start + 100, 40), (60, 60, 60), cv2.FILLED)
                cv2.rectangle(img, (x_start, 35), (x_start + bar_w, 40), bar_color, cv2.FILLED)
                gesture = left_gesture if label == "Left" else right_gesture
                cv2.putText(img, f"{label}: {gesture if gesture else 'IDLE'}", (x_start, 25), 0, 0.4, (255, 255, 255), 1)

        now = time.time()
        for pulse in list(self.pulses):
            elapsed = now - pulse["time"]
            if elapsed < 0.5:
                radius = int(10 + (elapsed * 100))
                cv2.circle(img, pulse["pos"], radius, pulse["color"], max(1, 3 - int(elapsed*6)))
                for angle in range(0, 360, 45):
                    rad = math.radians(angle)
                    px = int(pulse["pos"][0] + (radius * 1.2) * math.cos(rad))
                    py = int(pulse["pos"][1] + (radius * 1.2) * math.sin(rad))
                    cv2.circle(img, (px, py), 2, pulse["color"], cv2.FILLED)
            else: self.pulses.remove(pulse)

        for i, note in enumerate(self.notifs):
            if now - note["time"] < 1.5:
                y_pos = 80 + (i * 30)
                cv2.putText(img, f">> {note['text']}", (20, y_pos), 0, 0.7, note["color"], 2)
            else: self.notifs.remove(note)

    def get_stable_fingers(self, current_fingers, label):
        if current_fingers == self.last_gestures[label]: return current_fingers
        self.last_gestures[label] = current_fingers
        return None

    def handle_cursor(self, img, lmList, fingers):
        if fingers[1] == 1 and fingers[2] == 0:
            hCam, wCam, _ = img.shape
            x1, y1 = lmList[8][1:]
            
            targetX = np.interp(x1, (0, wCam), (0, self.wScr))
            targetY = np.interp(y1, (0, hCam), (0, self.hScr))
            
            dist = math.hypot(targetX - self.currX, targetY - self.currY)
            alpha = np.interp(dist, (0, 50), (0.1, 0.7))
            
            self.currX = (alpha * targetX) + ((1 - alpha) * self.currX)
            self.currY = (alpha * targetY) + ((1 - alpha) * self.currY)
            
            move_multiplier = config.SNAP_MULTIPLIER if dist < config.SNAP_VELOCITY_THRESHOLD else 1.0
            
            if dist > config.CURSOR_DEADZONE:
                if config.ALLOWED_ACTIONS["MOVE_CURSOR"] and config.SYSTEM_ENABLED:
                    realX = self.wScr - self.currX
                    pyautogui.moveTo(realX, self.currY)
                    color = (0, 255, 255) if move_multiplier < 1.0 else (0, 255, 0)
                    cv2.circle(img, (x1, y1), 8, color, cv2.FILLED)
                    if move_multiplier < 1.0:
                        cv2.putText(img, "SNAP", (x1+10, y1-10), 0, 0.4, (0,255,255), 1)

            self.prevX, self.prevY = self.currX, self.currY

    def handle_clicks(self, img, lmList, fingers):
        if not config.SYSTEM_ENABLED: return
        now = time.time()
        x1, y1 = lmList[8][1:]

        # 1. NEW DRAG & DROP: Thumb + Index + Middle Pinch
        if fingers[0] == 1 and fingers[1] == 1 and fingers[2] == 1:
            tx, ty = lmList[4][1:]; x2, y2 = lmList[12][1:]
            d_tm = math.hypot(x2 - tx, y2 - ty) # Thumb to Middle
            d_ti = math.hypot(x1 - tx, y1 - ty) # Thumb to Index
            
            cv2.line(img, (tx, ty), (x1, y1), (255, 0, 255), 2)
            cv2.line(img, (tx, ty), (x2, y2), (255, 0, 255), 2)

            if d_tm < 60 and d_ti < 60:
                if not self.flags["dragging"]:
                    pyautogui.mouseDown(); self.flags["dragging"] = True
                    self.notify("GRABBED", (255, 0, 255), pos=(tx, ty))
                cv2.circle(img, (tx, ty), 15, (255, 0, 255), 2)
        elif self.flags["dragging"]:
            pyautogui.mouseUp(); self.flags["dragging"] = False
            self.notify("DROPPED", (0, 255, 0), pos=(x1, y1))

        # 2. LEFT CLICK: Index + Middle Pinch (NO THUMB)
        if fingers[0] == 0 and fingers[1] == 1 and fingers[2] == 1:
            if now - self.timers["click_last"] > config.CLICK_COOLDOWN:
                x2, y2 = lmList[12][1:]; dist = math.hypot(x2 - x1, y2 - y1)
                cv2.line(img, (x1, y1), (x2, y2), (255, 0, 255), 2)
                if dist < config.CLICK_DISTANCE_THRESHOLD:
                    pyautogui.click(); self.notify("LEFT CLICK", (0, 255, 0), pos=(x1, y1))
                    self.timers["click_last"] = now
        
        # 3. RIGHT CLICK: Thumb + Middle Pinch (NO INDEX)
        if fingers[0] == 1 and fingers[1] == 0 and fingers[2] == 1:
             tx, ty = lmList[4][1:]; mx, my = lmList[12][1:]; dist = math.hypot(mx - tx, my - ty)
             cv2.line(img, (tx, ty), (mx, my), (0, 255, 255), 2)
             if dist < 60 and now - self.timers["right_click"] > config.CLICK_COOLDOWN:
                 pyautogui.rightClick(); self.notify("RIGHT CLICK", (0, 255, 0), pos=(mx, my))
                 self.timers["right_click"] = now

    def handle_scroll(self, img, lmList, fingers):
        if fingers[2] == 1 and fingers[1] == 0 and fingers[3] == 0 and fingers[4] == 0:
            y_curr = lmList[12][2]
            if self.history["scroll_y"] == 0: self.history["scroll_y"] = y_curr
            delta = self.history["scroll_y"] - y_curr
            if abs(delta) > 5 and config.SYSTEM_ENABLED:
                pyautogui.scroll(int(delta * config.SCROLL_SENSITIVITY))
                self.notify("SCROLLING", (255, 255, 0))
            self.history["scroll_y"] = y_curr
        else: self.history["scroll_y"] = 0

    def handle_navigation(self, img, lmList, fingers):
        if fingers[1] == 1 and fingers[2] == 1 and fingers[0] == 0 and time.time() > self.timers["swipe_cooldown"]:
            x_curr = lmList[8][1]; self.history["swipe"].append((x_curr, time.time()))
            if len(self.history["swipe"]) > 10: self.history["swipe"].pop(0)
            if len(self.history["swipe"]) >= 5:
                dx = self.history["swipe"][-1][0] - self.history["swipe"][0][0]
                if abs(dx) > 150:
                    key = 'browserback' if dx > 0 else 'browserforward'
                    pyautogui.press(key); self.timers["swipe_cooldown"] = time.time() + 0.8
                    self.notify(f"NAV {key.replace('browser','').upper()}")
        else: self.history["swipe"] = []

    def handle_laser_pointer(self, img, lmList, fingers):
        if fingers[1] == 1 and fingers[2] == 1 and fingers[3] == 1 and fingers[4] == 0:
            x1, y1 = lmList[8][1:]
            self.history["laser_trail"].append(((x1, y1), time.time()))
            now = time.time()
            for pos, t in list(self.history["laser_trail"]):
                if now - t < 0.8:
                    alpha = 1 - ((now - t) / 0.8)
                    cv2.circle(img, pos, int(6 * alpha), config.LASER_COLOR, cv2.FILLED)
                else: self.history["laser_trail"].remove((pos, t))
            cv2.circle(img, (x1, y1), 10, config.LASER_COLOR, 2)
        else: self.history["laser_trail"] = []

    def handle_workspace_switch(self, img, lmList, fingers):
        if fingers == [1, 1, 1, 1, 1] and time.time() > self.timers["swipe_cooldown"]:
            x_curr = lmList[9][1]; self.history["swipe"].append((x_curr, time.time()))
            if len(self.history["swipe"]) > 10: self.history["swipe"].pop(0)
            if len(self.history["swipe"]) >= 5:
                dx = self.history["swipe"][-1][0] - self.history["swipe"][0][0]
                if abs(dx) > 150:
                    key = 'right' if dx > 150 else 'left'
                    pyautogui.hotkey('ctrl', 'win', key)
                    self.notify(f"{key.upper()} DESKTOP", (255, 100, 0))
                    self.timers["swipe_cooldown"] = time.time() + 0.8

    def handle_adjustments(self, img, lmList, fingers):
        if fingers[0] == 1 and fingers[1] == 1:
            x1, y1 = lmList[4][1:]; x2, y2 = lmList[8][1:]; dist = math.hypot(x2-x1, y2-y1); now = time.time()
            if now - self.timers["adj_last"] > config.MEDIA_CONTROL_COOLDOWN:
                if fingers[2] == 1 and fingers[3] == 0:
                    xw, yw = lmList[0][1], lmList[0][2]; xm, ym = lmList[9][1], lmList[9][2]
                    angle = math.degrees(math.atan2(yw - ym, xm - xw))
                    if self.history["dial_start_angle"] is None: self.history["dial_start_angle"] = angle
                    diff = angle - self.history["dial_start_angle"]
                    if abs(diff) > 20:
                        pyautogui.press('volumeup' if diff > 0 else 'volumedown'); self.notify("VOLUME", color=(0, 255, 255))
                        self.history["dial_start_angle"] = angle
                    elif dist > 120 or dist < 60:
                        pyautogui.press('volumeup' if dist > 120 else 'volumedown'); self.notify("VOLUME")
                elif fingers[4] == 1:
                    if sbc:
                        ch = 10 if dist > 120 else -10 if dist < 60 else 0
                        if ch: sbc.set_brightness(np.clip(sbc.get_brightness()[0]+ch,0,100)); self.notify("BRIGHTNESS")
                elif fingers[2] == 0:
                    key = '+' if dist > 120 else '-' if dist < 60 else None
                    if key: pyautogui.hotkey('ctrl', key); self.notify("ZOOM")
                self.timers["adj_last"] = now
            cv2.line(img, (x1, y1), (x2, y2), (255, 0, 255), 2)
        else: self.history["dial_start_angle"] = None

    def handle_media_play(self, img, active):
        if active:
            if self.timers["media"] == 0: self.timers["media"] = time.time()
            if time.time() - self.timers["media"] > 1.2 and not self.flags["media_applied"]:
                pyautogui.press('playpause'); self.flags["media_applied"] = True; self.notify("PLAY/PAUSE")
        else: self.timers["media"] = 0; self.flags["media_applied"] = False

    def handle_windows(self, img, lmList, fingers, is_high_five):
        h, w, _ = img.shape
        if fingers == [0, 1, 1, 1, 1]:
            if not self.flags["alt_held"]: pyautogui.keyDown('alt'); pyautogui.press('tab'); self.flags["alt_held"] = True
        elif self.flags["alt_held"] and fingers != [0, 1, 1, 1, 1]: pyautogui.keyUp('alt'); self.flags["alt_held"] = False
        if fingers == [0, 1, 1, 1, 0] and time.time() > self.timers["win_cooldown"]:
            pyautogui.hotkey('win', 'tab'); self.timers["win_cooldown"] = time.time() + 1.2; self.notify("TASK VIEW")
        if is_high_five:
            y_curr = lmList[9][2]; elapsed = time.time() - self.timers["high_five"]
            if elapsed < 2.0:
                progress = elapsed / 2.0
                cv2.ellipse(img, (w//2, 100), (30, 30), -90, 0, progress*360, (0, 255, 0), 3)
            if elapsed > 2.0 and not self.flags["launch_applied"]: webbrowser.open("https://google.com"); self.flags["launch_applied"] = True

    def handle_kill_switch_global(self, img, is_fist):
        h, w, _ = img.shape
        if is_fist:
            if self.timers["fist"] == 0: self.timers["fist"] = time.time()
            elapsed = time.time() - self.timers["fist"]; thresh, exit_t = config.KILL_SWITCH_THRESHOLD, config.KILL_SWITCH_THRESHOLD + 3.0
            if elapsed <= thresh: cv2.putText(img, f"TOGGLE: {int(thresh-elapsed)+1}", (20, h-50), 0, 1, (0,0,255), 3)
            elif elapsed <= exit_t:
                if not self.flags["toggle_applied"]: config.SYSTEM_ENABLED = not config.SYSTEM_ENABLED; self.flags["toggle_applied"] = True; self.notify("SYSTEM TOGGLED")
                cv2.putText(img, f"EXITING IN: {int(exit_t-elapsed)+1}", (20, h-50), 0, 1, (0,0,255), 3)
                cv2.ellipse(img, (250, h-60), (20, 20), -90, 0, ((elapsed-thresh)/3)*360, (0,0,255), 2)
            else: return True
        else: self.timers["fist"] = 0; self.flags["toggle_applied"] = False
        return False

    def run(self):
        while self.cap.isOpened():
            success, img = self.cap.read()
            if not success: break
            img = self.detector.findHands(img)
            h, w, _ = img.shape; self.confidences = {"Left": 0.0, "Right": 0.0}
            any_fist, any_high_five, any_media = False, False, False
            left_gest, right_gest = None, None

            for handNo in range(min(2, len(self.detector.results.hand_landmarks) if self.detector.results and self.detector.results.hand_landmarks else 0)):
                lmList, label = self.detector.findPosition(img, handNo=handNo, draw=False)
                if lmList:
                    self.confidences[label] = self.detector.results.handedness[handNo][0].score
                    cv2.putText(img, label.upper(), (lmList[0][1], lmList[0][2]-30), 0, 0.7, (255,255,255), 2)
                    raw_fingers = self.detector.fingersUp(lmList, label, handNo=handNo)
                    fingers = self.get_stable_fingers(raw_fingers, label)
                    if fingers:
                        if label == "Right" and config.SYSTEM_ENABLED:
                            right_gest = "READY"
                            self.handle_cursor(img, lmList, fingers)
                            self.handle_clicks(img, lmList, fingers)
                            self.handle_scroll(img, lmList, fingers)
                            self.handle_navigation(img, lmList, fingers)
                            self.handle_laser_pointer(img, lmList, fingers)
                        elif label == "Left":
                            left_gest = "READY"
                            if fingers == [0,0,0,0,0]: any_fist = True; left_gest = "FIST"
                            if fingers == [1,1,1,1,1]: any_high_five = True; left_gest = "SCANNING"
                            if fingers == [1,0,0,0,1]: any_media = True; left_gest = "MEDIA"
                            if config.SYSTEM_ENABLED:
                                self.handle_adjustments(img, lmList, fingers)
                                self.handle_windows(img, lmList, fingers, fingers == [1,1,1,1,1])
                                self.handle_workspace_switch(img, lmList, fingers)

            if self.handle_kill_switch_global(img, any_fist): break
            self.handle_media_play(img, any_media); self.draw_hud(img, left_gest, right_gest)
            cv2.imshow("Dual-Hand Gesture Pro v4.5", img)
            if cv2.waitKey(1) & 0xFF == ord('q'): break
        self.cap.release(); cv2.destroyAllWindows()

if __name__ == "__main__":
    controller = GestureController(); controller.run()
