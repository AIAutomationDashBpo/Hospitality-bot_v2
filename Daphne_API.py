# Import required libraries
from flask import Flask, request, jsonify  # Flask for web framework, request/jsonify for handling HTTP
from datetime import datetime  # For date/time operations
import json  # For JSON parsing and manipulation

# Initialize Flask application
app = Flask(__name__)
# Disable output buffering
app.config['PYTHONUNBUFFERED'] = True
# Enable more detailed logging
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ────────────────────────────────────────────────────────────
#  Sample booking data stored in memory (simulating a database)
# ────────────────────────────────────────────────────────────
# List of dictionary objects containing booking information
bookings = [
    {
        "booking_id": 1001,  # Unique identifier for the booking
        "guest_name": "Sindy Blue",  # Name of the guest
        "email": "Sindy@example.com",  # Contact email
        "phone": "+1 435-555-0123",  # Contact phone number
        "hotel_branch": "Dash Hotel Chicago",  # Hotel location
        "room_type": "Deluxe Room",  # Type of room booked
        "check_in": "2025-06-10",  # Check-in date
        "check_out": "2025-06-14",  # Check-out date
        "num_guests": 2,  # Number of guests
        "payment_status": "Paid"  # Current payment status
    },
    {
        "booking_id": 2001,
        "guest_name": "Emma Johnson",
        "email": "emma.johnson@example.com",
        "phone": "+1 312-555-0123",
        "hotel_branch": "Dash Hotel Chicago",
        "room_type": "Deluxe Room",
        "check_in": "2025-06-10",
        "check_out": "2025-06-14",
        "num_guests": 2,
        "payment_status": "Unpaid"
    },
    {
        "booking_id": 2002,
        "guest_name": "Michael Brown",
        "email": "mike.brown@domain.com",
        "phone": "+1 646-555-9876",
        "hotel_branch": "Dash Hotel New York",
        "room_type": "Standard Room",
        "check_in": "2025-06-15",
        "check_out": "2025-06-17",
        "num_guests": 1,
        "payment_status": "Unpaid"
    },
    {
        "booking_id": 2003,
        "guest_name": "Ava Martinez",
        "email": "ava.martinez@mail.com",
        "phone": "+1 213-555-4321",
        "hotel_branch": "Dash Hotel Los Angeles",
        "room_type": "Executive Suite",
        "check_in": "2025-07-01",
        "check_out": "2025-07-04",
        "num_guests": 2,
        "payment_status": "Paid"
    },
    {
        "booking_id": 2004,
        "guest_name": "James Lee",
        "email": "james.lee@zmail.com",
        "phone": "+1 713-555-7689",
        "hotel_branch": "Dash Hotel Houston",
        "room_type": "Family Room",
        "check_in": "2025-06-20",
        "check_out": "2025-06-25",
        "num_guests": 4,
        "payment_status": "Paid"
    },
    {
        "booking_id": 2005,
        "guest_name": "Sophia Davis",
        "email": "sophia@davis.net",
        "phone": "+1 602-555-3344",
        "hotel_branch": "Dash Hotel Phoenix",
        "room_type": "Standard Room",
        "check_in": "2025-06-18",
        "check_out": "2025-06-20",
        "num_guests": 1,
        "payment_status": "Cancelled"
    }
]


# ────────────────────────────────────────────────────────────
#  Helper functions for common operations
# ────────────────────────────────────────────────────────────
def find_booking(booking_id, email=None):
    """
    Find a booking by ID and optionally verify the email matches
    Args:
        booking_id: The unique booking identifier
        email: Optional email to verify booking ownership
    Returns:
        Booking dictionary if found, None otherwise
    """
    booking = next((b for b in bookings if b["booking_id"] == booking_id),
                   None)
    if booking and (email is None
                    or booking["email"].lower() == email.lower()):
        return booking
    return None


def next_booking_id():
    """
    Generate the next available booking ID
    Returns:
        Next sequential booking ID number
    """
    return max(b["booking_id"] for b in bookings) + 1 if bookings else 1001


