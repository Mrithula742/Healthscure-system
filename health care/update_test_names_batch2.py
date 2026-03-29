import sqlite3
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('test_name_updates_batch2.log'),
        logging.StreamHandler()
    ]
)

# Database connection
conn = sqlite3.connect('hospital.db')
cursor = conn.cursor()

logging.info("=" * 60)
logging.info("Checking current database state - Batch 2")
logging.info("=" * 60)

# First, let's see what we have for these specific patients
target_patients = ['Sarah Connor', 'Natasha Romanoff', 'Peter Parker', 'Wanda Maximoff']

cursor.execute("""
    SELECT p.name, p.patient_id, lr.id, lr.test_type, lr.status
    FROM lab_request lr
    JOIN patient p ON lr.patient_id = p.id
    WHERE p.name IN (?, ?, ?, ?)
    ORDER BY p.name
""", target_patients)

current_requests = cursor.fetchall()
logging.info("Current lab requests for target patients:")
for row in current_requests:
    logging.info(f"  {row[0]} (ID: {row[1]}) - Request #{row[2]}: {row[3]} [{row[4]}]")

logging.info("=" * 60)
logging.info("Starting test name updates - Batch 2")
logging.info("=" * 60)

# Define the updates for batch 2
updates = [
    {
        'patient_name': 'Sarah Connor',
        'new_test': 'COVID'
    },
    {
        'patient_name': 'Natasha Romanoff',
        'new_test': 'Hematology'
    },
    {
        'patient_name': 'Peter Parker',
        'new_test': 'Blood sugar test'
    },
    {
        'patient_name': 'Wanda Maximoff',
        'new_test': 'Serology and immunology'
    }
]

# Perform updates
for update in updates:
    patient_name = update['patient_name']
    new_test = update['new_test']
    
    try:
        # First, get the patient ID
        cursor.execute("SELECT id, patient_id FROM patient WHERE name = ?", (patient_name,))
        patient_result = cursor.fetchone()
        
        if patient_result:
            patient_db_id, patient_id = patient_result
            
            # Get the lab request for this patient
            cursor.execute(
                "SELECT id, test_type FROM lab_request WHERE patient_id = ?",
                (patient_db_id,)
            )
            lab_request = cursor.fetchone()
            
            if lab_request:
                lab_request_id, current_test_type = lab_request
                
                # Update the test type
                cursor.execute(
                    "UPDATE lab_request SET test_type = ? WHERE id = ?",
                    (new_test, lab_request_id)
                )
                
                conn.commit()
                
                logging.info(f"✓ Updated {patient_name} (ID: {patient_id})")
                logging.info(f"  Old: {current_test_type}")
                logging.info(f"  New: {new_test}")
                logging.info(f"  Lab Request ID: {lab_request_id}")
                logging.info("-" * 60)
            else:
                logging.warning(f"✗ No lab request found for {patient_name}")
                logging.info("-" * 60)
        else:
            logging.warning(f"✗ Patient not found: {patient_name}")
            logging.info("-" * 60)
            
    except Exception as e:
        logging.error(f"✗ Error updating {patient_name}: {str(e)}")
        logging.info("-" * 60)

# Verify the updates
logging.info("=" * 60)
logging.info("Verification: Updated lab requests - Batch 2")
logging.info("=" * 60)

cursor.execute("""
    SELECT p.name, p.patient_id, lr.test_type, lr.status
    FROM lab_request lr
    JOIN patient p ON lr.patient_id = p.id
    WHERE p.name IN (?, ?, ?, ?)
    ORDER BY p.name
""", target_patients)

results = cursor.fetchall()
for row in results:
    logging.info(f"Patient: {row[0]} (ID: {row[1]})")
    logging.info(f"  Test: {row[2]}")
    logging.info(f"  Status: {row[3]}")
    logging.info("-" * 60)

# Show all current lab requests for complete overview
logging.info("=" * 60)
logging.info("Complete Overview: All Lab Requests")
logging.info("=" * 60)

cursor.execute("""
    SELECT p.name, p.patient_id, lr.test_type, lr.status
    FROM lab_request lr
    JOIN patient p ON lr.patient_id = p.id
    ORDER BY p.name
""")

all_results = cursor.fetchall()
for row in all_results:
    logging.info(f"{row[0]} (ID: {row[1]}) → {row[2]} [{row[3]}]")

conn.close()

logging.info("=" * 60)
logging.info("Batch 2 update process completed successfully")
logging.info("=" * 60)
