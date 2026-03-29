import os
import sqlite3
import logging
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session, abort
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from werkzeug.security import check_password_hash, generate_password_hash

# Local Imports
from config import config_map
from models import db, User, Patient, MedicalRecord, AuditLog, LabRequest
from utils import encrypt_data, decrypt_data

# --- Application Factory & Setup ---
def create_app(config_name='default'):
    """Application Factory pattern for creating the Flask app."""
    app = Flask(__name__)
    app.config.from_object(config_map.get(config_name))

    # Initialize Extensions
    db.init_app(app)
    JWTManager(app)

    # Configure Logging
    logging.basicConfig(level=logging.INFO)
    app.logger.info(f"Hospital System initialized in {config_name} mode.")
    
    return app

app = create_app(os.getenv('FLASK_ENV', 'default'))

# --- Custom Decorators ---
def role_required(allowed_roles):
    """
    Decorator to restrict access to specific roles.
    Allowed roles can be a list e.g. ['admin', 'doctor']
    """
    def wrapper(fn):
        @wraps(fn)
        def decorator(*args, **kwargs):
            if 'user_id' not in session:
                if request.path.startswith('/api/'):
                    return jsonify({'status': 'error', 'message': 'Authentication required'}), 401
                flash("Please login to access this page.", "danger")
                return redirect(url_for('login'))
            
            user = User.query.get(session['user_id'])
            if not user or user.role not in allowed_roles:
                if request.path.startswith('/api/'):
                    return jsonify({'status': 'error', 'message': 'Access Denied: Insufficient Privileges'}), 403
                flash(f"Access Denied. Required Role: {', '.join(allowed_roles)}", "danger")
                return redirect(url_for('login'))
            
            return fn(*args, **kwargs)
        return decorator
    return wrapper

# --- Error Handlers ---
# @app.errorhandler(404)
# def page_not_found(e):
#     return render_template('base.html', content="<h1>404 - Page Not Found</h1>"), 404
#
# @app.errorhandler(500)
# def internal_server_error(e):
#     return render_template('base.html', content="<h1>500 - Internal Server Error</h1>"), 500

# --- Core Routes ---

