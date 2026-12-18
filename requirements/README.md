# Apex EV Motors — Real-Time EV Manufacturing Operations Management System

**Hackathon:** IT HAPPENS @ RAALE #18  
**Integrated 3-Member Team Build:** Member 1 (Bootstrap 5 Frontend) + Member 2 (Flask + SQLite Backend) + Member 3 (WOW Demo, Suppliers, Shifts & Testing)

---

## Project Structure

```text
Apex-EV-Motors/
├── index.html          # Bootstrap 5 dark-mode operations dashboard
├── app.py              # Python Flask REST API + SQLite auto-seeder
├── inventory.db        # Created automatically when app.py starts
├── requirements.txt    # Flask & flask-cors
├── README.md           # Run instructions & WOW demo guide
└── static/
    ├── style.css       # Custom dark EV telemetry & flashing alert styles
    └── script.js       # Fetch API integration, filters & live DOM updates
```

---

## How to Run

1. **Ensure Python 3 is installed** (`python --version`).  
   *(If on a fresh Windows PC with only the Windows Store stub, install Python 3.12+ from https://www.python.org/downloads/ and check **"Add python.exe to PATH"**.)*
2. **Install dependencies:**
   ```bash
   cd Apex-EV-Motors
   pip install -r requirements.txt
   ```
3. **Start the Flask + SQLite server:**
   ```bash
   python app.py
   ```
   `inventory.db` is created and seeded automatically on first launch with:
   - **Battery Packs (`BAT-48V-30A`)**: `20` packs (Minimum: `10`)
   - **Brushless Motors (`MTR-BLDC-3KW`)**: `15` units (Minimum: `8`)
   - **Chassis Frames (`CHS-ALU-S1`)**: `25` frames (Minimum: `10`)
   - Plus Tier-1 Supplier Shipments (`SHP-904`, `SHP-905`, `SHP-906`), 4 Shift Operators, and Activity Log.
4. **Open the Dashboard:**  
   Visit `http://127.0.0.1:5000/` in your browser.

---

## API Endpoints Implemented

- `GET /api/inventory` — Returns live components, summary metrics, active alerts, shipments, worker shifts, batches, and activity log.
- `POST /api/stock` — Body `{"id": 1, "change": 1 | -1}`. Validates `new_qty >= 0` (rejects negative stock with `400`), saves to `inventory.db`, and returns updated state.
- `POST /api/batch` — Body `{"scooters": 5, "battery_deduct": 5}`. Records production batch, deducts Battery Packs, and triggers critical alert + delayed shipment flag if `< 10`.
- `POST /api/shipments/<id>/status` — Updates Tier-1 shipment stage (`Delivered` auto-replenishes component stock).
- `POST /api/employees/<id>/toggle` — Toggles Present/Absent shift attendance with audit log.
- `POST /api/reset` — Resets `inventory.db` to initial sample state (`20 / 15 / 25`).

---

## WOW Demonstration Steps (For Judges)

1. Verify **Battery Packs** starts at **`20`** (Healthy).
2. Click **`⚡ Complete Batch (5 Scooters · -5 Battery)`** → Battery Packs updates to **`15`** and `BATCH-101` appears in Assembly Production Batches.
3. Click **`🔥 Rush Batch (-6 Battery)`** (or two `-5` batches) → Battery Packs drops to **`9`** (below minimum `10`):
   - Flashing red **CRITICAL LINE-STOPPAGE RISK** alert appears.
   - Tier-1 Shipment **`SHP-904` (CellTech India Pvt Ltd)** automatically flags **Delayed** with notification.
4. Press **F5 / Refresh Browser** → **`9` Battery Packs**, the critical alert, and the delayed shipment persist from `inventory.db`!
5. Try clicking **`-`** past `0` → shows a clean validation error (`stock cannot become negative`).
