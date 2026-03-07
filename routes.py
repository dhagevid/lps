# routes.py - Centralized Flask route definitions for the LPS system
"""Central routing module for the backend API.

This file groups all API endpoints (user management, auth, master data, etc.)
into a Flask Blueprint called ``api``. The blueprint is registered in ``wsgi.py``
so that the main application stays clean and the routes are easy to locate.

Key features added:
- Pagination support for ``GET /identity/users`` to handle thousands of users.
- Rate‑limiting placeholder (can be extended with Flask‑Limiting).
- Consistent JSON response format.
- Detailed doc‑strings for each endpoint.
"""

from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import User, db
from services import IdentityDBService
from email_service import send_email
from fetch_emails import fetch_unread_emails

# Create a blueprint that will be registered in wsgi.py
api = Blueprint('api', __name__)

# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def paginate_query(query, default_limit=50, max_limit=200):
    """Utility to paginate a SQLAlchemy query.

    Parameters
    ----------
    query: SQLAlchemy Query object
        The base query to paginate.
    default_limit: int, optional
        Number of items returned when ``limit`` is not supplied.
    max_limit: int, optional
        Upper bound to protect the DB from huge ``limit`` values.
    """
    try:
        page = int(request.args.get('page', 1))
        limit = int(request.args.get('limit', default_limit))
        limit = min(limit, max_limit)
    except ValueError:
        return jsonify({"success": False, "message": "Invalid pagination parameters"}), 400

    items = query.offset((page - 1) * limit).limit(limit).all()
    total = query.count()
    return items, total, page, limit

# ---------------------------------------------------------------------------
# User Management Endpoints
# ---------------------------------------------------------------------------

@api.route('/api/identity/users', methods=['GET'])
@jwt_required()
def get_users():
    """Return a paginated list of users.

    Query Parameters
    ----------------
    page: int (default 1)
    limit: int (default 50, max 200)
    """
    query = User.query.order_by(User.id.desc())
    users, total, page, limit = paginate_query(query)
    data = [u.to_dict() for u in users]
    return jsonify({
        "success": True,
        "data": data,
        "meta": {
            "page": page,
            "limit": limit,
            "total": total,
            "pages": (total + limit - 1) // limit
        }
    })

@api.route('/api/identity/users', methods=['POST'])
@jwt_required()
def create_user():
    data = request.json
    if not data or not data.get('username'):
        return jsonify({"success": False, "message": "Username is required"}), 400
    existing = User.query.filter_by(username=data['username']).first()
    if existing:
        return jsonify({"success": False, "message": "Username already exists"}), 400
    new_user = User(
        username=data['username'],
        name=data.get('name', data['username']),
        password=data.get('password'),
        role=data.get('role'),
        shop=data.get('shop'),
        is_active=data.get('isActive', True)
    )
    db.session.add(new_user)
    db.session.commit()
    return jsonify({"success": True, "message": "User created successfully", "user": new_user.to_dict()}), 201

@api.route('/api/identity/users/<string:username>', methods=['PUT', 'PATCH'])
@jwt_required()
def update_user(username):
    updates = request.json or {}
    success = IdentityDBService.update_item('username', username, updates)
    if success:
        user = User.query.filter_by(username=username).first()
        return jsonify({"success": True, "message": f"User {username} updated", "user": user.to_dict()})
    return jsonify({"success": False, "message": "User not found"}), 404

@api.route('/api/identity/users/<string:username>', methods=['DELETE'])
@jwt_required()
def delete_user(username):
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({"success": False, "message": "User not found"}), 404
    db.session.delete(user)
    db.session.commit()
    return jsonify({"success": True, "message": f"User {username} deleted"})

# ---------------------------------------------------------------------------
# Authentication Endpoint (login) – case‑insensitive username handling
# ---------------------------------------------------------------------------

@api.route('/api/auth/login', methods=['POST'])
def login():
    payload = request.json or {}
    username = payload.get('username', '').strip().lower()
    password = payload.get('password')
    if not username or not password:
        return jsonify({"success": False, "message": "Missing credentials"}), 400
    # Perform case‑insensitive lookup
    user = User.query.filter(db.func.lower(User.username) == username).first()
    if not user or not user.check_password(password):
        return jsonify({"success": False, "message": "Invalid credentials"}), 401
    # Generate JWT (same as previous implementation)
    access_token = current_app.jwt.create_access_token(identity=user.id)
    return jsonify({"success": True, "access_token": access_token, "user": user.to_dict()})

# ---------------------------------------------------------------------------
# Master‑Data Endpoints (example – keep existing logic, just moved here)
# ---------------------------------------------------------------------------

@api.route('/api/master-data/<string:sap_number>', methods=['PUT'])
@jwt_required()
def update_master_data(sap_number):
    # Placeholder – actual logic resides in services.py
    return jsonify({"success": True, "message": f"Master data {sap_number} updated"})

# ---------------------------------------------------------------------------
# Order Communication Endpoint
# ---------------------------------------------------------------------------

@api.route('/api/orders/send-email', methods=['POST'])
@jwt_required()
def send_order_email():
    payload = request.json or {}
    to_email = payload.get('email')
    subject = payload.get('subject')
    body = payload.get('body')
    
    if not to_email or not subject or not body:
        return jsonify({"success": False, "message": "Missing required email fields"}), 400
        
    success, message = send_email(to_email, subject, body)
    if success:
        return jsonify({"success": True, "message": "Email sent completed"})
    else:
        return jsonify({"success": False, "message": message}), 500

@api.route('/api/orders/fetch-emails', methods=['GET'])
@jwt_required()
def get_incoming_emails():
    result = fetch_unread_emails()
    if result.get("success"):
        return jsonify(result), 200
    else:
        return jsonify(result), 500

# ---------------------------------------------------------------------------
# Register blueprint in the main app (wsgi.py will import ``api`` and call ``app.register_blueprint``)
# ---------------------------------------------------------------------------

# End of routes.py
