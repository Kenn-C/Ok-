from flask import Flask, jsonify, request, send_from_directory, session
from dotenv import load_dotenv
import os
import sqlite3
import base64
import traceback
import logging
from datetime import datetime, timedelta
import secrets

# Load from .env file
load_dotenv()

# Setup logging
log_level = os.environ.get('LOG_LEVEL', 'INFO')
logging.basicConfig(
    level=getattr(logging, log_level, logging.INFO),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

APP_ROOT = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_ROOT, "visitors.db")

app = Flask(__name__, static_folder=APP_ROOT, static_url_path='')
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')

# Security Config
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('SESSION_COOKIE_SECURE', 'True') == 'True'
app.config['SESSION_COOKIE_HTTPONLY'] = os.environ.get('SESSION_COOKIE_HTTPONLY', 'True') == 'True'
app.config['SESSION_COOKIE_SAMESITE'] = os.environ.get('SESSION_COOKIE_SAMESITE', 'Lax')
app.permanent_session_lifetime = timedelta(hours=8)

# ADMIN
ADMIN_USER = os.environ.get('ADMIN_USER', 'admin')
ADMIN_PASS = os.environ.get('ADMIN_PASS', 'admin123')


def safe_db_operation(operation_func, *args, **kwargs):
    """
    Safely execute a database operation with error handling
    
    Args:
        operation_func: Function that takes connection as first argument
        *args, **kwargs: Additional arguments for the operation function
    
    Returns:
        Result of operation_func or None on error
    """
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        result = operation_func(conn, *args, **kwargs)
        conn.commit()
        return result
    except sqlite3.OperationalError as e:
        logger.error(f"Database operational error: {str(e)}")
        if conn:
            conn.rollback()
        raise
    except sqlite3.IntegrityError as e:
        logger.error(f"Database integrity error: {str(e)}")
        if conn:
            conn.rollback()
        raise
    except Exception as e:
        logger.error(f"Unexpected database error: {str(e)}")
        if conn:
            conn.rollback()
        raise
    finally:
        if conn:
            conn.close()

def validate_input(data, required_fields):
    """Validate that all required fields are present and non-empty"""
    missing_fields = []
    for field in required_fields:
        value = data.get(field, '').strip() if isinstance(data.get(field), str) else data.get(field)
        if not value:
            missing_fields.append(field)
    
    if missing_fields:
        raise ValueError(f"Missing required fields: {', '.join(missing_fields)}")
    return True

def validate_image_data(image_data):
    """Validate image data size and format"""
    max_size = int(os.environ.get('MAX_IMAGE_SIZE', 5000000))
    
    try:
        if not image_data or len(image_data) == 0:
            raise ValueError("Image data is empty")
        if len(image_data) > max_size:
            raise ValueError(f"Image exceeds maximum size of {max_size} bytes")
        return True
    except ValueError as e:
        raise ValueError(f"Invalid image data: {str(e)}")


# Database Initial

