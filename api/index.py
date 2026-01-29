import os
import logging
from datetime import datetime, date
from flask import Flask, request, jsonify
import psycopg

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Expect a Postgres connection string in Vercel env vars.
# Examples:
# - Vercel Postgres often provides POSTGRES_URL or similar
# - Neon commonly uses DATABASE_URL
DATABASE_URL = (
    os.environ.get("POSTGRES_URL")
    or os.environ.get("DATABASE_URL")
    or os.environ.get("POSTGRES_PRISMA_URL")
)

if not DATABASE_URL:
    raise RuntimeError(
        "Missing database connection env var. Set POSTGRES_URL (or DATABASE_URL)."
    )

def db():
    # Serverless-safe: open short-lived connections
    return psycopg.connect(DATABASE_URL, autocommit=True)

def parse_date_yyyy_mm_dd(value: str):
    return datetime.strptime(value, "%Y-%m-%d").date()

def booking_row_to_dict(row):
    # Keep column order in sync with SELECT/RETURNING statements
    cols = [
        "booking_id",
        "created_on",
        "modified_on",
        "guest_name",
        "email",
        "phone",
        "hotel_branch",
        "room_type",
        "check_in",
        "check_out",
        "num_guests",
        "payment_status",
        "booking_status",
    ]
    out = dict(zip(cols, row))
    # Convert dates to ISO strings
    for k in ["created_on", "modified_on", "check_in", "check_out"]:
        if out.get(k) is not None:
            out[k] = out[k].isoformat()
        else:
            out[k] = ""
    return out

@app.route("/")
def home():
    return jsonify({"message": "Welcome to Dash Hotel Booking API_Daphne"}), 200