# ────────────────────────────────────────────────────────────
#  Public RESTful API routes
# ────────────────────────────────────────────────────────────
@app.route("/")
def home():
    """Home endpoint returning welcome message"""
    return jsonify({"message": "Welcome to Dash Hotel Booking API"}), 200


@app.route("/bookings", methods=["GET"])
def get_all_bookings():
    """Endpoint to retrieve all bookings"""
    return jsonify(bookings), 200


@app.route("/bookings/<int:booking_id>", methods=["GET"])
def get_booking_by_id_route(booking_id):
    """
    Endpoint to get a specific booking by ID
    Args:
        booking_id: The booking ID to look up
    """
    booking = find_booking(booking_id)
    return (jsonify(booking),
            200) if booking else (jsonify({"error": "Booking not found"}), 404)


# ────────────────────────────────────────────────────────────
#  ElevenLabs AI Agent Webhook Handler
# ────────────────────────────────────────────────────────────
@app.route("/agent-hook", methods=["POST"])
def agent_hook():
    """Main webhook endpoint for AI agent interactions"""
    # Get JSON payload from request, default to empty dict if none
    payload = request.get_json(silent=True) or {}

    # Detailed request logging
    logger.info("====== Webhook Request Received ======")
    logger.info(f"Time: {datetime.now()}")
    logger.info(f"Method: {request.method}")
    logger.info(f"Path: {request.path}")
    logger.info(f"Headers: {dict(request.headers)}")
    logger.info(f"Raw Data: {request.get_data(as_text=True)}")
    logger.info(f"JSON Payload: {json.dumps(payload, indent=2)}")
    logger.info("====================================")

    # Handle special case where JSON is wrapped in booking_data field
    if "booking_data" in payload:
        try:
            payload = json.loads(payload["booking_data"])
        except Exception:
            return jsonify({"error":
                            "Malformed JSON inside 'booking_data'"}), 400

    # Extract intent and data from payload
    intent = payload.get("intent")
    data = payload.get("data", {})
    print("Intent:", intent)
    # ---------- 1. GET BOOKING HANDLER ----------
    if intent == "get_booking":
        # Extract booking ID and optional email
        booking_id = data.get("booking_id")
        email = data.get("email")  # optional verification
        if not booking_id:
            response = {"error": "booking_id is required"}
            print("\nResponse:", json.dumps(response, indent=2))
            print("--------------------")
            return jsonify(response), 400
        booking = find_booking(booking_id, email)
        if booking:
            response = booking
            print("\nResponse:", json.dumps(response, indent=2))
            print("--------------------")
            return jsonify(response), 200
        response = {"error": "Booking not found"}
        print("\nResponse:", json.dumps(response, indent=2))
        print("--------------------")
        return jsonify(response), 404

    # ---------- 2. SEARCH BOOKING HANDLER ----------
    if intent == "search_booking":
        # Search by name or email (case insensitive)
        name = data.get("guest_name", "").lower()
        email = data.get("email", "").lower()
        if not name and not email:
            response = {"error": "guest_name or email required"}
            print("\nResponse:", json.dumps(response, indent=2))
            print("--------------------")
            return jsonify(response), 400
        # Find all matching bookings
        matches = [
            b for b in bookings
            if (name and name in b["guest_name"].lower()) or (
                email and email == b["email"].lower())
        ]
        response = {"matches": matches}
        print("\nResponse:", json.dumps(response, indent=2))
        print("--------------------")
        return jsonify(response), 200

    # ---------- 3. CREATE BOOKING HANDLER ----------
    if intent == "create_booking":
        # Create new booking with next available ID
        new_booking = {**data, "booking_id": next_booking_id()}
        bookings.append(new_booking)
        response = {
            "status": "success",
            "booking_id": new_booking["booking_id"],
            "message": f"Booking created for {new_booking['guest_name']}."
        }
        print("\nResponse:", json.dumps(response, indent=2))
        print("--------------------")
        return jsonify(response), 201

    # ---------- 4. CANCEL BOOKING HANDLER ----------
    if intent == "cancel_booking":
        # Find and cancel booking if it exists
        booking = find_booking(data.get("booking_id"), data.get("email"))
        if not booking:
            response = {"error": "Booking not found"}
            print("\nResponse:", json.dumps(response, indent=2))
            print("--------------------")
            return jsonify(response), 404
        booking["payment_status"] = "Cancelled"
        response = {"status": "success", "message": "Booking cancelled."}
        print("\nResponse:", json.dumps(response, indent=2))
        print("--------------------")
        return jsonify(response), 200

    # ---------- 5. MODIFY BOOKING HANDLER ----------
    if intent == "modify_booking":
        # Find booking and update allowed fields
        booking = find_booking(data.get("booking_id"), data.get("email"))
        if not booking:
            response = {"error": "Booking not found"}
            print("\nResponse:", json.dumps(response, indent=2))
            print("--------------------")
            return jsonify(response), 404

        # Define which fields can be updated
        updates = {
            "check_in": data.get("new_check_in"),
            "check_out": data.get("new_check_out"),
            "room_type": data.get("new_room_type"),
            "num_guests": data.get("new_num_guests")
        }
        # Apply only non-null updates
        for k, v in updates.items():
            if v:
                booking[k] = v
        response = {
            "status": "success",
            "message": "Booking updated.",
            "booking": booking
        }
        print("\nResponse:", json.dumps(response, indent=2))
        print("--------------------")
        return jsonify(response), 200

    # ---------- 6. CHECK AVAILABILITY HANDLER ----------
    if intent == "check_availability":
        # Case A: Check specific booking status
        booking_id = data.get("booking_id")
        email = data.get("email")
        if booking_id and email:
            booking = find_booking(booking_id, email)
            if not booking:
                response = {"error": "Booking not found"}
                print("\nResponse:", json.dumps(response, indent=2))
                print("--------------------")
                return jsonify(response), 404
            available = booking["payment_status"].lower() != "cancelled"
            response = {
                "status":
                "success",
                "reservation_active":
                available,
                "message":
                "Reservation is active."
                if available else "Reservation is cancelled."
            }
            print("\nResponse:", json.dumps(response, indent=2))
            print("--------------------")
            return jsonify(response), 200

        # Case B: Check room availability for new booking
        required = ["hotel_branch", "room_type", "check_in", "check_out"]
        if not all(key in data for key in required):
            response = {
                "error":
                "Either (booking_id & email) or full availability parameters required."
            }
            print("\nResponse:", json.dumps(response, indent=2))
            print("--------------------")
            return jsonify(response), 400

        # Extract search parameters
        hotel_branch, room_type = data["hotel_branch"], data["room_type"]
        check_in, check_out = data["check_in"], data["check_out"]

        # Check for booking conflicts
        conflicts = [
            b for b in bookings if b["hotel_branch"] == hotel_branch
            and b["room_type"] == room_type
            and not (b["check_out"] < check_in or b["check_in"] > check_out)
            and b["payment_status"].lower() != "cancelled"
        ]
        available = len(conflicts) == 0
        response = {
            "status":
            "success",
            "available":
            available,
            "message":
            "Room available."
            if available else "Room not available for those dates."
        }
        print("\nResponse:", json.dumps(response, indent=2))
        print("--------------------")
        return jsonify(response), 200

    # ---------- Handle Unknown Intent ----------
    response = {"error": "Invalid or missing intent."}
    print("\nResponse:", json.dumps(response, indent=2))
    print("--------------------")
    return jsonify(response), 400


# ────────────────────────────────────────────────────────────
#  Application Entry Point
# ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    # Start Flask development server
    # host="0.0.0.0" makes it externally accessible
    # port=5000 is the standard Flask port
    # debug=True enables development features
    app.run(host="0.0.0.0", port=5000, debug=True)