def init_db():
    """Initialize database with proper error handling"""
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        logger.info("Initializing database...")
        
        # Visitors table
        c.execute('''CREATE TABLE IF NOT EXISTS visitors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            address TEXT NOT NULL,
            purpose TEXT NOT NULL,
            check_in_time TEXT NOT NULL,
            photo_data TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')
        
        # Office notifications table
        c.execute('''CREATE TABLE IF NOT EXISTS office_notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            notification_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            address TEXT NOT NULL,
            purpose TEXT NOT NULL,
            check_in_time TEXT NOT NULL,
            office TEXT NOT NULL,
            photo_data TEXT,
            response TEXT,
            visitor_type TEXT DEFAULT 'external',
            target_person_id INTEGER,
            target_person_name TEXT,
            target_department TEXT,
            approval_by_id INTEGER,
            approval_by_name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            responded_at TIMESTAMP
        )''')
        
        # Users table (Students/Institution Members)
        c.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            phone TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('student', 'staff', 'faculty')),
            department TEXT NOT NULL,
            year_level TEXT,
            office_location TEXT,
            notification_preference TEXT DEFAULT 'app',
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')
        
        # Create indexes for performance
        c.execute('''CREATE INDEX IF NOT EXISTS idx_users_name ON users(name)''')
        c.execute('''CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)''')
        c.execute('''CREATE INDEX IF NOT EXISTS idx_notifications_visitor_type 
                     ON office_notifications(visitor_type)''')
        c.execute('''CREATE INDEX IF NOT EXISTS idx_notifications_target_person 
                     ON office_notifications(target_person_id)''')
        
        conn.commit()
        logger.info("Database initialization completed successfully")
        
    except sqlite3.OperationalError as e:
        logger.error(f"Database operational error during initialization: {str(e)}")
        if conn:
            conn.rollback()
        raise
    except sqlite3.IntegrityError as e:
        logger.error(f"Database integrity error during initialization: {str(e)}")
        if conn:
            conn.rollback()
        raise
    except Exception as e:
        logger.error(f"Unexpected error during database initialization: {str(e)}")
        if conn:
            conn.rollback()
        raise
    finally:
        if conn:
            conn.close()

# Initialize database on startup
try:
    init_db()
except Exception as e:
    logger.critical(f"Failed to initialize database: {str(e)}")
    raise


def is_admin_authenticated():
    """Check if user is authenticated as admin"""
    return session.get('admin_authenticated', False)

@app.route('/')
def index():
    return send_from_directory(APP_ROOT, 'index.html')

@app.route('/admin-login')
def admin_login():
    return send_from_directory(APP_ROOT, 'admin-login.html')

@app.route('/admin/login', methods=['POST'])
def admin_login_api():
    try:
        data = request.json
        username = data.get('username', '').strip()
        password = data.get('password', '')

        if username == ADMIN_USER and password == ADMIN_PASS:
            session['admin_authenticated'] = True
            session.permanent = True
            app.permanent_session_lifetime = timedelta(hours=8)
            return jsonify({'status': 'ok', 'message': 'Login successful'}), 200
        else:
            return jsonify({'status': 'error', 'message': 'Invalid username or password'}), 401

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/admin/logout', methods=['POST'])
def admin_logout():
    session.clear()
    return jsonify({'status': 'ok', 'message': 'Logged out'}), 200

@app.route('/admin/verify', methods=['GET'])
def admin_verify():
    """Check if admin is authenticated"""
    return jsonify({'authenticated': is_admin_authenticated()}), 200

@app.route('/admin')
def admin():
    if not is_admin_authenticated():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
    return send_from_directory(APP_ROOT, 'admin.html')


@app.route('/mobile-app')
def mobile_app():
    """Serve the mobile app interface"""
    return send_from_directory(APP_ROOT, 'mobile-app.html')


@app.route('/api/qr-code')
def get_qr_code():
    """Return QR code link and mobile app URL"""
    try:
        import urllib.parse
        # Get the request host
        host = request.host_url.rstrip('/')
        mobile_url = f"{host}/mobile-app"
        
        # Generate QR code using a public QR code service
        qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={urllib.parse.quote(mobile_url)}"
        
        return jsonify({
            'status': 'ok',
            'mobile_app_url': mobile_url,
            'qr_code_url': qr_url
        }), 200
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500



@app.route('/log-visitor', methods=['POST'])
def log_visitor():
    """Log a visitor with proper validation and error handling"""
    conn = None
    try:
        data = request.json
        
        # Validate required fields
        required_fields = ['name', 'address', 'purpose', 'check_in_time']
        validate_input(data, required_fields)
        
        name = data.get('name', '').strip()
        address = data.get('address', '').strip()
        purpose = data.get('purpose', '').strip()
        check_in_time = data.get('check_in_time', '').strip()
        photo_data = data.get('photo_data', None)
        target_person_id = data.get('target_person_id')
        target_person_name = data.get('target_person_name', '').strip()
        
        # Validate image data if provided
        if photo_data:
            validate_image_data(photo_data)

        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        # Log visitor to main visitors table
        c.execute('''INSERT INTO visitors (name, address, purpose, check_in_time, photo_data)
                     VALUES (?, ?, ?, ?, ?)''',
                  (name, address, purpose, check_in_time, photo_data))
        visitor_id = c.lastrowid
        
        # If visiting a specific person, also log to office_notifications for mobile alerts
        if target_person_id and target_person_name:
            notification_id = secrets.token_hex(8)
            c.execute('''INSERT INTO office_notifications 
                         (notification_id, name, address, purpose, check_in_time, 
                          office, photo_data, visitor_type, target_person_id, 
                          target_person_name)
                         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                      (notification_id, name, address, purpose, check_in_time, 
                       target_person_name, photo_data, 'student_visit', target_person_id, 
                       target_person_name))
        
        conn.commit()
        logger.info(f"Visitor logged successfully - ID: {visitor_id}, Name: {name}")
        
        return jsonify({'status': 'ok', 'message': 'Visitor logged successfully', 'id': visitor_id}), 201

    except ValueError as e:
        logger.warning(f"Validation error in log_visitor: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 400
    except sqlite3.IntegrityError as e:
        logger.error(f"Database integrity error in log_visitor: {str(e)}")
        if conn:
            conn.rollback()
        return jsonify({'status': 'error', 'message': 'Database integrity error. Visitor may already exist.'}), 400
    except sqlite3.OperationalError as e:
        logger.error(f"Database operational error in log_visitor: {str(e)}")
        if conn:
            conn.rollback()
        return jsonify({'status': 'error', 'message': 'Database operation failed'}), 500
    except Exception as e:
        logger.error(f"Unexpected error in log_visitor: {str(e)}", exc_info=True)
        if conn:
            conn.rollback()
        return jsonify({'status': 'error', 'message': 'An unexpected error occurred'}), 500
    finally:
        if conn:
            conn.close()


@app.route('/admin/logs', methods=['GET'])
def get_logs():
    """Retrieve visitor logs with optional filtering"""
    if not is_admin_authenticated():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
    
    conn = None
    try:
        start_date = request.args.get('start_date', '').strip() if request.args.get('start_date') else None
        end_date = request.args.get('end_date', '').strip() if request.args.get('end_date') else None
        name_filter = request.args.get('name', '').strip()

        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()

        # Query notifications table which has response status
        query = """SELECT 
                     id, name, address, purpose, check_in_time, photo_data, 
                     target_person_name, response, approval_by_name, created_at, responded_at
                   FROM office_notifications 
                   WHERE visitor_type = 'student_visit'"""
        params = []

        if start_date:
            query += " AND created_at >= ?"
            params.append(start_date)
        if end_date:
            query += " AND created_at <= ?"
            params.append(end_date)
        if name_filter:
            query += " AND name LIKE ?"
            params.append(f"%{name_filter}%")

        query += " ORDER BY created_at DESC"
        c.execute(query, params)
        rows = c.fetchall()
        
        logs = []
        for row in rows:
            logs.append({
                'id': row[0],
                'name': row[1],
                'address': row[2],
                'purpose': row[3],
                'check_in_time': row[4],
                'photo_data': row[5],
                'target_person_name': row[6],
                'response': row[7],
                'approval_by_name': row[8],
                'created_at': row[9],
                'responded_at': row[10]
            })

        logger.info(f"Retrieved {len(logs)} logs for admin user")
        return jsonify({'status': 'ok', 'logs': logs, 'count': len(logs)}), 200

    except sqlite3.OperationalError as e:
        logger.error(f"Database operational error in get_logs: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Database operation failed'}), 500
    except Exception as e:
        logger.error(f"Unexpected error in get_logs: {str(e)}", exc_info=True)
        return jsonify({'status': 'error', 'message': 'An unexpected error occurred'}), 500
    finally:
        if conn:
            conn.close()


@app.route('/admin/logs/delete/<int:log_id>', methods=['DELETE'])
def delete_log(log_id):
    """Delete a visitor log entry from office_notifications table"""
    if not is_admin_authenticated():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
    
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        # Verify log exists before deleting from office_notifications table
        c.execute("SELECT id FROM office_notifications WHERE id = ? AND visitor_type = 'student_visit'", (log_id,))
        if not c.fetchone():
            return jsonify({'status': 'error', 'message': 'Log entry not found'}), 404
        
        # Delete from office_notifications table
        c.execute("DELETE FROM office_notifications WHERE id = ?", (log_id,))
        conn.commit()
        
        logger.info(f"Deleted visitor log - ID: {log_id}")
        return jsonify({'status': 'ok', 'message': 'Log deleted successfully'}), 200

    except sqlite3.OperationalError as e:
        logger.error(f"Database operational error in delete_log: {str(e)}")
        if conn:
            conn.rollback()
        return jsonify({'status': 'error', 'message': 'Database operation failed'}), 500
    except Exception as e:
        logger.error(f"Unexpected error in delete_log: {str(e)}", exc_info=True)
        if conn:
            conn.rollback()
        return jsonify({'status': 'error', 'message': 'An unexpected error occurred'}), 500
    finally:
        if conn:
            conn.close()


# USER MANAGEMENT ENDPOINTS (Students/Institution Members)

@app.route('/api/users/search', methods=['GET'])
def search_users():
    """Search for students/members by name with proper error handling"""
    conn = None
    try:
        query = request.args.get('q', '').strip()
        
        if not query or len(query) < 2:
            return jsonify({'status': 'error', 'message': 'Query must be at least 2 characters'}), 400
        
        # Prevent SQL injection with proper parameterization
        if len(query) > 100:
            return jsonify({'status': 'error', 'message': 'Query is too long'}), 400
        
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        c.execute('''SELECT id, name, role, department, email, phone, year_level
                     FROM users 
                     WHERE (name LIKE ? OR email LIKE ?) 
                     AND is_active = 1
                     LIMIT 10''',
                  (f"%{query}%", f"%{query}%"))
        
        rows = c.fetchall()
        
        users = []
        for row in rows:
            users.append({
                'id': row[0],
                'name': row[1],
                'role': row[2],
                'department': row[3],
                'email': row[4],
                'phone': row[5],
                'year_level': row[6]
            })
        
        logger.info(f"User search performed - Query: '{query}', Results: {len(users)}")
        return jsonify({'status': 'ok', 'users': users}), 200
    
    except sqlite3.OperationalError as e:
        logger.error(f"Database operational error in search_users: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Database search failed'}), 500
    except Exception as e:
        logger.error(f"Unexpected error in search_users: {str(e)}", exc_info=True)
        return jsonify({'status': 'error', 'message': 'An unexpected error occurred'}), 500
    finally:
        if conn:
            conn.close()


@app.route('/api/users/add', methods=['POST'])
def add_user():
    """Add a new student/member to the system (Admin only)"""
    if not is_admin_authenticated():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
    
    conn = None
    try:
        data = request.json
        if not data:
            return jsonify({'status': 'error', 'message': 'No JSON data provided'}), 400
        
        # Validate required fields
        required_fields = ['name', 'email', 'phone', 'role', 'department']
        validate_input(data, required_fields)
        
        name = data.get('name', '').strip()
        email = data.get('email', '').strip()
        phone = data.get('phone', '').strip()
        role = data.get('role', '').strip()
        department = data.get('department', '').strip()
        year_level = data.get('year_level', '').strip() if data.get('year_level') else None
        
        # Validate role
        valid_roles = ['student', 'staff', 'faculty']
        if role not in valid_roles:
            return jsonify({'status': 'error', 'message': f'Invalid role. Must be one of: {", ".join(valid_roles)}'}), 400
        
        # Validate email format (basic check)
        if '@' not in email or '.' not in email:
            return jsonify({'status': 'error', 'message': 'Invalid email format'}), 400
        
        # Validate phone (basic check - at least 7 digits)
        if len(phone.replace(' ', '').replace('-', '').replace('+', '')) < 7:
            return jsonify({'status': 'error', 'message': 'Invalid phone number'}), 400
        
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        c.execute('''INSERT INTO users 
                     (name, email, phone, role, department, year_level)
                     VALUES (?, ?, ?, ?, ?, ?)''',
                  (name, email, phone, role, department, year_level))
        conn.commit()
        user_id = c.lastrowid
        
        logger.info(f"New user added - ID: {user_id}, Name: {name}, Role: {role}")
        
        return jsonify({
            'status': 'ok', 
            'message': f'User {name} added successfully',
            'user_id': user_id
        }), 201
    
    except ValueError as e:
        logger.warning(f"Validation error in add_user: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 400
    except sqlite3.IntegrityError as e:
        logger.error(f"Database integrity error in add_user: {str(e)}")
        if conn:
            conn.rollback()
        if 'UNIQUE constraint failed: users.name' in str(e):
            return jsonify({'status': 'error', 'message': 'Name already exists in the system'}), 400
        elif 'UNIQUE constraint failed: users.email' in str(e):
            return jsonify({'status': 'error', 'message': 'Email already registered'}), 400
        else:
            return jsonify({'status': 'error', 'message': 'User already exists'}), 400
    except sqlite3.OperationalError as e:
        logger.error(f"Database operational error in add_user: {str(e)}")
        if conn:
            conn.rollback()
        return jsonify({'status': 'error', 'message': 'Database operation failed'}), 500
    except Exception as e:
        logger.error(f"Unexpected error in add_user: {str(e)}", exc_info=True)
        if conn:
            conn.rollback()
        return jsonify({'status': 'error', 'message': 'An unexpected error occurred'}), 500
    finally:
        if conn:
            conn.close()


@app.route('/api/mobile-register', methods=['POST'])
def mobile_register():
    """Register a new user on mobile app (first-time use)"""
    try:
        data = request.json
        name = data.get('name', '').strip()
        email = data.get('email', '').strip()
        phone = data.get('phone', '').strip()
        role = data.get('role', 'student').strip()
        department = data.get('department', '').strip()
        year_level = data.get('year_level', '')
        
        if not all([name, email, phone, role, department]):
            return jsonify({'status': 'error', 'message': 'Missing required fields'}), 400
        
        if role not in ['student', 'staff', 'faculty']:
            return jsonify({'status': 'error', 'message': 'Invalid role'}), 400
        
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        try:
            c.execute('''INSERT INTO users 
                         (name, email, phone, role, department, year_level, notification_preference)
                         VALUES (?, ?, ?, ?, ?, ?, ?)''',
                      (name, email, phone, role, department, year_level if year_level else None, 'app'))
            conn.commit()
            user_id = c.lastrowid
            conn.close()
            
            return jsonify({
                'status': 'ok', 
                'message': 'Registration successful',
                'user_id': user_id,
                'name': name
            }), 201
        
        except sqlite3.IntegrityError as e:
            conn.close()
            if 'UNIQUE constraint failed: users.name' in str(e):
                # User with this name already exists - try to update or return their ID
                conn = sqlite3.connect(DB_PATH)
                c = conn.cursor()
                c.execute('SELECT id FROM users WHERE name = ? AND is_active = 1', (name,))
                row = c.fetchone()
                conn.close()
                
                if row:
                    return jsonify({
                        'status': 'ok',
                        'message': 'User already registered',
                        'user_id': row[0],
                        'name': name
                    }), 200
                else:
                    return jsonify({'status': 'error', 'message': 'Name already in use'}), 400
            elif 'UNIQUE constraint failed: users.email' in str(e):
                return jsonify({'status': 'error', 'message': 'Email already registered'}), 400
            else:
                raise
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e), 'traceback': traceback.format_exc()}), 500


@app.route('/api/mobile-login', methods=['POST'])
def mobile_login():
    """Log in an existing mobile app user using name and email"""
    try:
        data = request.json
        name = data.get('name', '').strip()
        email = data.get('email', '').strip()
        
        if not name or not email:
            return jsonify({'status': 'error', 'message': 'Name and email are required'}), 400
        
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        # Find user by name and email
        c.execute('''SELECT id, name, email, phone, role, department, year_level 
                    FROM users WHERE name = ? AND email = ? AND is_active = 1''',
                  (name, email))
        user = c.fetchone()
        
        conn.close()
        
        if user:
            return jsonify({
                'status': 'ok',
                'message': 'Login successful',
                'user_id': user[0],
                'name': user[1],
                'email': user[2],
                'phone': user[3],
                'role': user[4],
                'department': user[5],
                'year_level': user[6]
            }), 200
        else:
            return jsonify({'status': 'error', 'message': 'Invalid name or email. Please check your credentials.'}), 401
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/api/users/list', methods=['GET'])
def list_users():
    """Get all active students/members with notification counts (Admin only)"""
    if not is_admin_authenticated():
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
    
    try:
        department = request.args.get('department', '')
        role = request.args.get('role', '')
        
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        # Query users with notification count
        query = """
            SELECT 
                u.id, 
                u.name, 
                u.email, 
                u.phone, 
                u.role, 
                u.department, 
                u.year_level,
                u.created_at,
                COUNT(on2.id) as notification_count
            FROM users u
            LEFT JOIN office_notifications on2 ON u.id = on2.target_person_id
            WHERE u.is_active = 1
        """
        params = []
        
        if department:
            query += " AND u.department = ?"
            params.append(department)
        
        if role:
            query += " AND u.role = ?"
            params.append(role)
        
        query += " GROUP BY u.id ORDER BY u.name ASC"
        c.execute(query, params)
        rows = c.fetchall()
        conn.close()
        
        users = []
        for row in rows:
            users.append({
                'id': row[0],
                'name': row[1],
                'email': row[2],
                'phone': row[3],
                'role': row[4],
                'department': row[5],
                'year_level': row[6],
                'registration_date': row[7],
                'notification_count': row[8]
            })
        
        return jsonify({'status': 'ok', 'users': users, 'count': len(users)}), 200
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/notify-office', methods=['POST'])
def notify_office():
    """Send a notification based on visitor type (student/member or external)"""
    try:
        data = request.json
        name = data.get('name', '').strip()
        address = data.get('address', '').strip()
        purpose = data.get('purpose', '').strip()
        check_in_time = data.get('check_in_time', '').strip()
        photo_data = data.get('photo_data', None)
        visitor_type = data.get('visitor_type', 'external').strip()
        
        # For student/member visitors
        target_person_id = None
        target_person_name = None
        target_department = None
        office = None
        
        if visitor_type == 'student_visit':
            target_person_id = data.get('target_person_id')
            target_person_name = data.get('target_person_name', '').strip()
            office = target_person_name
            
            if not target_person_id or not target_person_name:
                return jsonify({'status': 'error', 'message': 'Missing target person for student visit'}), 400
        
        elif visitor_type == 'external':
            target_department = data.get('office', '').strip()
            office = target_department
            
            if not target_department:
                return jsonify({'status': 'error', 'message': 'Missing department for external visitor'}), 400
        
        else:
            return jsonify({'status': 'error', 'message': 'Invalid visitor_type'}), 400
        
        if not all([name, address, purpose, check_in_time, office]):
            return jsonify({'status': 'error', 'message': 'Missing required fields'}), 400

        # Generate unique notification ID
        notification_id = secrets.token_hex(8)

        # Store notification in database with visitor type info
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('''INSERT INTO office_notifications 
                     (notification_id, name, address, purpose, check_in_time, 
                      office, photo_data, visitor_type, target_person_id, 
                      target_person_name, target_department)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                  (notification_id, name, address, purpose, check_in_time, 
                   office, photo_data, visitor_type, target_person_id, 
                   target_person_name, target_department))
        conn.commit()
        conn.close()

        return jsonify({
            'status': 'ok', 
            'message': 'Notification sent', 
            'notification_id': notification_id,
            'visitor_type': visitor_type,
            'target': target_person_name or target_department
        }), 200

    except Exception as e:
        tb = traceback.format_exc()
        return jsonify({'status': 'error', 'message': str(e), 'trace': tb}), 500


@app.route('/notification-response', methods=['POST'])
def handle_notification_response():
    """Handle office response to visitor notification (accept or decline)"""
    try:
        data = request.json
        notification_id = data.get('notification_id', '').strip()
        response = data.get('response', '').strip()
        approval_by_id = data.get('approval_by_id')
        approval_by_name = data.get('approval_by_name', '').strip()
        
        if not notification_id or response not in ['accepted', 'declined']:
            return jsonify({'status': 'error', 'message': 'Invalid notification_id or response'}), 400

        # Update notification with response
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('''UPDATE office_notifications 
                     SET response = ?, responded_at = CURRENT_TIMESTAMP,
                         approval_by_id = ?, approval_by_name = ?
                     WHERE notification_id = ?''',
                  (response, approval_by_id, approval_by_name, notification_id))
        conn.commit()
        conn.close()

        return jsonify({'status': 'ok', 'message': f'Response recorded: {response}'}), 200

    except Exception as e:
        tb = traceback.format_exc()
        return jsonify({'status': 'error', 'message': str(e), 'trace': tb}), 500


# TWO-TIER LOGGING SYSTEM ENDPOINTS

@app.route('/api/notifications/<int:person_id>', methods=['GET'])
def get_pending_notifications(person_id):
    """Get pending notifications for a specific faculty/student/staff member"""
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        # Get all pending notifications for this person
        c.execute('''SELECT id, notification_id, name, address, purpose, check_in_time, 
                     photo_data, visitor_type, target_person_id, target_person_name
                     FROM office_notifications 
                     WHERE target_person_id = ? AND response IS NULL AND visitor_type = 'student_visit'
                     ORDER BY created_at DESC''',
                  (person_id,))
        
        rows = c.fetchall()
        conn.close()
        
        notifications = []
        for row in rows:
            notifications.append({
                'id': row[0],
                'notification_id': row[1],
                'visitor_name': row[2],
                'visitor_address': row[3],
                'purpose': row[4],
                'check_in_time': row[5],
                'photo_data': row[6],
                'visitor_type': row[7],
                'target_person_id': row[8],
                'target_person_name': row[9]
            })
        
        return jsonify({'status': 'ok', 'notifications': notifications, 'count': len(notifications)}), 200
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/api/notification-response', methods=['POST'])
def submit_notification_response():
    """Faculty/Student/Staff submits response to visitor notification"""
    try:
        data = request.json
        notification_id = data.get('notification_id', '').strip()
        response = data.get('response', '').strip()
        responder_id = data.get('responder_id')
        responder_name = data.get('responder_name', '').strip()
        
        if not notification_id or response not in ['accepted', 'declined']:
            return jsonify({'status': 'error', 'message': 'Invalid notification_id or response'}), 400
        
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        # Update notification with response
        c.execute('''UPDATE office_notifications 
                     SET response = ?, approval_by_id = ?, approval_by_name = ?, 
                         responded_at = CURRENT_TIMESTAMP
                     WHERE notification_id = ?''',
                  (response, responder_id, responder_name, notification_id))
        
        if c.rowcount == 0:
            conn.close()
            return jsonify({'status': 'error', 'message': 'Notification not found'}), 404
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'status': 'ok',
            'message': f'Notification {response}',
            'notification_id': notification_id,
            'response': response
        }), 200
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/api/check-notification/<notification_id>', methods=['GET'])
def check_notification_decision(notification_id):
    """Check if a notification has been responded to (accepted/declined)"""
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        c.execute('''SELECT response, approval_by_name, responded_at 
                     FROM office_notifications 
                     WHERE notification_id = ?''',
                  (notification_id,))
        
        row = c.fetchone()
        conn.close()
        
        if not row:
            return jsonify({'status': 'error', 'message': 'Notification not found'}), 404
        
        response_status = row[0]
        decided_by = row[1]
        decided_at = row[2]
        
        # If there's a response, return it
        if response_status:
            return jsonify({
                'status': 'ok',
                'response': response_status,
                'decided_by': decided_by,
                'decided_at': decided_at
            }), 200
        else:
            # No response yet
            return jsonify({
                'status': 'ok',
                'response': None,
                'decided_by': None,
                'decided_at': None
            }), 200
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500



@app.route('/api/student-dashboard')
def student_dashboard():
    """Serve a simple web interface for students to check notifications"""
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>Student Notification Dashboard</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body { font-family: 'Segoe UI', Roboto, sans-serif; background: #f0f2f5; padding: 20px; }
            .container { max-width: 500px; margin: 0 auto; }
            .header { background: linear-gradient(135deg, #3b82f6 0%, #1e40af 100%); color: white; 
                     padding: 20px; border-radius: 10px; margin-bottom: 20px; text-align: center; }
            .h1 { font-size: 1.5rem; margin-bottom: 10px; }
            .input-group { display: flex; gap: 10px; margin-bottom: 20px; }
            input { flex: 1; padding: 12px; border: 1px solid #ddd; border-radius: 6px; 
                   font-size: 16px; }
            button { padding: 12px 20px; background: #3b82f6; color: white; border: none; 
                    border-radius: 6px; cursor: pointer; font-weight: 600; }
            button:hover { background: #1e40af; }
            .notification { background: white; padding: 15px; margin-bottom: 15px; border-radius: 8px; 
                          border-left: 4px solid #3b82f6; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }
            .notification h3 { margin-bottom: 10px; color: #1f2937; }
            .notification p { margin: 5px 0; color: #666; font-size: 14px; }
            .buttons { display: flex; gap: 10px; margin-top: 12px; }
            .btn-accept { flex: 1; padding: 10px; background: #10b981; color: white; 
                        border: none; border-radius: 6px; cursor: pointer; font-weight: 600; }
            .btn-accept:hover { background: #059669; }
            .btn-decline { flex: 1; padding: 10px; background: #ef4444; color: white; 
                         border: none; border-radius: 6px; cursor: pointer; font-weight: 600; }
            .btn-decline:hover { background: #dc2626; }
            .empty { text-align: center; color: #999; padding: 40px 20px; }
            .status { padding: 15px; border-radius: 6px; margin-bottom: 20px; text-align: center; 
                     font-weight: 600; display: none; }
            .status.success { background: #d1fae5; color: #065f46; }
            .status.error { background: #fee2e2; color: #991b1b; }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>📱 Visitor Notifications</h1>
                <p>Check who's looking for you</p>
            </div>
            
            <div class="input-group">
                <input type="number" id="personId" placeholder="Enter your User ID" value="1">
                <button onclick="loadNotifications()">Load</button>
            </div>
            
            <div id="status" class="status"></div>
            <div id="notificationsContainer"></div>
        </div>
        
        <script>
            async function loadNotifications() {
                const personId = document.getElementById('personId').value.trim();
                if (!personId) {
                    showStatus('Please enter your User ID', 'error');
                    return;
                }
                
                try {
                    const response = await fetch(`/api/notifications/${personId}`);
                    const data = await response.json();
                    
                    if (data.status === 'ok') {
                        displayNotifications(data.notifications, personId);
                    } else {
                        showStatus('Error: ' + data.message, 'error');
                    }
                } catch (err) {
                    showStatus('Error loading notifications: ' + err.message, 'error');
                }
            }
            
            function displayNotifications(notifications, personId) {
                const container = document.getElementById('notificationsContainer');
                
                if (!notifications || notifications.length === 0) {
                    container.innerHTML = '<div class="empty">No pending notifications</div>';
                    return;
                }
                
                let html = '';
                notifications.forEach(notif => {
                    html += `
                        <div class="notification">
                            <h3>👤 ${notif.visitor_name} is here for you</h3>
                            <p><strong>Purpose:</strong> ${notif.purpose}</p>
                            <p><strong>Time:</strong> ${notif.check_in_time}</p>
                            <p><strong>Address:</strong> ${notif.visitor_address}</p>
                            <div class="buttons">
                                <button class="btn-accept" onclick="respondToNotification('${notif.notification_id}', 'accepted', ${personId})">
                                    ✓ Accept
                                </button>
                                <button class="btn-decline" onclick="respondToNotification('${notif.notification_id}', 'declined', ${personId})">
                                    ✗ Reject
                                </button>
                            </div>
                        </div>
                    `;
                });
                container.innerHTML = html;
            }
            
            async function respondToNotification(notificationId, response, personId) {
                try {
                    const resp = await fetch('/api/notification-response', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            notification_id: notificationId,
                            response: response,
                            responder_id: personId,
                            responder_name: 'User ' + personId
                        })
                    });
                    
                    const data = await resp.json();
                    if (data.status === 'ok') {
                        showStatus('Response recorded: ' + response, 'success');
                        setTimeout(() => loadNotifications(), 1000);
                    } else {
                        showStatus('Error: ' + data.message, 'error');
                    }
                } catch (err) {
                    showStatus('Error submitting response: ' + err.message, 'error');
                }
            }
            
            function showStatus(msg, type) {
                const status = document.getElementById('status');
                status.textContent = msg;
                status.className = 'status ' + type;
                status.style.display = 'block';
            }
            
            // Auto-load when page loads
            window.addEventListener('load', () => {
                if (document.getElementById('personId').value) {
                    loadNotifications();
                }
            });
        </script>
    </body>
    </html>
    '''


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
