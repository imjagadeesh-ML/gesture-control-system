# 🖐️ Dual-Hand Gesture Control v4.0

The ultimate hands-free PC experience. Controls are now divided between your Left and Right hands for maximum comfort and multitasking.

## 🚀 Quick Start
1. **Install Dependencies:**
   ```bash
   pip install opencv-python mediapipe pyautogui numpy screen-brightness-control
   ```
2. **Run the System:**
   ```bash
   python main.py
   ```

## 🎮 Hand Roles

### 👉 RIGHT HAND: Navigation & Mouse
Your Right Hand acts as the primary pointer and precision navigator.

| Action | Gesture | Description |
| :--- | :--- | :--- |
| **Move Cursor** | **Index Finger Up** | Moves the mouse smoothly using full camera space. |
| **Left Click** | **Index + Middle Pinch** | Pinch your fingertips together to click. |
| **Scroll** | **Middle Finger Up** | Move hand **Up/Down** to scroll. |
| **Browser Next/Back**| **Index + Mid Swipe** | Quick horizontal flick (Left = Next, Right = Back). |

---

### 👈 LEFT HAND: System & Media
Your Left Hand manages your PC's environment and background tasks.

| Action | Modifier Finger | How to perform |
| :--- | :--- | :--- |
| **Volume +/-** | **Middle Finger UP** | Pinch/Spread **Thumb + Index**. |
| **Brightness +/-** | **Pinky Finger UP** | Pinch/Spread **Thumb + Index**. |
| **Zoom In/Out** | **All others DOWN** | Pinch/Spread **Thumb + Index**. |
| **Alt + Tab** | **4 Fingers Up** | Hold to view, drop to select. |
| **Max/Minimize** | **High Five Flick** | Flick **Up** (Maximize) or **Down** (Minimize). |
| **Play/Pause** | **Thumb + Pinkie** | Use the "Phone" hand shape for 1 second. |
| **Safe Mode** | **Fist (3s)** | Toggles all tracking OFF/ON. |
| **Exit** | **Fist (6s)** | Shuts down the program. |

## 🧠 Smart Features
- **Multi-Hand Tracking:** Both hands can work at the same time! You can move the mouse with your right hand while adjusting volume with your left.
- **Handedness Detection:** The system automatically knows which hand is which.
- **Advanced Smoothing:** Moving average filter removes all hand jitter for a professional feel.