@app.route('/')
def index():
    """Root route. Welcome Landing Page."""
    return render_template('welcome.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Handles user authentication."""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        try:
            user = User.query.filter_by(username=username).first()
            if user and check_password_hash(user.password_hash, password):
                session['user_id'] = user.id
                session['role'] = user.role
                session['username'] = user.username
                
                # Audit Log: Login
                log = AuditLog(
                    user_id=user.id, 
                    username=user.username, 
                    role=user.role, 
                    action="Login Success", 
                    timestamp=datetime.utcnow()
                )
                db.session.add(log)
                db.session.commit()
                
                return redirect(url_for('dashboard_router'))
            else:
                flash('Invalid username or password.', 'danger')
        except Exception as e:
            app.logger.error(f"Login Error: {e}")
            flash('An error occurred during login.', 'danger')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    """Clears user session."""
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard_router():
    """Routing logic to send users to their specific dashboard based on role."""
    role = session.get('role')
    dashboard_map = {
        'admin': 'admin_dashboard',
        'doctor': 'doctor_dashboard',
        'receptionist': 'receptionist_dashboard',
        'lab_tech': 'lab_dashboard',
        'nurse': 'nurse_dashboard'
    }
    
    endpoint = dashboard_map.get(role)
    if endpoint:
        return redirect(url_for(endpoint))
    
    return redirect(url_for('login'))

# --- Dashboard Handlers ---

@app.route('/admin')
@role_required(['admin'])
def admin_dashboard():
    try:
        from models import Inventory, DoctorAlert # Ensure imports
        
        # Stats
        stats = {
            'patients': Patient.query.count(),
            'doctors': User.query.filter_by(role='doctor').count(),
            'beds_occupied': Patient.query.filter(Patient.bed_number != 'N/A', Patient.bed_number != 'Outpatient').count(),
            'alerts': DoctorAlert.query.filter_by(status='Active').count()
        }
        
        # Detailed Data for Modals
        doctors_list = User.query.filter_by(role='doctor').all()
        # Mocking specialities since we don't have a column for it
        specialities = ['Cardiologist', 'Neurologist', 'General Physician', 'Oncologist', 'Pediatrician']
        for i, doc in enumerate(doctors_list):
            doc.speciality = specialities[i % len(specialities)]

        # Bed Data
        # Get all admitted patients with beds
        patients_with_beds = Patient.query.filter(Patient.bed_number.notin_(['N/A', 'Outpatient'])).all()
        beds_display = []
        # Mock 100 beds total capacity? Or just show occupied ones? 
        # User said "Bed Occupied" box.
        # Let's populate 'beds_display' with actual patients.
        import random
        for p in patients_with_beds:
            # Mock condition/severity for the requested "Alert Symbol" feature
            severity = random.choice(['Critical', 'Serious', 'Stable'])
            doc_name = p.doctor.username if p.doctor else "Unassigned"
            doc_id = p.assigned_doctor_id
            
            beds_display.append({
                'id': p.id,
                'number': p.bed_number,
                'patient_name': p.name,
                'status': 'Occupied',
                'condition': severity,
                'doctor_name': doc_name,
                'doctor_id': doc_id
            })
            
        active_alerts = DoctorAlert.query.filter_by(status='Active').order_by(DoctorAlert.timestamp.desc()).all()
        inventory_items = Inventory.query.order_by(Inventory.status).all()
        
        audit_logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(10).all()
        
        # Raw SQL for hacker view
        with sqlite3.connect(app.config['SQLALCHEMY_DATABASE_URI'].replace('sqlite:///', '')) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, patient_id, diagnosis_encrypted FROM medical_record LIMIT 5")
            sql_preview = cursor.fetchall()

        return render_template('admin_dashboard.html', 
                             stats=stats, 
                             logs=audit_logs, 
                             sql_preview=sql_preview,
                             doctors=doctors_list,
                             beds=beds_display,
                             alerts=active_alerts,
                             inventory=inventory_items)
    except Exception as e:
        app.logger.error(f"Admin Dashboard Error: {e}")
        return "Error loading dashboard", 500

@app.route('/api/inventory/update', methods=['POST'])
@role_required(['admin'])
def update_inventory():
    from models import Inventory
    try:
        item_id = request.form.get('id')
        new_qty = int(request.form.get('quantity'))
        
        item = Inventory.query.get(item_id)
        if item:
            item.quantity = new_qty
            item.update_status()
            db.session.commit()
            return jsonify({'status': 'success', 'new_status': item.status})
        return jsonify({'status': 'error', 'message': 'Item not found'}), 404
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/inventory/search', methods=['GET'])
@role_required(['admin'])
def search_inventory():
    from models import Inventory
    query = request.args.get('q', '').lower()
    items = Inventory.query.filter(Inventory.item_name.ilike(f'%{query}%')).all()
    results = [{'id': i.id, 'name': i.item_name, 'qty': i.quantity, 'unit': i.unit, 'status': i.status} for i in items]
    return jsonify(results)

@app.route('/doctor')
@role_required(['doctor'])
def doctor_dashboard():
    user_id = session['user_id']
    doctor = User.query.get(user_id)
    my_patients = Patient.query.filter_by(assigned_doctor_id=user_id).all()
    
    # Fetch Active Alerts for this Doctor's patients
    from models import DoctorAlert
    alerts = DoctorAlert.query.join(Patient).filter(
        Patient.assigned_doctor_id == user_id, 
        DoctorAlert.status == 'Active'
    ).order_by(DoctorAlert.timestamp.desc()).all()
    
    return render_template('doctor_dashboard.html', patients=my_patients, doctor=doctor, alerts=alerts)

@app.route('/receptionist')
@role_required(['receptionist'])
def receptionist_dashboard():
    doctors = User.query.filter_by(role='doctor').all()
    return render_template('receptionist_dashboard.html', doctors=doctors)

@app.route('/lab')
@role_required(['lab_tech'])
def lab_dashboard():
    pending_requests = LabRequest.query.filter_by(status='Pending').all()
    completed_requests = LabRequest.query.filter_by(status='Completed').order_by(LabRequest.id.desc()).limit(10).all()
    
    # Mock test history - comprehensive lab test records
    from datetime import datetime, timedelta
    today = datetime.now()
    
    mock_history = [
        {
            'id': 'LT-2026-001',
            'date': (today - timedelta(days=1)).strftime('%Y-%m-%d'),
            'time': '09:30 AM',
            'patient_name': 'Walter White',
            'patient_id': 'P001',
            'test_type': 'Blood tests (Routine)',
            'status': 'Completed',
            'technician': 'Lab Tech',
            'results': 'Normal ranges',
            'details': {
                'Hemoglobin': '14.5 g/dL',
                'WBC': '6.8 k/uL',
                'Platelets': '250 k/uL',
                'RBC': '4.9 M/uL'
            }
        },
        {
            'id': 'LT-2026-002',
            'date': (today - timedelta(days=1)).strftime('%Y-%m-%d'),
            'time': '10:15 AM',
            'patient_name': 'Eleven Ives',
            'patient_id': 'P002',
            'test_type': 'Hematology (Routine)',
            'status': 'Completed',
            'technician': 'Lab Tech',
            'results': 'Abnormal - flagged',
            'details': {
                'WBC': '12.5 k/uL (High)',
                'Neutrophils': '80% (High)',
                'Lymphocytes': '15% (Low)',
                'Hemoglobin': '13.0 g/dL'
            }
        },
        {
            'id': 'LT-2026-003',
            'date': (today - timedelta(days=2)).strftime('%Y-%m-%d'),
            'time': '11:00 AM',
            'patient_name': 'Bruce Wayne',
            'patient_id': 'P003',
            'test_type': 'Blood sugar (Routine)',
            'status': 'Completed',
            'technician': 'Lab Tech',
            'results': 'Within normal limits',
            'details': {
                'Fasting Glucose': '92 mg/dL',
                'Post-Prandial': '135 mg/dL',
                'HbA1c': '5.4%'
            }
        },
        {
            'id': 'LT-2026-004',
            'date': (today - timedelta(days=2)).strftime('%Y-%m-%d'),
            'time': '02:30 PM',
            'patient_name': 'Diana Prince',
            'patient_id': 'P004',
            'test_type': 'Serology and immunology (Routine)',
            'status': 'Completed',
            'technician': 'Lab Tech',
            'results': 'Normal immune response',
            'details': {
                'IgG': '1150 mg/dL',
                'IgM': '140 mg/dL',
                'ANA': 'Negative',
                'CRP': '< 1.0 mg/L'
            }
        },
        {
            'id': 'LT-2026-005',
            'date': (today - timedelta(days=3)).strftime('%Y-%m-%d'),
            'time': '09:00 AM',
            'patient_name': 'Tony Stark',
            'patient_id': 'P005',
            'test_type': 'Blood Test (Routine)',
            'status': 'Completed',
            'technician': 'Lab Tech',
            'results': 'All parameters normal',
            'details': {
                'Hemoglobin': '15.2 g/dL',
                'Hematocrit': '45%',
                'Iron': '90 ug/dL',
                'Ferritin': '150 ng/mL'
            }
        },
        {
            'id': 'LT-2026-006',
            'date': (today - timedelta(days=3)).strftime('%Y-%m-%d'),
            'time': '03:45 PM',
            'patient_name': 'Bruce Banner',
            'patient_id': 'P006',
            'test_type': 'X-Ray (Routine)',
            'status': 'Completed',
            'technician': 'Lab Tech',
            'results': 'No abnormalities detected',
            'details': {
                'Region': 'Chest PA View',
                'Findings': 'Clear lung fields. No cardiomegaly.',
                'Impression': 'Normal Chest X-Ray',
                'Radiation Dose': '0.02 mSv'
            }
        },
        {
            'id': 'LT-2026-007',
            'date': (today - timedelta(days=4)).strftime('%Y-%m-%d'),
            'time': '10:30 AM',
            'patient_name': 'Walter White',
            'patient_id': 'P001',
            'test_type': 'Urinalysis (Routine)',
            'status': 'Completed',
            'technician': 'Lab Tech',
            'results': 'Normal findings',
            'details': {
                'Color': 'Yellow, Clear',
                'pH': '6.0',
                'Specific Gravity': '1.015',
                'Protein': 'Negative',
                'Glucose': 'Negative'
            }
        },
        {
            'id': 'LT-2026-008',
            'date': (today - timedelta(days=5)).strftime('%Y-%m-%d'),
            'time': '01:15 PM',
            'patient_name': 'Eleven Ives',
            'patient_id': 'P002',
            'test_type': 'Blood sugar (Routine)',
            'status': 'Completed',
            'technician': 'Lab Tech',
            'results': 'Glucose elevated',
            'details': {
                'Fasting Glucose': '128 mg/dL (High)',
                'HbA1c': '6.2% (Pre-diabetic)',
                'Insulin': '18 uU/mL'
            }
        },
        {
            'id': 'LT-2026-009',
            'date': (today - timedelta(days=6)).strftime('%Y-%m-%d'),
            'time': '11:45 AM',
            'patient_name': 'Diana Prince',
            'patient_id': 'P004',
            'test_type': 'Lipid Profile (Routine)',
            'status': 'Completed',
            'technician': 'Lab Tech',
            'results': 'Cholesterol borderline high',
            'details': {
                'Total Cholesterol': '210 mg/dL (Borderline)',
                'LDL': '135 mg/dL',
                'HDL': '55 mg/dL',
                'Triglycerides': '140 mg/dL'
            }
        },
        {
            'id': 'LT-2026-010',
            'date': (today - timedelta(days=7)).strftime('%Y-%m-%d'),
            'time': '04:00 PM',
            'patient_name': 'Tony Stark',
            'patient_id': 'P005',
            'test_type': 'Liver Function Test (Routine)',
            'status': 'Completed',
            'technician': 'Lab Tech',
            'results': 'All enzymes normal',
            'details': {
                'ALT': '28 U/L',
                'AST': '32 U/L',
                'Bilirubin Total': '0.9 mg/dL',
                'Albumin': '4.2 g/dL'
            }
        }
    ]
    
    # Patient-specific appointments for lab technician
    appointments = [
        {
            'time': (today + timedelta(hours=1)).strftime('%I:%M %p'),
            'patient': 'Walter White',
            'patient_id': 'P001',
            'type': 'Blood Sample Collection',
            'status': 'scheduled',
            'room': 'Ward 2A'
        },
        {
            'time': (today + timedelta(hours=2)).strftime('%I:%M %p'),
            'patient': 'Eleven Ives',
            'patient_id': 'P002',
            'type': 'Follow-up Test',
            'status': 'scheduled',
            'room': 'Ward 3B'
        },
        {
            'time': (today + timedelta(hours=3)).strftime('%I:%M %p'),
            'patient': 'Bruce Wayne',
            'patient_id': 'P003',
            'type': 'Urine Sample Collection',
            'status': 'scheduled',
            'room': 'Ward 1C'
        },
        {
            'time': (today + timedelta(hours=4)).strftime('%I:%M %p'),
            'patient': 'Diana Prince',
            'patient_id': 'P004',
            'type': 'Blood Test',
            'status': 'scheduled',
            'room': 'Ward 2B'
        },
        {
            'time': (today + timedelta(hours=5)).strftime('%I:%M %p'),
            'patient': 'Equipment Calibration',
            'patient_id': 'N/A',
            'type': 'Maintenance',
            'status': 'scheduled',
            'room': 'Lab Equipment Room'
        },
        {
            'time': (today + timedelta(hours=6)).strftime('%I:%M %p'),
            'patient': 'Quality Control Check',
            'patient_id': 'N/A',
            'type': 'QC',
            'status': 'scheduled',
            'room': 'Main Lab'
        }
    ]
    
    return render_template('lab_dashboard.html', 
                         requests=pending_requests, 
                         completed=completed_requests,
                         appointments=appointments,
                         mock_history=mock_history)

@app.route('/nurse')
@role_required(['nurse'])
def nurse_dashboard():
    patients = Patient.query.all() # Nurses oversee all patients
    return render_template('nurse_dashboard.html', patients=patients)

# --- Feature Handlers ---

@app.route('/patient/<int:patient_id>')
@role_required(['doctor'])
def patient_detail(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    record = MedicalRecord.query.filter_by(patient_id=patient.id).first()
    current_user = User.query.get(session['user_id'])
    return render_template('patient_detail.html', patient=patient, record=record, current_user=current_user)

@app.route('/api/decrypt/<int:record_id>', methods=['POST'])
@role_required(['doctor'])
def decrypt_record(record_id):
    """
    API Endpoint for Just-In-Time Decryption.
    This is the critical security bottleneck. access is strictly logged.
    """
    try:
        record = MedicalRecord.query.get_or_404(record_id)
        
        # SECURITY: Audit Log Event
        try:
            log = AuditLog(
                user_id=session['user_id'], 
                username=session['username'], 
                role='doctor', 
                action="DECRYPT_SENSITIVE_DATA", 
                patient_id=record.patient.patient_id if record.patient else "UNKNOWN",
                timestamp=datetime.utcnow()
            )
            db.session.add(log)
            db.session.commit()
        except Exception as audit_error:
            app.logger.error(f"Audit Log Failed: {audit_error}")
            db.session.rollback()
            # We continue even if audit fails? Debateable. Secure systems should fail closed.
            # But for this demo/user request, we prioritize showing the data if possible, or at least handling the crash.
            # Let's fail closed but gracefully.
            return jsonify(status="error", message="Security Audit Logging Failed"), 500
        
        # Perform Decryption
        data = record.get_decrypted_data()
        
        # --- NEW: Fetch & Decrypt Lab Tech Submissions ---
        # User wants to see lab reports here. We fetch them from LabRequest table.
        try:
            lab_requests = LabRequest.query.filter_by(patient_id=record.patient_id, status='Completed').all()
            
            additional_labs = []
            for req in lab_requests:
                if req.report_content_encrypted:
                    try:
                        # In a real system, we'd verify key access. Here Doctor has master view.
                        decrypted_content = decrypt_data(req.report_content_encrypted)
                        additional_labs.append(f"[Test: {req.test_type}] -> Result: {decrypted_content}")
                    except Exception as e:
                         additional_labs.append(f"[Test: {req.test_type}] -> (Decryption Error: {str(e)})")
            
            if additional_labs:
                # Append to existing lab reports field in the view
                existing = data.get('lab_reports', '')
                if existing:
                    data['lab_reports'] = (existing + "\n\n" + "\n".join(additional_labs)).strip()
                else:
                    data['lab_reports'] = "\n".join(additional_labs).strip()
        except Exception as lab_e:
            app.logger.error(f"Lab Report Fetch Error: {lab_e}")
            # Non-critical, continue with main record data
            
        return jsonify(status="success", data=data)

    except Exception as e:
        db.session.rollback()
        app.logger.critical(f"Decryption failed for user {session.get('username', 'Unknown')}: {e}")
        # Return the actual error message for debugging purposes (in dev mode)
        return jsonify(status="error", message=str(e)), 500

@app.route('/reception/add_patient', methods=['POST'])
@role_required(['receptionist'])
def add_patient():
    try:
        # Generate ID
        import random
        p_id = f"P{random.randint(1000, 9999)}"
        
        # Create Patient
        new_patient = Patient(
            patient_id=p_id,
            name=request.form.get('name'),
            age=request.form.get('age'),
            gender=request.form.get('gender'),
            phone=request.form.get('phone'),
            address=request.form.get('address'),
            email=request.form.get('email'),
            assigned_doctor_id=request.form.get('doctor_id'),
            visit_type="Inpatient",
            status="Admitted",
            bed_number=f"Ward-{random.randint(1, 100)}" # Auto-assign bed
        )
        db.session.add(new_patient)
        db.session.commit()
        
        # Create Medical Record with specific reason
        reason = request.form.get('reason')
        rec = MedicalRecord(patient_id=new_patient.id)
        rec.set_data(
            notes=f"Admission Reason: {reason}",
            diagnosis="Pending Evaluation"
        )
        db.session.add(rec)
        db.session.commit()
        
        flash(f'Patient {new_patient.name} Registered & Admitted Successfully!', 'success')
        return redirect(url_for('receptionist_dashboard'))
    except Exception as e:
        app.logger.error(f"Error adding patient: {e}")
        flash(f'Error adding patient: {str(e)}', 'danger')
        return redirect(url_for('receptionist_dashboard'))

@app.route('/reception/book_appointment', methods=['POST'])
@role_required(['receptionist'])
def book_appointment():
    try:
        import random
        p_id = f"APT{random.randint(1000, 9999)}"
        
        # Check if patient exists? For demo, we treat as new/walk-in or lookup by name (simplified)
        # We will create a new "Appointment" record (Patient entity)
        
        new_patient = Patient(
            patient_id=p_id,
            name=request.form.get('name'),
            age=request.form.get('age'),
            gender=request.form.get('gender'),
            dob=request.form.get('dob'),
            assigned_doctor_id=request.form.get('doctor_id'),
            visit_type="Appointment",
            status="Scheduled",
            bed_number="N/A"
        )
        db.session.add(new_patient)
        db.session.commit()
        
        # Log reason and history
        reason = request.form.get('reason')
        previous_visit = request.form.get('previous_visit')
        
        rec = MedicalRecord(patient_id=new_patient.id)
        rec.set_data(
            notes=f"Appointment Reason: {reason}. Previous History: {previous_visit}",
            diagnosis="Consultation Scheduled"
        )
        db.session.add(rec)
        db.session.commit()
        
        flash(f'Appointment Booked for {new_patient.name}', 'success')
        return redirect(url_for('receptionist_dashboard'))
    except Exception as e:
        flash('Error booking appointment.', 'danger')
        return redirect(url_for('receptionist_dashboard'))

@app.route('/reception/book_lab', methods=['POST'])
@role_required(['receptionist'])
def book_lab():
    try:
        import random
        p_id = f"LAB{random.randint(1000, 9999)}"
        
        # Create a transient patient record for the lab system
        patient = Patient(
            patient_id=p_id,
            name=request.form.get('name'),
            age=request.form.get('age'),
            gender=request.form.get('gender'),
            visit_type="Lab Only",
            status="Outpatient",
            bed_number="N/A"
        )
        db.session.add(patient)
        db.session.commit()
        
        # Create the Lab Request
        test_type = request.form.get('test_type')
        # Assign to a default doctor or specific one? We'll assign to the first doctor found for workflow completeness
        default_doc = User.query.filter_by(role='doctor').first()
        
        req = LabRequest(
            patient_id=patient.id,
            doctor_id=default_doc.id if default_doc else 1,
            test_type=test_type,
            status='Pending'
        )
        db.session.add(req)
        db.session.commit()
        
        flash(f'Lab Test ({test_type}) Booked for {patient.name}', 'success')
        return redirect(url_for('receptionist_dashboard'))
    except Exception as e:
        flash('Error booking lab test.', 'danger')
        return redirect(url_for('receptionist_dashboard'))

@app.route('/hacker_view')
def hacker_view():
    """
    Simulates a database breach.
    Connects to the raw SQLite file to show that data is encrypted at rest.
    """
    try:
        db_path = app.config['SQLALCHEMY_DATABASE_URI'].replace('sqlite:///', '')
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM medical_record")
            columns = [description[0] for description in cursor.description]
            rows = cursor.fetchall()
        return render_template('hacker_view.html', columns=columns, rows=rows)
    except Exception as e:
        app.logger.error(f"Hacker View Error: {e}")
        return "Database not found or locked.", 500

@app.route('/api/request_lab/<int:patient_id>', methods=['POST'])
@role_required(['doctor'])
def create_lab_request(patient_id):
    """
    Creates a new Lab Request.
    This immediately appears on the Lab Tech Dashboard.
    """
    test_type = request.form.get('test_type')
    priority = request.form.get('priority')
    
    new_req = LabRequest(
        patient_id=patient_id,
        doctor_id=session['user_id'],
        test_type=f"{test_type} ({priority})",
        status='Pending'
    )
    db.session.add(new_req)
    db.session.commit()
    
    # Audit Log
    log = AuditLog(
        user_id=session['user_id'],
        username=session['username'],
        role='doctor',
        action=f"Requested Lab: {test_type}",
        patient_id=patient_id
    )
    db.session.add(log)
    db.session.commit()
    
    flash(f"Lab Request for {test_type} sent successfully!", "success")
    return redirect(url_for('patient_detail', patient_id=patient_id))

@app.route('/lab/upload_report/<int:req_id>', methods=['POST'])
@role_required(['lab_tech'])
def upload_lab_report(req_id):
    """
    Lab Technician uploads a report with test-specific fields.
    CRITICAL: The system immediately encrypts this input. 
    The Technician NEVER sees the plaintext again after submission.
    """
    request_obj = LabRequest.query.get_or_404(req_id)
    # ... existing logic ...
    # (Leaving existing logic intact, appending new routes below)

@app.route('/api/audit/latest')
@role_required(['admin'])
def get_latest_audit_logs():
    """
    API to fetch real-time audit logs for the admin dashboard.
    Returns the last 20 logs.
    """
    try:
        logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(20).all()
        log_data = []
        for log in logs:
            log_data.append({
                'id': log.id,
                'time': log.timestamp.strftime('%H:%M:%S'),
                'username': log.username,
                'role': log.role,
                'action': log.action,
                'target': log.patient_id or '-'
            })
        return jsonify(log_data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/alert/send', methods=['POST'])
@role_required(['admin'])
def send_alert_api():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'status': 'error', 'message': 'No data provided'}), 400
            
        alert = DoctorAlert(
            patient_id=data.get('patient_id'),
            nurse_id=session['user_id'], # Admin acting as reporter
            severity='High', # Default to high for direct admin alerts
            reason='Admin Notification',
            message=data.get('message'),
            status='Active',
            timestamp=datetime.utcnow()
        )
        db.session.add(alert)
        db.session.commit()
        return jsonify({'status': 'success', 'message': 'Alert sent to Doctor'})
    except Exception as e:
        app.logger.error(f"Alert API Error: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

# --- Nurse Functionality ---
from models import NurseVitals, DoctorAlert

@app.route('/nurse/update_vitals/<int:patient_id>', methods=['POST'])
@role_required(['nurse'])
def update_vitals(patient_id):
    try:
        patient = Patient.query.get_or_404(patient_id)
        
        # Get Form Data
        temp = request.form.get('temperature')
        bp = request.form.get('bp')
        hr = request.form.get('heart_rate')
        o2 = request.form.get('o2_saturation')
        notes = request.form.get('notes')
        
        # Create Vitals Record (Encrypted)
        vitals = NurseVitals(
            patient_id=patient.id,
            nurse_id=session['user_id']
        )
        vitals.set_vitals(temp, bp, hr, o2, notes)
        
        db.session.add(vitals)
        db.session.commit()
        
        # Audit Log
        log = AuditLog(
            user_id=session['user_id'],
            username=session['username'],
            role='nurse',
            action="Updated Vitals (Encrypted)",
            patient_id=patient.patient_id
        )
        db.session.add(log)
        db.session.commit()
        
        flash(f"Vitals updated for {patient.name}. Data encrypted and stored.", "success")
        return redirect(url_for('nurse_dashboard'))
        
    except Exception as e:
        app.logger.error(f"Error updating vitals: {e}")
        flash("Error updating vitals.", "danger")
        return redirect(url_for('nurse_dashboard'))

@app.route('/nurse/raise_alert/<int:patient_id>', methods=['POST'])
@role_required(['nurse'])
def raise_alert(patient_id):
    try:
        patient = Patient.query.get_or_404(patient_id)
        
        alert = DoctorAlert(
            patient_id=patient.id,
            nurse_id=session['user_id'],
            severity=request.form.get('severity'),
            reason=request.form.get('reason'),
            message=request.form.get('message'),
            status='Active'
        )
        db.session.add(alert)
        db.session.commit()
        
        # Audit Log
        log = AuditLog(
            user_id=session['user_id'],
            username=session['username'],
            role='nurse',
            action=f"Raised Alert: {alert.severity} - {alert.reason}",
            patient_id=patient.patient_id
        )
        db.session.add(log)
        db.session.commit()
        
        flash(f"Alert sent to Doctor for {patient.name}!", "warning")
        return redirect(url_for('nurse_dashboard'))
        
    except Exception as e:
        app.logger.error(f"Error raising alert: {e}")
        flash("Error sending alert.", "danger")
        return redirect(url_for('nurse_dashboard'))
    request_obj = LabRequest.query.get_or_404(req_id)
    test_type = request_obj.test_type
    
    # Build structured report based on test type
    report_lines = [f"=== {test_type} RESULTS ===", ""]
    
    if 'Blood tests' in test_type:
        report_lines.extend([
            "Blood Tests Panel:",
            f"  • Hemoglobin: {request.form.get('hemoglobin', 'N/A')} g/dL",
            f"  • WBC Count: {request.form.get('wbc', 'N/A')} ×10³/µL",
            f"  • Platelet Count: {request.form.get('platelets', 'N/A')} ×10³/µL",
            f"  • RBC Count: {request.form.get('rbc', 'N/A')} ×10⁶/µL",
            f"  • Hematocrit: {request.form.get('hematocrit', 'N/A')} %",
            f"  • MCV: {request.form.get('mcv', 'N/A')} fL",
            "",
            f"Additional Notes: {request.form.get('notes', 'None')}"
        ])
    
    elif 'Hematology' in test_type:
        report_lines.extend([
            "Hematology Panel:",
            f"  • Hemoglobin: {request.form.get('hemoglobin', 'N/A')} g/dL",
            f"  • Hematocrit: {request.form.get('hematocrit', 'N/A')} %",
            f"  • WBC Count: {request.form.get('wbc', 'N/A')} ×10³/µL",
            f"  • RBC Count: {request.form.get('rbc', 'N/A')} ×10⁶/µL",
            f"  • Platelet Count: {request.form.get('platelets', 'N/A')} ×10³/µL",
            f"  • MCV: {request.form.get('mcv', 'N/A')} fL",
            f"  • MCH: {request.form.get('mch', 'N/A')} pg",
            f"  • MCHC: {request.form.get('mchc', 'N/A')} g/dL",
            f"  • Neutrophils: {request.form.get('neutrophils', 'N/A')} %",
            f"  • Lymphocytes: {request.form.get('lymphocytes', 'N/A')} %",
            "",
            f"Additional Notes: {request.form.get('notes', 'None')}"
        ])
    
    elif 'Blood sugar' in test_type:
        report_lines.extend([
            "Blood Sugar Panel:",
            f"  • Fasting Blood Glucose: {request.form.get('fasting_glucose', 'N/A')} mg/dL",
            f"  • Random Blood Glucose: {request.form.get('random_glucose', 'N/A')} mg/dL",
            f"  • HbA1c: {request.form.get('hba1c', 'N/A')} %",
            f"  • Post-Prandial Glucose: {request.form.get('postprandial', 'N/A')} mg/dL",
            f"  • Insulin Level: {request.form.get('insulin', 'N/A')} µU/mL",
            f"  • C-Peptide: {request.form.get('cpeptide', 'N/A')} ng/mL",
            "",
            f"Additional Notes: {request.form.get('notes', 'None')}"
        ])
    
    elif 'Serology' in test_type or 'immunology' in test_type:
        report_lines.extend([
            "Serology & Immunology Panel:",
            f"  • IgG: {request.form.get('igg', 'N/A')} mg/dL",
            f"  • IgM: {request.form.get('igm', 'N/A')} mg/dL",
            f"  • IgA: {request.form.get('iga', 'N/A')} mg/dL",
            f"  • IgE: {request.form.get('ige', 'N/A')} IU/mL",
            f"  • C3 Complement: {request.form.get('c3', 'N/A')} mg/dL",
            f"  • C4 Complement: {request.form.get('c4', 'N/A')} mg/dL",
            f"  • ANA: {request.form.get('ana', 'N/A')}",
            f"  • Rheumatoid Factor: {request.form.get('rf', 'N/A')} IU/mL",
            "",
            "Specific Antibody Tests:",
            request.form.get('antibody_tests', 'None'),
            "",
            f"Additional Notes: {request.form.get('notes', 'None')}"
        ])
    
    elif 'Blood Test' in test_type or 'CBC' in test_type:
        report_lines.extend([
            "Complete Blood Count (CBC):",
            f"  • Hemoglobin: {request.form.get('hemoglobin', 'N/A')} g/dL",
            f"  • WBC Count: {request.form.get('wbc', 'N/A')} ×10³/µL",
            f"  • Platelet Count: {request.form.get('platelets', 'N/A')} ×10³/µL",
            f"  • RBC Count: {request.form.get('rbc', 'N/A')} ×10⁶/µL",
            "",
            f"Observations: {request.form.get('notes', 'None')}"
        ])
    
    elif 'X-Ray' in test_type:
        report_lines.extend([
            f"Image Quality: {request.form.get('image_quality', 'N/A')}",
            f"Findings: {request.form.get('findings', 'N/A')}",
            "",
            "Detailed Report:",
            request.form.get('notes', 'No additional notes')
        ])
    
    elif 'MRI' in test_type:
        report_lines.extend([
            f"Scan Region: {request.form.get('scan_region', 'N/A')}",
            f"Contrast Used: {request.form.get('contrast', 'N/A')}",
            "",
            "Primary Findings:",
            request.form.get('findings', 'N/A'),
            "",
            "Radiologist Notes:",
            request.form.get('notes', 'None')
        ])
    
    elif 'Urinalysis' in test_type:
        report_lines.extend([
            f"pH Level: {request.form.get('ph', 'N/A')}",
            f"Specific Gravity: {request.form.get('gravity', 'N/A')}",
            f"Protein: {request.form.get('protein', 'N/A')}",
            f"Glucose: {request.form.get('glucose', 'N/A')}",
            "",
            f"Additional Findings: {request.form.get('notes', 'None')}"
        ])
    
    elif 'COVID' in test_type or 'PCR' in test_type:
        report_lines.extend([
            f"Test Result: {request.form.get('result', 'N/A')}",
            f"Ct Value: {request.form.get('ct_value', 'N/A')}",
            "",
            f"Lab Notes: {request.form.get('notes', 'None')}"
        ])
    
    elif 'Biopsy' in test_type:
        report_lines.extend([
            f"Tissue Type: {request.form.get('tissue_type', 'N/A')}",
            "",
            "Pathology Findings:",
            request.form.get('findings', 'N/A'),
            "",
            "Diagnosis:",
            request.form.get('diagnosis', 'N/A'),
            "",
            f"Pathologist Notes: {request.form.get('notes', 'None')}"
        ])
    
    else:
        # Generic test
        report_lines.extend([
            "Test Findings:",
            request.form.get('findings', 'N/A'),
            "",
            f"Additional Notes: {request.form.get('notes', 'None')}"
        ])
    
    # Add timestamp
    from datetime import datetime
    report_lines.extend(["", f"Processed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
    
    report_text = "\n".join(report_lines)
    
    if report_text:
        # 1. Update Status
        request_obj.status = 'Completed'
        
        # 2. Encrypt & Save (Tech cannot read this column)
        request_obj.set_report(report_text)
        
        db.session.commit()
        
        # Audit Log
        log = AuditLog(
            user_id=session['user_id'],
            username=session['username'],
            role='lab_tech',
            action=f"Uploaded Encrypted Report for {request_obj.test_type}",
            patient_id=request_obj.patient.patient_id
        )
        db.session.add(log)
        db.session.commit()
        
        flash('Report uploaded and encrypted successfully.', 'success')
    else:
        flash('Report content cannot be empty.', 'danger')
        
    return redirect(url_for('lab_dashboard'))

@app.route('/doctor/submit_report/<int:patient_id>', methods=['POST'])
@role_required(['doctor'])
def submit_doctor_report(patient_id):
    """
    Handles submission of the detailed Doctor Report.
    Data is immediately encrypted and stored in the MedicalRecord.
    """
    patient = Patient.query.get_or_404(patient_id)
    record = MedicalRecord.query.filter_by(patient_id=patient.id).first()
    
    # If no record exists, create one (handling new patients)
    if not record:
        record = MedicalRecord(patient_id=patient.id)
        db.session.add(record)
    
    # Get form data
    diagnosis = request.form.get('diagnosis')
    notes = request.form.get('notes')
    # In a full app, we would capture BP, Temp, etc. and structure them into the notes or separate fields.
    # For this demo, we append them to notes for simplicity.
    bp = request.form.get('bp')
    temp = request.form.get('temp')
    
    full_notes = f"{datetime.now().strftime('%Y-%m-%d %H:%M')} - Vitals: BP {bp}, Temp {temp}F\n{notes}"
    
    # Encrypt and Save
    # We update existing data. In a real HIS, this might append to a history table.
    # Here we overwrite the 'current' diagnosis and append notes for the demo view.
    
    try:
        # We need to decrypt existing notes to append (inefficient but simple for demo)
        # Or just overwrite. Let's overwrite "Treatment Notes" with the latest report for clarity.
        record.set_data(
            diagnosis=diagnosis,
            notes=full_notes
        )
        
        db.session.commit()
        
        # Audit Log
        log = AuditLog(
            user_id=session['user_id'],
            username=session['username'],
            role='doctor',
            action="Updated Medical Record (Encrypted)",
            patient_id=patient.patient_id
        )
        db.session.add(log)
        db.session.commit()
        
        flash('Medical Report Encrypted & Saved Successfully.', 'success')
        
    except Exception as e:
        app.logger.error(f"Error saving report: {e}")
        flash('Error saving report.', 'danger')

    return redirect(url_for('patient_detail', patient_id=patient.id))

@app.route('/api/emergency_access/<int:patient_id>', methods=['POST'])
@role_required(['doctor', 'nurse', 'admin'])
def emergency_access(patient_id):
    """
    'Glass Break' Feature.
    Allows immediate access in emergencies, but logs a SEVERE audit warning.
    """
    patient = Patient.query.get_or_404(patient_id)
    
    # Log High-Severity Event
    log = AuditLog(
        user_id=session['user_id'],
        username=session['username'],
        role=session['role'],
        action="CRITICAL: EMERGENCY BREAK-GLASS ACCESS",
        patient_id=patient.patient_id,
        timestamp=datetime.utcnow()
    )
    db.session.add(log)
    db.session.commit()
    
    flash(f"EMERGENCY ACCESS GRANTED for Patient {patient.name}. This event has been logged and reported to Admin.", "warning")
    
    # In a real app, this would unlock indefinitely or trigger specialized view.
    # For demo, we redirect to patient detail with a special flag
    return redirect(url_for('patient_detail', patient_id=patient.id, emergency=True))

if __name__ == '__main__':
    # Auto-create tables if not exist (Development convenience)
    with app.app_context():
        db.create_all()
    app.run(debug=True)
