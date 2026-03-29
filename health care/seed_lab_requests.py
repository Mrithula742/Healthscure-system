"""
Seed Lab Requests Script
Creates 11 pending lab test requests for demonstration
"""
from app import app, db
from models import LabRequest, Patient, User
from datetime import datetime

def seed_lab_requests():
    with app.app_context():
        # Clear existing pending requests (optional - comment out if you want to keep existing)
        # LabRequest.query.filter_by(status='Pending').delete()
        
        # Get all patients and a doctor
        patients = Patient.query.all()
        doctor = User.query.filter_by(role='doctor').first()
        
        if not doctor:
            print("Error: No doctor found in database. Please run seed_db.py first.")
            return
        
        if not patients:
            print("Error: No patients found in database. Please run seed_db.py first.")
            return
        
        # Define 11 different test types
        test_types = [
            'Blood tests (Routine)',
            'Hematology (Urgent)',
            'Blood sugar (Routine)',
            'Serology and immunology (Routine)',
            'Blood Test (Urgent)',
            'X-Ray (Routine)',
            'MRI (Urgent)',
            'Urinalysis (Routine)',
            'COVID-19 PCR (Urgent)',
            'Biopsy (Routine)',
            'Lipid Profile (Routine)'
        ]
        
        # Check how many pending requests already exist
        existing_pending = LabRequest.query.filter_by(status='Pending').count()
        print(f"Existing pending requests: {existing_pending}")
        
        # Create 11 pending lab requests
        requests_created = 0
        for i, test_type in enumerate(test_types):
            # Cycle through patients if we have fewer than 11 patients
            patient = patients[i % len(patients)]
            
            # Check if this exact request already exists
            existing = LabRequest.query.filter_by(
                patient_id=patient.id,
                test_type=test_type,
                status='Pending'
            ).first()
            
            if not existing:
                new_request = LabRequest(
                    patient_id=patient.id,
                    doctor_id=doctor.id,
                    test_type=test_type,
                    status='Pending'
                )
                db.session.add(new_request)
                requests_created += 1
                print(f"✓ Created: {test_type} for {patient.name} ({patient.patient_id})")
            else:
                print(f"- Skipped (already exists): {test_type} for {patient.name}")
        
        db.session.commit()
        
        # Verify
        total_pending = LabRequest.query.filter_by(status='Pending').count()
        print(f"\n{'='*60}")
        print(f"Lab Requests Seeding Complete!")
        print(f"{'='*60}")
        print(f"New requests created: {requests_created}")
        print(f"Total pending requests in database: {total_pending}")
        print(f"{'='*60}")
        
        # Show all pending requests
        print("\nAll Pending Lab Requests:")
        pending_requests = LabRequest.query.filter_by(status='Pending').all()
        for idx, req in enumerate(pending_requests, 1):
            print(f"{idx}. {req.test_type} - Patient: {req.patient.name} ({req.patient.patient_id}) - Doctor: Dr. {req.doctor.username}")

if __name__ == '__main__':
    seed_lab_requests()
