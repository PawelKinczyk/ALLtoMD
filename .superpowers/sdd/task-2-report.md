# Task 2: Status Column + Smooth Progress Bar

## Changes Made

**File modified:** `app/tabs/progress_tab.py`

### 1. Status Column (COL_STATUS = 6)
- Added `COL_STATUS = 6` constant alongside existing column constants
- Added "Status" header to the tree view (`setHeaderLabels`)
- Set column width to 50px
- Initialized with empty string `""` in both `set_summary()` and `add_item()`
- Updated `update_item_status()` to write status symbols to COL_STATUS:
  - `"ok"` -> ✓ (green, `#00cc44`)
  - `"error"` -> ✗ (red, `#ff4444`)
  - `"skipped"` -> ⏳ (blue, `#2196f3`)

### 2. Smooth Progress Bar Animation
- Imported `QPropertyAnimation` from `PyQt6.QtCore`
- Created `self._progress_anim` in `_build_ui()` targeting the progress bar's `value` property with 300ms duration
- Modified `update_progress()` to use animation: stops any running animation, then starts a new one from current value to target value, giving smooth 300ms transitions when the progress advances

## Verification
- The status column appears in the file tree as the rightmost column
- Progress bar transitions smoothly during conversion
