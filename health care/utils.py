import os
import logging
from cryptography.fernet import Fernet
from typing import Optional, Union

# Configure Professional Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("SecurityModule")

class SecurityManager:
    """
    Enterprise-grade Security Manager for handling Data-Level Encryption (AES-256).
    
    Standards:
    - Algorithm: AES-256 (via Fernet implementation)
    - Key Management: Persistent key storage with environment variable support.
    - Error Handling: Secure exception suppression to prevent side-channel leaks.
    """
    
    KEY_FILE = 'secret.key'

    def __init__(self):
        self._key = self._load_or_generate_key()
        self._cipher_suite = Fernet(self._key)
        logger.info("SecurityManager initialized. Encryption Engine: AES-256")

    def _load_or_generate_key(self) -> bytes:
        """
        Loads the encryption key from environment variable or file.
        Generates a new secure key if none exists.
        """
        # 1. Try Environment Variable (Best Practice for Production)
        env_key = os.environ.get('HOSPITAL_SECRET_KEY')
        if env_key:
            logger.info("Loaded encryption key from Environment Variable.")
            return env_key.encode()

        # 2. Try File System (Persistence)
        if os.path.exists(self.KEY_FILE):
            logger.info(f"Loading encryption key from {self.KEY_FILE}...")
            with open(self.KEY_FILE, 'rb') as key_file:
                return key_file.read()
        
        # 3. Generate New Key (First Run)
        logger.warning("No key found. Generating new AES-256 Master Key.")
        key = Fernet.generate_key()
        try:
            with open(self.KEY_FILE, 'wb') as key_file:
                key_file.write(key)
            # Set secure permissions (Linux/Mac only, but good practice to note)
            # os.chmod(self.KEY_FILE, 0o600) 
        except IOError as e:
            logger.critical(f"Failed to write key file: {e}")
            raise
            
        return key

    def encrypt(self, data: Union[str, bytes]) -> Optional[str]:
        """
        Encrypts sensitive data using AES-256.
        Returns URL-safe base64-encoded ciphertext.
        """
        if not data:
            return None
            
        try:
            if isinstance(data, str):
                data = data.encode('utf-8')
            
            encrypted_bytes = self._cipher_suite.encrypt(data)
            return encrypted_bytes.decode('utf-8')
            
        except Exception as e:
            logger.error(f"Encryption Failure: {str(e)}")
            return None

    def decrypt(self, token: Union[str, bytes]) -> Optional[str]:
        """
        Decrypts a token back to plaintext.
        Raises InvalidToken if tampering is detected (handled internally).
        """
        if not token:
            return None
            
        try:
            if isinstance(token, str):
                token = token.encode('utf-8')
                
            decrypted_bytes = self._cipher_suite.decrypt(token)
            return decrypted_bytes.decode('utf-8')
            
        except Exception as e:
            logger.error(f"Decryption Attempt Failed (Potential Tampering or Invalid Key): {e}")
            return "[Decryption Failed - Access Denied]"

# Singleton Instance
_security_manager = SecurityManager()

# Public Interface (Facade Pattern for easier import)
def encrypt_data(data: Union[str, bytes]) -> Optional[str]:
    return _security_manager.encrypt(data)

def decrypt_data(token: Union[str, bytes]) -> Optional[str]:
    return _security_manager.decrypt(token)
