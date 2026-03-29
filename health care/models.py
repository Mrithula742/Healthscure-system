from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from utils import encrypt_data, decrypt_data
import logging

# Initialize Logger
logger = logging.getLogger(__name__)

db = SQLAlchemy()

class User(db.Model):
    """
    User Model.
    Represents system users with Role-Based Access Control (RBAC).
    """
    __tablename__ = 'user'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # e.g., 'admin', 'doctor'
    
    def __repr__(self):
        return f"<User {self.username} ({self.role})>"

class Patient(db.Model):
    """
    Patient Model.
    Stores operational, non-sensitive demographic data.
    """
    __tablename__ = 'patient'
    
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.String(20), unique=True, nullable=False, index=True) # P001
    name = db.Column(db.String(100), nullable=False)
    age = db.Column(db.Integer)
    gender = db.Column(db.String(10))
    bed_number = db.Column(db.String(10))
    assigned_doctor_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    visit_type = db.Column(db.String(20)) 
    status = db.Column(db.String(20), default='Admitted')
    
    # New Fields
    phone = db.Column(db.String(20))
    address = db.Column(db.String(200))
    email = db.Column(db.String(120))
    dob = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    doctor = db.relationship('User', backref='patients')
    medical_records = db.relationship('MedicalRecord', backref='patient', uselist=False, cascade="all, delete-orphan")
    lab_requests = db.relationship('LabRequest', backref='patient', cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Patient {self.patient_id} - {self.name}>"

class MedicalRecord(db.Model):
    """
    Medical Record Model.
    CRITICAL: All fields here MUST be encrypted at rest.
    """
    __tablename__ = 'medical_record'
    
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    
    # Encrypted Fields (stored as ciphertext strings)
    diagnosis_encrypted = db.Column(db.Text, nullable=True)
    prescription_encrypted = db.Column(db.Text, nullable=True)
    lab_reports_encrypted = db.Column(db.Text, nullable=True)
    treatment_notes_encrypted = db.Column(db.Text, nullable=True)
    
    def set_data(self, diagnosis=None, prescription=None, lab_reports=None, notes=None):
        """
        Encrypts provided plaintext data before assignment.
        """
        try:
            if diagnosis:
                self.diagnosis_encrypted = encrypt_data(diagnosis)
            if prescription:
                self.prescription_encrypted = encrypt_data(prescription)
            if lab_reports:
                self.lab_reports_encrypted = encrypt_data(lab_reports)
            if notes:
                self.treatment_notes_encrypted = encrypt_data(notes)
        except Exception as e:
            logger.error(f"Error encrypting medical record for Patient ID {self.patient_id}: {e}")
            raise

    def get_decrypted_data(self) -> dict:
        """
        Returns a dictionary of decrypted plaintext values.
        """
        return {
            "diagnosis": decrypt_data(self.diagnosis_encrypted) if self.diagnosis_encrypted else "",
            "prescription": decrypt_data(self.prescription_encrypted) if self.prescription_encrypted else "",
            "lab_reports": decrypt_data(self.lab_reports_encrypted) if self.lab_reports_encrypted else "",
            "treatment_notes": decrypt_data(self.treatment_notes_encrypted) if self.treatment_notes_encrypted else ""
        }

class AuditLog(db.Model):
    """
    Audit Log Model.
    Immutable record of security-critical actions (e.g., Decryption).
    """
    __tablename__ = 'audit_log'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    username = db.Column(db.String(80))
    role = db.Column(db.String(20))
    action = db.Column(db.String(200))
    patient_id = db.Column(db.String(20))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class LabRequest(db.Model):
    """
    Lab Request Model.
    Handles workflow between Doctors and Lab Technicians.
    """
    __tablename__ = 'lab_request'
    
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'))
    doctor_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    test_type = db.Column(db.String(100))
    status = db.Column(db.String(20), default='Pending')
    report_content_encrypted = db.Column(db.Text, nullable=True)
    
    doctor = db.relationship('User', backref='lab_requests')
    
    def set_report(self, content):
        self.report_content_encrypted = encrypt_data(content)

class NurseVitals(db.Model):
    """
    Nurse Vitals Model.
    Stores vital signs entered by nurses.
    CRITICAL: Data is encrypted at rest. Nurses have WRITE-ONLY access to the ciphertext.
    """
    __tablename__ = 'nurse_vitals'
    
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    nurse_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    # Encrypted Vitals Data
    vitals_encrypted = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_vitals(self, temp, bp, heart_rate, o2, notes):
        """Encrypts vitals before storage."""
        data = f"Temp: {temp}°C | BP: {bp} | HR: {heart_rate} bpm | O2: {o2}% | Notes: {notes}"
        self.vitals_encrypted = encrypt_data(data)

class DoctorAlert(db.Model):
    """
    Doctor Alert Model.
    Operational alerts raised by nurses. Operational data is NOT encrypted to ensure speed.
    """
    __tablename__ = 'doctor_alert'
    
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    nurse_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    severity = db.Column(db.String(20)) # Low, Medium, High
    reason = db.Column(db.String(100))
    message = db.Column(db.Text)
    status = db.Column(db.String(20), default='Active') # Active, Resolved
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    patient = db.relationship('Patient', backref='alerts')
    nurse = db.relationship('User', backref='raised_alerts')

class Inventory(db.Model):
    """
    Inventory Model.
    Tracks hospital supplies and equipment.
    """
    __tablename__ = 'inventory'
    
    id = db.Column(db.Integer, primary_key=True)
    item_name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50))
    quantity = db.Column(db.Integer, default=0)
    unit = db.Column(db.String(20)) # e.g., 'boxes', 'units', 'liters'
    status = db.Column(db.String(20)) # 'In Stock', 'Low Stock', 'Out of Stock'
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)

    def update_status(self):
        if self.quantity == 0:
            self.status = 'Out of Stock'
        elif self.quantity < 10:
            self.status = 'Low Stock'
        else:
            self.status = 'In Stock'