@app.route("/Agent-hook", methods=["POST"])
def agent_hook():
    body = request.get_json(silent=True) or {}
    handler = body.get("handler") or {}
    data = (body.get("session") or {}).get("params") or {}
    intent = handler.get("name", "")

    logger.info("Intent=%s data=%s", intent, data)

    # ---------------- view_booking ----------------
    if intent == "view_booking":
        booking_id = int(data.get("booking_id", 0) or 0)
        email = (data.get("email") or "").strip()

        with db() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT booking_id, created_on, modified_on, guest_name, email, phone,
                       hotel_branch, room_type, check_in, check_out, num_guests,
                       payment_status, booking_status
                FROM bookings
                WHERE booking_id = %s
                  AND lower(email) = lower(%s)
                """,
                (booking_id, email),
            )
            row = cur.fetchone()

        if row:
            return jsonify({"session": {"params": booking_row_to_dict(row)}})

        return jsonify({
            "prompt": {"override": {"messages": [{"text": "No booking found."}]}}
        })

    # ---------------- cancel_booking (soft cancel) ----------------
    if intent == "cancel_booking":
        booking_id = int(data.get("booking_id", 0) or 0)
        email = (data.get("email") or "").strip()

        with db() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE bookings
                SET booking_status = 'Cancelled',
                    modified_on = CURRENT_DATE
                WHERE booking_id = %s
                  AND lower(email) = lower(%s)
                  AND booking_status <> 'Cancelled'
                RETURNING booking_id
                """,
                (booking_id, email),
            )
            updated = cur.fetchone()

        if updated:
            return jsonify({
                "prompt": {"override": {"messages": [{"text": "Booking successfully cancelled."}]}}
            })

        return jsonify({
            "prompt": {"override": {"messages": [{"text": "Booking not found or already cancelled."}]}}
        })

    # ---------------- modify_booking ----------------
    if intent == "modify_booking":
        booking_id = int(data.get("booking_id", 0) or 0)
        email = (data.get("email") or "").strip()

        # Load current booking (optionally block modifications if already cancelled)
        with db() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT booking_id, created_on, modified_on, guest_name, email, phone,
                       hotel_branch, room_type, check_in, check_out, num_guests,
                       payment_status, booking_status
                FROM bookings
                WHERE booking_id = %s
                  AND lower(email) = lower(%s)
                """,
                (booking_id, email),
            )
            current = cur.fetchone()

        if not current:
            return jsonify({
                "prompt": {"override": {"messages": [{"text": "Booking not found."}]}}
            })

        current_dict = booking_row_to_dict(current)

        # If you want to BLOCK updates on cancelled bookings, uncomment:
        # if current_dict.get("booking_status") == "Cancelled":
        #     return jsonify({
        #         "prompt": {"override": {"messages": [{"text": "This booking is cancelled and cannot be modified."}]}}
        #     })

        # Validate dates (use existing if not provided)
        today = date.today()
        try:
            check_in = (
                parse_date_yyyy_mm_dd(data["check_in"].strip())
                if isinstance(data.get("check_in"), str) and data["check_in"].strip()
                else parse_date_yyyy_mm_dd(current_dict["check_in"])
            )
            check_out = (
                parse_date_yyyy_mm_dd(data["check_out"].strip())
                if isinstance(data.get("check_out"), str) and data["check_out"].strip()
                else parse_date_yyyy_mm_dd(current_dict["check_out"])
            )
        except Exception:
            return jsonify({
                "prompt": {"override": {"messages": [{"text": "Invalid date format. Please use YYYY-MM-DD."}]}}
            })

        if check_in <= today:
            return jsonify({
                "prompt": {"override": {"messages": [{"text": "Check-in date must be after today’s date."}]}}
            })

        if check_out <= check_in:
            return jsonify({
                "prompt": {"override": {"messages": [{"text": "Check-out date must be after the check-in date."}]}}
            })

        # Build dynamic UPDATE (only update provided fields)
        fields = {
            "guest_name": data.get("guest_name"),
            "phone": data.get("phone"),
            "hotel_branch": data.get("hotel_branch"),
            "room_type": data.get("room_type"),
            "check_in": check_in,
            "check_out": check_out,
            "num_guests": int(data["num_guests"]) if "num_guests" in data and str(data["num_guests"]).strip() != "" else None,
            "payment_status": data.get("payment_status"),
            # If you want to allow status changes via modify_booking, keep this:
            "booking_status": data.get("booking_status"),
        }

        set_parts, values = [], []
        for k, v in fields.items():
            if v is not None:
                set_parts.append(f"{k} = %s")
                values.append(v)

        # Always update modified_on when modifying
        set_parts.append("modified_on = CURRENT_DATE")

        with db() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                UPDATE bookings
                SET {", ".join(set_parts)}
                WHERE booking_id = %s
                  AND lower(email) = lower(%s)
                RETURNING booking_id, created_on, modified_on, guest_name, email, phone,
                          hotel_branch, room_type, check_in, check_out, num_guests,
                          payment_status, booking_status
                """,
                (*values, booking_id, email),
            )
            updated = cur.fetchone()

        return jsonify({
            "session": {"params": booking_row_to_dict(updated)},
            "prompt": {"override": {"messages": [{"text": "Booking updated successfully."}]}}
        })

    # ---------------- create_booking ----------------
    if intent == "create_booking":
        today = date.today()

        check_in_s = (data.get("check_in") or "").strip()
        check_out_s = (data.get("check_out") or "").strip()

        try:
            check_in = parse_date_yyyy_mm_dd(check_in_s)
            check_out = parse_date_yyyy_mm_dd(check_out_s)
        except Exception:
            return jsonify({
                "prompt": {"override": {"messages": [{"text": "Invalid date format. Please use YYYY-MM-DD."}]}}
            })

        if today >= check_in or today >= check_out:
            return jsonify({
                "prompt": {"override": {"messages": [{"text": "Check-in and check-out dates must be after today’s date."}]}}
            })

        if check_out <= check_in:
            return jsonify({
                "prompt": {"override": {"messages": [{"text": "Check-out date must be after the check-in date."}]}}
            })

        guest_name = (data.get("guest_name") or "").strip()
        email = (data.get("email") or "").strip()

        if not guest_name or not email:
            return jsonify({
                "prompt": {"override": {"messages": [{"text": "guest_name and email are required."}]}}
            })

        phone = (data.get("phone") or "").strip()
        hotel_branch = (data.get("hotel_branch") or "").strip()
        room_type = (data.get("room_type") or "").strip()
        num_guests = int(data.get("num_guests", 1) or 1)
        payment_status = (data.get("payment_status") or "Unpaid").strip()
        booking_status = (data.get("booking_status") or "Active").strip()

        with db() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO bookings
                  (guest_name, email, phone, hotel_branch, room_type, check_in, check_out,
                   num_guests, payment_status, booking_status)
                VALUES
                  (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING booking_id, created_on, modified_on, guest_name, email, phone,
                          hotel_branch, room_type, check_in, check_out, num_guests,
                          payment_status, booking_status
                """,
                (
                    guest_name, email, phone, hotel_branch, room_type, check_in, check_out,
                    num_guests, payment_status, booking_status
                ),
            )
            created = cur.fetchone()

        return jsonify({"session": {"params": booking_row_to_dict(created)}})

    # ---------------- unknown intent ----------------
    return jsonify({
        "prompt": {"override": {"messages": [{"text": "Unknown action."}]}}
    })
