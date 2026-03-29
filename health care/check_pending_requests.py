"""
Check pending lab requests in the database
"""
from app import app, db
from models import LabRequest

def check_pending_requests():
    with app.app_context():
        pending = LabRequest.query.filter_by(status='Pending').all()
        print(f"\n{'='*70}")
        print(f"PENDING LAB REQUESTS: {len(pending)} total")
        print(f"{'='*70}\n")
        
        for idx, req in enumerate(pending, 1):
            print(f"{idx:2d}. [{req.id:3d}] {req.test_type:40s} | Patient: {req.patient.name:20s} ({req.patient.patient_id})")
        
        print(f"\n{'='*70}")

if __name__ == '__main__':
    check_pending_requests()
