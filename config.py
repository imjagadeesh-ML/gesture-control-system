# System Configuration & Safety Whitelist

# Status: Enabled / Disabled
SYSTEM_ENABLED = True

# Safety Logic: Fist gesture held for 3 seconds triggers toggle, 7s triggers exit
KILL_SWITCH_ACTIVE = False
KILL_SWITCH_THRESHOLD = 4.0

# Action Whitelist
ALLOWED_ACTIONS = {
    "MOVE_CURSOR": True,
    "LEFT_CLICK": True,
    "RIGHT_CLICK": True,
    "SCROLL": True,
    "NAV_BACK": True,
    "NAV_FORWARD": True,
    "OPEN_BROWSER": True,
    "OPEN_EXPLORER": True,
    "OPEN_MEDIA_PLAYER": True
}

# Blocked Actions
BLOCKED_ACTIONS = [
    "FILE_READ",
    "FILE_WRITE",
    "DELETE_FILE",
    "ADMIN_COMMANDS"
]

# Smoothing & Velocity
EMA_ALPHA = 0.3         
MOUSE_ACCEL = 1.8       
CURSOR_DEADZONE = 5     
SNAP_VELOCITY_THRESHOLD = 5 
SNAP_MULTIPLIER = 0.4       

# Gesture Thresholds
CLICK_DISTANCE_THRESHOLD = 40  
CLICK_COOLDOWN = 0.4           
SCROLL_SENSITIVITY = 18        
MEDIA_CONTROL_COOLDOWN = 0.5   
DIAL_SENSITIVITY = 1.5         
LASER_COLOR = (0, 0, 255)      
