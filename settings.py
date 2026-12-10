"""
Central configuration settings for TITAN: Deep Dive.

All window dimensions, frame rate, grid geometry, colour palette,
font sizes, and default resource constants are defined here so they
can be imported consistently across modules without duplication.
"""

# ---------------------------------------------------------------------------
# Window and Display Settings
# ---------------------------------------------------------------------------
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 800
WINDOW_TITLE = "TITAN: DEEP DIVE"
SUBTITLE_TEXT = "UNDERWATER RESCUE AND SURVIVAL"
FPS = 60

# ---------------------------------------------------------------------------
# Layout and Map Area Geometry
# Reserve space at the top for the title header and on the right for future
# HUD and information panels.
# ---------------------------------------------------------------------------
UI_PADDING = 20
HEADER_TOP_MARGIN = 16
HEADER_HEIGHT = 72
HEADER_MAP_GAP = 16
BOTTOM_MARGIN = 16
HUD_PANEL_WIDTH = 260

# Available rectangular space dedicated to the underwater grid map
AVAILABLE_MAP_WIDTH = WINDOW_WIDTH - HUD_PANEL_WIDTH - (UI_PADDING * 3)
AVAILABLE_MAP_HEIGHT = (
    WINDOW_HEIGHT - HEADER_TOP_MARGIN - HEADER_HEIGHT - HEADER_MAP_GAP - BOTTOM_MARGIN
)

# ---------------------------------------------------------------------------
# Grid Settings
# ---------------------------------------------------------------------------
GRID_CELL_SIZE = 40
GRID_COLUMNS = AVAILABLE_MAP_WIDTH // GRID_CELL_SIZE
GRID_ROWS = AVAILABLE_MAP_HEIGHT // GRID_CELL_SIZE

# Exact map pixel dimensions aligned to square grid cells
MAP_WIDTH = GRID_COLUMNS * GRID_CELL_SIZE
MAP_HEIGHT = GRID_ROWS * GRID_CELL_SIZE
MAP_X = UI_PADDING
MAP_Y = HEADER_TOP_MARGIN + HEADER_HEIGHT + HEADER_MAP_GAP

# Reserved future HUD panel position (to the right of the map area)
HUD_X = MAP_X + MAP_WIDTH + UI_PADDING
HUD_Y = MAP_Y
HUD_HEIGHT = MAP_HEIGHT

# ---------------------------------------------------------------------------
# Colour Palette (RGB)
# ---------------------------------------------------------------------------
BACKGROUND_COLOR = (6, 16, 32)       # Deep navy outer background
WATER_COLOR = (10, 30, 58)           # Dark underwater trench water
WATER_DEEP_COLOR = (8, 24, 48)       # Subtle deeper water panel tone
GRID_LINE_COLOR = (24, 60, 96)       # Subtle blue grid lines
PANEL_BG_COLOR = (9, 22, 42)         # Reserved HUD / header surface
BORDER_COLOR = (36, 88, 132)         # Clean border highlight
TEXT_COLOR = (224, 240, 255)         # Crisp light-blue white text
SUBTEXT_COLOR = (135, 178, 214)      # Muted secondary label text
ACCENT_COLOR = (56, 189, 248)        # Cyan-blue underwater accent

# ---------------------------------------------------------------------------
# Official TITAN Shared UI Colour Palette & Typography Standard
# ---------------------------------------------------------------------------
UI_TITLE_TEXT = (220, 235, 232)      # #DCEBE8 - Ice Mist (main headings, level titles)
UI_PRIMARY_TEXT = (220, 235, 232)    # #DCEBE8 - Ice Mist (primary labels, button text)
UI_BODY_TEXT = (183, 210, 203)       # #B7D2CB - Pale Seafoam (descriptions, subtitles, hints)
UI_SECONDARY_TEXT = (183, 210, 203)  # #B7D2CB - Pale Seafoam (supporting info, secondary text)
UI_HOVER_ACCENT = (104, 183, 167)    # #68B7A7 - Sea-Glass Teal (hover, focus, selected, badges)
UI_HOVER_GLOW = (104, 183, 167)      # #68B7A7 - Soft low-opacity hover/focus glow
UI_MUTED_BORDER = (110, 124, 128)    # #6E7C80 - Ocean Slate (normal card & button borders)
UI_LOCKED = (110, 124, 128)          # #6E7C80 - Ocean Slate (locked status & disabled controls)
UI_PANEL = (28, 58, 74)              # #1C3A4A - Deep Teal (transparent cards, panels, buttons)

# ---------------------------------------------------------------------------
# Typography / Font Settings
# ---------------------------------------------------------------------------
FONT_FAMILY = "consolas"
TITLE_FONT_SIZE = 26
SUBTITLE_FONT_SIZE = 14
HEADER_TEXT_GAP = 4
HEADER_INFO_FONT_SIZE = 14
BODY_FONT_SIZE = 16

# ---------------------------------------------------------------------------
# Default Resource Values (for future stages)
# ---------------------------------------------------------------------------
DEFAULT_HEALTH = 100
DEFAULT_OXYGEN = 100
DEFAULT_BATTERY = 100
DEFAULT_SONAR_RANGE = 4
