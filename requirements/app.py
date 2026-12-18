import os
import sqlite3
from datetime import datetime, timedelta
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "inventory.db")

app = Flask(__name__, static_folder="static", static_url_path="/static")
CORS(app)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init_db(force_reset=False):
    conn = get_db()
    cur = conn.cursor()

    if force_reset:
        cur.execute("DROP TABLE IF EXISTS components")
        cur.execute("DROP TABLE IF EXISTS shipments")
        cur.execute("DROP TABLE IF EXISTS employees")
        cur.execute("DROP TABLE IF EXISTS production_batches")
        cur.execute("DROP TABLE IF EXISTS activity_log")

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS components (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK (quantity >= 0),
            min_level INTEGER NOT NULL CHECK (min_level >= 0),
            unit TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS shipments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_code TEXT UNIQUE NOT NULL,
            supplier TEXT NOT NULL,
            supplier_location TEXT NOT NULL,
            component_name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            status TEXT NOT NULL,
            expected_delivery TEXT NOT NULL,
            delay_reason TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            emp_code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            department TEXT NOT NULL,
            shift TEXT NOT NULL,
            status TEXT NOT NULL,
            check_in TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS production_batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_code TEXT NOT NULL,
            scooters_built INTEGER NOT NULL,
            battery_deducted INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            details TEXT NOT NULL,
            timestamp TEXT NOT NULL
        )
        """
    )

    # Seed initial data only if components table is empty
    cur.execute("SELECT COUNT(*) FROM components")
    if cur.fetchone()[0] == 0:
        ts = now_str()
        cur.executemany(
            "INSERT INTO components (sku, name, category, quantity, min_level, unit, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                ("BAT-48V-30A", "Battery Packs", "Powertrain", 20, 10, "packs", ts),
                ("MTR-BLDC-3KW", "Brushless Motors", "Powertrain", 15, 8, "units", ts),
                ("CHS-ALU-S1", "Chassis Frames", "Body & Frame", 25, 10, "frames", ts),
            ],
        )

        eta_soon = (datetime.now() + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M")
        eta_tmrw = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d 10:00")
        eta_plus2 = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d 14:00")
        cur.executemany(
            "INSERT INTO shipments (order_code, supplier, supplier_location, component_name, quantity, status, expected_delivery, delay_reason, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                ("SHP-904", "CellTech India Pvt Ltd", "Sriperumbudur EV Park", "Battery Packs", 40, "In Transit", eta_soon, "", ts),
                ("SHP-905", "Nidec Motion Coimbatore", "Peelamedu Industrial Estate", "Brushless Motors", 30, "Dispatched", eta_tmrw, "", ts),
                ("SHP-906", "Bharat EV Structures", "Hosur SIPCOT Phase II", "Chassis Frames", 25, "Processing", eta_plus2, "", ts),
            ],
        )

        cur.executemany(
            "INSERT INTO employees (emp_code, name, department, shift, status, check_in) VALUES (?, ?, ?, ?, ?, ?)",
            [
                ("EMP-101", "Karthik Selvam", "Battery Assembly", "Shift A (06:00-14:00)", "Present", "06:02"),
                ("EMP-102", "Meenakshi Sundaram", "Powertrain Line", "Shift A (06:00-14:00)", "Present", "05:59"),
                ("EMP-103", "Vigneshwaran M", "Chassis Welding", "Shift A (06:00-14:00)", "Present", "06:05"),
                ("EMP-104", "Anitha Lakshmi", "Final QA & Diagnostics", "Shift B (14:00-22:00)", "Absent", "--"),
            ],
        )

        cur.execute(
            "INSERT INTO activity_log (action, details, timestamp) VALUES (?, ?, ?)",
            ("SYSTEM_INIT", "Seeded Apex EV Motors (Coimbatore) inventory.db: 20 Battery Packs, 15 Motors, 25 Chassis.", ts),
        )

    conn.commit()
    conn.close()


def build_state_payload(conn):
    cur = conn.cursor()
    components = [dict(r) for r in cur.execute("SELECT * FROM components ORDER BY id ASC").fetchall()]
    shipments = [dict(r) for r in cur.execute("SELECT * FROM shipments ORDER BY id ASC").fetchall()]
    employees = [dict(r) for r in cur.execute("SELECT * FROM employees ORDER BY id ASC").fetchall()]
    batches = [dict(r) for r in cur.execute("SELECT * FROM production_batches ORDER BY id DESC LIMIT 10").fetchall()]
    activity = [dict(r) for r in cur.execute("SELECT * FROM activity_log ORDER BY id DESC LIMIT 25").fetchall()]

    alerts = []
    low_stock_count = 0
    critical_battery = False

    for c in components:
        qty = c["quantity"]
        min_lvl = c["min_level"]
        if qty < min_lvl:
            low_stock_count += 1
            is_bat = "battery" in c["name"].lower()
            if is_bat:
                critical_battery = True
            alerts.append(
                {
                    "severity": "CRITICAL" if is_bat or qty <= max(2, min_lvl // 2) else "HIGH",
                    "type": "line_stoppage" if is_bat else "low_stock",
                    "title": f"CRITICAL LINE-STOPPAGE RISK: {c['name']}" if is_bat else f"LOW STOCK ALERT: {c['name']}",
                    "message": (
                        f"{c['name']} ({c['sku']}) dropped to {qty} {c['unit']} (below minimum {min_lvl}). "
                        f"Assembly line halt risk: ₹42,000/min!"
                    ),
                }
            )
        elif qty == min_lvl:
            alerts.append(
                {
                    "severity": "WARNING",
                    "type": "threshold_warning",
                    "title": f"AT MINIMUM BUFFER: {c['name']}",
                    "message": f"{c['name']} is right at minimum threshold ({qty}/{min_lvl} {c['unit']}). Next batch will breach safety stock.",
                }
            )

    delayed_shipments = 0
    for s in shipments:
        if s["status"] == "Delayed":
            delayed_shipments += 1
            alerts.append(
                {
                    "severity": "CRITICAL",
                    "type": "delayed_shipment",
                    "title": f"DELAYED SUPPLIER SHIPMENT: {s['order_code']} ({s['supplier']})",
                    "message": f"{s['quantity']}x {s['component_name']} delayed. {s['delay_reason'] or 'Carrier ETA missed.'}",
                }
            )

    total_stock = sum(c["quantity"] for c in components)
    present_staff = sum(1 for e in employees if e["status"] == "Present")
    total_scooters_built = sum(b["scooters_built"] for b in cur.execute("SELECT scooters_built FROM production_batches").fetchall())

    return {
        "business": {
            "name": "Apex EV Motors",
            "location": "Coimbatore Industrial Hub",
            "last_updated": now_str(),
        },
        "summary": {
            "total_stock": total_stock,
            "low_stock_count": low_stock_count,
            "delayed_shipments": delayed_shipments,
            "present_staff": present_staff,
            "total_staff": len(employees),
            "scooters_built": total_scooters_built,
            "critical_line_risk": critical_battery or low_stock_count > 0,
        },
        "inventory": components,
        "alerts": alerts,
        "shipments": shipments,
        "employees": employees,
        "batches": batches,
        "activity_log": activity,
    }


@app.route("/")
def index():
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/api/inventory", methods=["GET"])
def get_inventory():
    conn = get_db()
    try:
        return jsonify(build_state_payload(conn)), 200
    finally:
        conn.close()


@app.route("/api/stock", methods=["POST"])
def update_stock():
    data = request.get_json(silent=True) or {}
    comp_id = data.get("id")
    sku = data.get("sku")
    change = data.get("change")
    reason = (data.get("reason") or "").strip()

    if change is None:
        return jsonify({"error": "Missing 'change' value for stock transaction."}), 400
    try:
        change = int(change)
    except (TypeError, ValueError):
        return jsonify({"error": "'change' must be a valid integer."}), 400
    if change == 0:
        return jsonify({"error": "'change' cannot be zero."}), 400

    conn = get_db()
    try:
        cur = conn.cursor()
        if comp_id is not None:
            row = cur.execute("SELECT * FROM components WHERE id = ?", (comp_id,)).fetchone()
        elif sku:
            row = cur.execute("SELECT * FROM components WHERE sku = ?", (sku,)).fetchone()
        else:
            return jsonify({"error": "Component 'id' or 'sku' is required."}), 400

        if not row:
            return jsonify({"error": "Component not found."}), 404

        new_qty = row["quantity"] + change
        if new_qty < 0:
            return jsonify(
                {
                    "error": f"Invalid stock update: {row['name']} has {row['quantity']} {row['unit']}, cannot deduct {abs(change)} (stock cannot become negative)."
                }
            ), 400

        ts = now_str()
        cur.execute("UPDATE components SET quantity = ?, updated_at = ? WHERE id = ?", (new_qty, ts, row["id"]))
        action = "STOCK_IN" if change > 0 else "STOCK_OUT"
        sign = "+" if change > 0 else ""
        msg = f"{row['name']} ({row['sku']}) {sign}{change} -> {new_qty} {row['unit']}"
        if reason:
            msg += f" ({reason})"
        cur.execute("INSERT INTO activity_log (action, details, timestamp) VALUES (?, ?, ?)", (action, msg, ts))
        conn.commit()
        return jsonify(build_state_payload(conn)), 200
    finally:
        conn.close()


@app.route("/api/batch", methods=["POST"])
def complete_batch():
    data = request.get_json(silent=True) or {}
    scooters = int(data.get("scooters", 5))
    battery_deduct = int(data.get("battery_deduct", scooters))
    if battery_deduct <= 0:
        return jsonify({"error": "Batch deduction must be greater than zero."}), 400

    conn = get_db()
    try:
        cur = conn.cursor()
        bat = cur.execute("SELECT * FROM components WHERE sku = 'BAT-48V-30A'").fetchone()
        if not bat:
            return jsonify({"error": "Battery Packs component not found."}), 404

        new_qty = bat["quantity"] - battery_deduct
        if new_qty < 0:
            return jsonify(
                {
                    "error": f"Line halted: Only {bat['quantity']} Battery Packs remaining, cannot complete batch requiring {battery_deduct}."
                }
            ), 400

        ts = now_str()
        cur.execute("UPDATE components SET quantity = ?, updated_at = ? WHERE id = ?", (new_qty, ts, bat["id"]))

        batch_count = cur.execute("SELECT COUNT(*) FROM production_batches").fetchone()[0] + 1
        batch_code = f"BATCH-{100 + batch_count}"
        cur.execute(
            "INSERT INTO production_batches (batch_code, scooters_built, battery_deducted, created_at) VALUES (?, ?, ?, ?)",
            (batch_code, scooters, battery_deduct, ts),
        )
        cur.execute(
            "INSERT INTO activity_log (action, details, timestamp) VALUES (?, ?, ?)",
            (
                "PRODUCTION_BATCH",
                f"Completed {batch_code} ({scooters} scooters): -{battery_deduct} Battery Packs ({bat['quantity']} -> {new_qty} left)",
                ts,
            ),
        )

        # WOW Demo trigger: if Battery Packs drops below minimum threshold, flag CellTech shipment SHP-904 as Delayed
        if new_qty < bat["min_level"]:
            shp = cur.execute("SELECT * FROM shipments WHERE order_code = 'SHP-904'").fetchone()
            if shp and shp["status"] != "Delivered":
                cur.execute(
                    "UPDATE shipments SET status = 'Delayed', delay_reason = ?, updated_at = ? WHERE id = ?",
                    ("Highway transit hold at NH-44 Krishnagiri — 40 Battery Packs delayed!", ts, shp["id"]),
                )
                cur.execute(
                    "INSERT INTO activity_log (action, details, timestamp) VALUES (?, ?, ?)",
                    (
                        "SHIPMENT_DELAYED",
                        "CRITICAL: SHP-904 (CellTech India Pvt Ltd) flagged DELAYED while Battery Packs fell below minimum!",
                        ts,
                    ),
                )

        conn.commit()
        return jsonify(build_state_payload(conn)), 200
    finally:
        conn.close()


@app.route("/api/shipments/<int:shipment_id>/status", methods=["POST"])
def update_shipment_status(shipment_id):
    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "").strip()
    allowed = {"Processing", "Dispatched", "In Transit", "Delayed", "Delivered"}
    if status not in allowed:
        return jsonify({"error": f"Invalid shipment status '{status}'."}), 400

    conn = get_db()
    try:
        cur = conn.cursor()
        shp = cur.execute("SELECT * FROM shipments WHERE id = ?", (shipment_id,)).fetchone()
        if not shp:
            return jsonify({"error": "Shipment not found."}), 404

        ts = now_str()
        delay_reason = "Carrier delay reported by logistics desk." if status == "Delayed" else ""
        cur.execute(
            "UPDATE shipments SET status = ?, delay_reason = ?, updated_at = ? WHERE id = ?",
            (status, delay_reason, ts, shipment_id),
        )

        # If newly delivered, replenish corresponding component stock automatically
        if status == "Delivered" and shp["status"] != "Delivered":
            comp = cur.execute("SELECT * FROM components WHERE name = ?", (shp["component_name"],)).fetchone()
            if comp:
                replenished = comp["quantity"] + shp["quantity"]
                cur.execute("UPDATE components SET quantity = ?, updated_at = ? WHERE id = ?", (replenished, ts, comp["id"]))
                cur.execute(
                    "INSERT INTO activity_log (action, details, timestamp) VALUES (?, ?, ?)",
                    ("GRN_DELIVERED", f"{shp['order_code']} delivered: +{shp['quantity']} {comp['name']} (now {replenished})", ts),
                )

        cur.execute(
            "INSERT INTO activity_log (action, details, timestamp) VALUES (?, ?, ?)",
            ("SHIPMENT_UPDATE", f"{shp['order_code']} ({shp['supplier']}) status -> {status}", ts),
        )
        conn.commit()
        return jsonify(build_state_payload(conn)), 200
    finally:
        conn.close()


@app.route("/api/employees/<int:emp_id>/toggle", methods=["POST"])
def toggle_employee(emp_id):
    conn = get_db()
    try:
        cur = conn.cursor()
        emp = cur.execute("SELECT * FROM employees WHERE id = ?", (emp_id,)).fetchone()
        if not emp:
            return jsonify({"error": "Employee not found."}), 404

        new_status = "Absent" if emp["status"] == "Present" else "Present"
        check_in = datetime.now().strftime("%H:%M") if new_status == "Present" else "--"
        ts = now_str()
        cur.execute("UPDATE employees SET status = ?, check_in = ? WHERE id = ?", (new_status, check_in, emp_id))
        cur.execute(
            "INSERT INTO activity_log (action, details, timestamp) VALUES (?, ?, ?)",
            ("SHIFT_ATTENDANCE", f"{emp['emp_code']} ({emp['name']}) marked {new_status}", ts),
        )
        conn.commit()
        return jsonify(build_state_payload(conn)), 200
    finally:
        conn.close()


@app.route("/api/reset", methods=["POST"])
def reset_demo():
    init_db(force_reset=True)
    conn = get_db()
    try:
        return jsonify(build_state_payload(conn)), 200
    finally:
        conn.close()


init_db(force_reset=False)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
