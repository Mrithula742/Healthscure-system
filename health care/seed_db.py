from app import app
from models import db, User, Patient, MedicalRecord, LabRequest, AuditLog, Inventory
from werkzeug.security import generate_password_hash
import random
from datetime import datetime

def seed():
    with app.app_context():
        print("🧹 Cleaning Database...")
        db.drop_all()
        db.create_all()
        
        print("👥 Creating Medical Staff...")
        # Accounts
        users = [
            User(username='admin', password_hash=generate_password_hash('admin123'), role='admin'),
            User(username='reception', password_hash=generate_password_hash('reception123'), role='receptionist'),
            User(username='nurse', password_hash=generate_password_hash('nurse123'), role='nurse'),
            User(username='labtech', password_hash=generate_password_hash('labtech123'), role='lab_tech'),
            User(username='drsmith', password_hash=generate_password_hash('password'), role='doctor'), # Lead Doctor
            User(username='drhouse', password_hash=generate_password_hash('password'), role='doctor'),
            User(username='drgrey', password_hash=generate_password_hash('password'), role='doctor'),
        ]
        db.session.add_all(users)
        db.session.commit()
        
        main_doc = User.query.filter_by(username='drsmith').first()

        print("🏥 Admitting Patients (Complex Cases)...")
        # 6 Diverse Patients with Real Conditions
        patients_data = [
            {
                "id": "P001", "name": "Sarah Connor", "age": 34, "gender": "Female", "bed": "ICU-01",
                "condition": "Severe Tachycardia", 
                "diagnosis": "Supraventricular Tachycardia (SVT) with underlying mitral valve prolapse.",
                "rx": "Adenosine 6mg IV push. Monitor ECG continuously.",
                "notes": "Patient reports palpitations and dizziness. Immediate cardioversion may be required if drug therapy fails."
            },
            {
                "id": "P002", "name": "Walter White", "age": 52, "gender": "Male", "bed": "ONCO-A",
                "condition": "Lung Carcinoma", 
                "diagnosis": "Stage IIIA Non-Small Cell Lung Cancer (Adenocarcinoma).",
                "rx": "Cisplatin-based chemotherapy + Radiation Therapy cycle 1.",
                "notes": "Patient showing signs of respiratory distress. O2 saturation 92% on room air."
            },
            {
                "id": "P003", "name": "Eleven Ives", "age": 14, "gender": "Female", "bed": "PED-04",
                "condition": "Epilepsy", 
                "diagnosis": "Juvenile Myoclonic Epilepsy triggered by photic stimulation.",
                "rx": "Levetiracetam 500mg BID. Avoid strobe lights.",
                "notes": "Seizure activity recorded at 03:00 AM. EEG scheduled for tomorrow."
            },
            {
                "id": "P004", "name": "Bruce Wayne", "age": 41, "gender": "Male", "bed": "TRA-09",
                "condition": "Multiple Fractures", 
                "diagnosis": "Comminuted fracture of the right tibia. Rib fractures (3rd, 4th, 5th).",
                "rx": "Morphine 4mg IV Q4H PRN. Prep for ORIF surgery.",
                "notes": "Patient highly resistant to pain medication. Verify history of substance use."
            },
            {
                "id": "P005", "name": "Diana Prince", "age": 300, "description_age": 30, "gender": "Female", "bed": "ISO-X",
                "condition": "Unknown Pathogen", 
                "diagnosis": "Viral Hemorrhagic Fever (Origin Unknown). Bio-safety Level 4.",
                "rx": "Ribavirin IV + Aggressive fluid resuscitation.",
                "notes": "Strict quarantine. CDC notified. Patient temperature spiking to 105F."
            },
            {
                "id": "P006", "name": "Tony Stark", "age": 45, "gender": "Male", "bed": "VIP-01",
                "condition": "Metal Toxicity", 
                "diagnosis": "Palladium poisoning secondary to chest implant degradation.",
                "rx": "Lithium Dioxide injection (Experimental). Chelation therapy.",
                "notes": "Patient vital signs fluctuating. Requesting immediate lab analysis of blood toxicity levels."
            },
            # --- NEW PATIENTS (Appointments) ---
            {
                "id": "P007", "name": "Steve Rogers", "age": 95, "description_age": 95, "gender": "Male", "bed": "Outpatient",
                "condition": "Annual Checkup", 
                "diagnosis": "Reason for Visit: Annual physical examination and Super Soldier Serum stability monitoring.",
                "rx": "N/A - Initial Consultation",
                "notes": "Previous Hospital Visits: Walter Reed Medical Center (2023), SHIELD Medical Facility (2024). No major health concerns reported."
            },
            {
                "id": "P008", "name": "Natasha Romanoff", "age": 32, "gender": "Female", "bed": "Outpatient",
                "condition": "Sports Injury Consultation", 
                "diagnosis": "Reason for Visit: Right shoulder pain after training exercise. Seeking evaluation.",
                "rx": "N/A - Awaiting Examination",
                "notes": "Previous Hospital Visits: Moscow General Hospital (2020), SHIELD Medical (2023). History of minor joint injuries."
            },
            {
                "id": "P009", "name": "Peter Parker", "age": 18, "gender": "Male", "bed": "PED-05",
                "condition": "Allergic Reaction", 
                "diagnosis": "Reason for Visit: Unusual reaction to spider bite. Experiencing tingling and heightened sensory perception.",
                "rx": "N/A - First Visit",
                "notes": "Previous Hospital Visits: Queens General Hospital (2022 - broken arm), Midtown Medical Clinic (2024 - flu). No known allergies prior to this incident."
            },
            {
                "id": "P010", "name": "Bruce Banner", "age": 40, "gender": "Male", "bed": "ISO-Gamma",
                "condition": "Stress Management", 
                "diagnosis": "Reason for Visit: Anxiety-related heart palpitations. Requesting stress evaluation and anger management resources.",
                "rx": "N/A - Consultation Scheduled",
                "notes": "Previous Hospital Visits: Culver University Medical (2021), Betty Ross Memorial Hospital (2023). History of radiation exposure - requires specialized monitoring."
            },
            {
                "id": "P011", "name": "Wanda Maximoff", "age": 28, "gender": "Female", "bed": "Psych-01",
                "condition": "Chronic Headaches", 
                "diagnosis": "Reason for Visit: Recurring severe migraines with visual disturbances. Seeking neurological consultation.",
                "rx": "N/A - New Patient Intake",
                "notes": "Previous Hospital Visits: Sokovia Regional Hospital (2019), Avengers Medical Wing (2023). Family history of neurological conditions."
            }
        ]

        for p_data in patients_data:
            # Determine if this is an outpatient/new patient (P007 onwards)
            is_new_patient = p_data["id"] >= "P007"
            
            p = Patient(
                patient_id=p_data["id"],
                name=p_data["name"],
                age=p_data.get("description_age", p_data["age"]),
                gender=p_data["gender"],
                bed_number="N/A" if is_new_patient else p_data["bed"],
                assigned_doctor_id=main_doc.id,
                visit_type="Appointment" if is_new_patient else ("Emergency" if "Trauma" in p_data["bed"] or "ICU" in p_data["bed"] else "Inpatient"),
                status="New Patient" if is_new_patient else "Admitted"
            )
            db.session.add(p)
            db.session.commit()
            
            # Encrypted Record
            rec = MedicalRecord(patient_id=p.id)
            rec.set_data(
                diagnosis=p_data["diagnosis"],
                prescription=p_data["rx"],
                lab_reports=f"Initial Workup: {p_data['condition']} confirmed.",
                notes=p_data["notes"]
            )
            db.session.add(rec)
            
            # Create patient-specific lab requests for demo
            test_type_map = {
                "P001": "Blood Test (CBC)",  # Sarah Connor
                "P002": "Blood Test (CBC)",  # Walter White
                "P003": "Lipid Profile",     # Eleven Ives
                "P004": "Liver Function Test", # Bruce Wayne
                "P005": "Infection Related Test", # Diana Prince
                "P006": "Hormones and Special Test", # Tony Stark
                "P007": "X-Ray (Chest)",     # Steve Rogers
                "P008": "MRI Scan",          # Natasha Romanoff
                "P009": "Blood Test (CBC)",  # Peter Parker
                "P010": "Heart Related Test", # Bruce Banner
                "P011": "Urinalysis"         # Wanda Maximoff
            }
            
            req = LabRequest(
                patient_id=p.id,
                doctor_id=main_doc.id,
                test_type=test_type_map.get(p_data["id"], "Comprehensive Metabolic Panel") + (" (Routine)" if p.id > 6 else " (Urgent)"),
                status='Pending'
            )
            db.session.add(req)
        
        print("📦 Stocking Inventory...")
        inventory_items = [
            {"name": "Surgical Masks", "cat": "PPE", "qty": 1500, "unit": "units"},
            {"name": "Nitrile Gloves (M)", "cat": "PPE", "qty": 500, "unit": "pairs"},
            {"name": "Syringes (5ml)", "cat": "Medical Supplies", "qty": 50, "unit": "units"}, # Low Stock
            {"name": "Paracetamol (500mg)", "cat": "Pharmacy", "qty": 2000, "unit": "strips"},
            {"name": "IV Fluid (Saline)", "cat": "Medical Supplies", "qty": 45, "unit": "bags"},
            {"name": "Oxygen Cylinders", "cat": "Equipment", "qty": 8, "unit": "tanks"}, # Low Stock
            {"name": "Bandages", "cat": "Medical Supplies", "qty": 300, "unit": "rolls"},
            {"name": "Defibrillator", "cat": "Equipment", "qty": 3, "unit": "units"},
            {"name": "Antiseptic Solution", "cat": "Pharmacy", "qty": 0, "unit": "bottles"}, # Out of Stock
        ]

        for item in inventory_items:
            inv = Inventory(
                item_name=item["name"],
                category=item["cat"],
                quantity=item["qty"],
                unit=item["unit"]
            )
            inv.update_status()
            db.session.add(inv)

        db.session.commit()
        print("✅ Database Seeded with Professional Case Data!")

if __name__ == '__main__':
    seed()
