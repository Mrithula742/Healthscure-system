from utils import encrypt_data, decrypt_data
import time

def run_demo():
    print("\n🔐 SECURE HOSPITAL SYSTEM - ENCRYPTION DEMO 🔐")
    print("=================================================")
    
    # 1. Input
    original_data = "Patient diagnosed with Stage 2 Diabetes"
    print(f"\n1️⃣  DOCTOR ENTERS DATA:\n   '{original_data}'")
    time.sleep(1.5)

    # 2. Encryption
    print(f"\n2️⃣  SYSTEM ENCRYPTS (AES-256) BEFORE SAVING TO DB:")
    encrypted_data = encrypt_data(original_data)
    print(f"   [CIPHERTEXT]: {encrypted_data}")
    print("   (This random string is what is actually stored in the SQL file)")
    time.sleep(1.5)

    # 3. Simulation
    print(f"\n3️⃣  HACKER VIEW (IF DATABASE IS STOLEN):")
    print(f"   Cannot read data. Only sees: {encrypted_data[:30]}...")
    time.sleep(1.5)

    # 4. Decryption
    print(f"\n4️⃣  AUTHORIZED DECRYPTION (JUST-IN-TIME):")
    decrypted_data = decrypt_data(encrypted_data)
    print(f"   [PLAINTEXT]: {decrypted_data}")
    
    print("\n✅ Demo Complete: Proof of Data-Level Encryption")
    print("=================================================")

if __name__ == "__main__":
    run_demo()
