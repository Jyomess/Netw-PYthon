"""
Configuration module for Azure Sentinel Webhook Log Ingester
Handles environment variables and configuration validation
"""

import os
from typing import Dict, Optional

class Config:
    """Configuration class for the webhook application"""
    
    # Required Azure Sentinel configuration
    DCE_ENDPOINT = os.environ.get('DCE_ENDPOINT')
    DCR_IMMUTABLE_ID = os.environ.get('DCR_IMMUTABLE_ID')
    STREAM_NAME = os.environ.get('STREAM_NAME')
    
    # Azure authentication (optional - will use managed identity if not provided)
    AZURE_TENANT_ID = os.environ.get('AZURE_TENANT_ID')
    AZURE_CLIENT_ID = os.environ.get('AZURE_CLIENT_ID')
    AZURE_CLIENT_SECRET = os.environ.get('AZURE_CLIENT_SECRET')
    
    # Flask configuration
    DEBUG = os.environ.get('DEBUG', 'False').lower() in ['true', '1', 'yes']
    HOST = os.environ.get('HOST', '0.0.0.0')
    PORT = int(os.environ.get('PORT', 8000))
    
    # Logging configuration
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()
    
    @classmethod
    def validate_required_config(cls) -> Dict[str, str]:
        """
        Validate that all required configuration is present
        Returns a dictionary of validation errors if any
        """
        errors = {}
        
        if not cls.DCE_ENDPOINT:
            errors['DCE_ENDPOINT'] = 'Data Collection Endpoint URL is required'
        
        if not cls.DCR_IMMUTABLE_ID:
            errors['DCR_IMMUTABLE_ID'] = 'Data Collection Rule Immutable ID is required'
        
        if not cls.STREAM_NAME:
            errors['STREAM_NAME'] = 'Stream name is required'
        
        # Validate URL format for DCE_ENDPOINT
        if cls.DCE_ENDPOINT and not cls.DCE_ENDPOINT.startswith('https://'):
            errors['DCE_ENDPOINT'] = 'DCE_ENDPOINT must be a valid HTTPS URL'
        
        return errors
    
    @classmethod
    def get_auth_method(cls) -> str:
        """Return the authentication method being used"""
        if cls.AZURE_TENANT_ID and cls.AZURE_CLIENT_ID and cls.AZURE_CLIENT_SECRET:
            return 'service_principal'
        else:
            return 'managed_identity'
    
    @classmethod
    def to_dict(cls) -> Dict[str, Optional[str]]:
        """Return configuration as dictionary (excluding secrets)"""
        return {
            'DCE_ENDPOINT': cls.DCE_ENDPOINT,
            'DCR_IMMUTABLE_ID': cls.DCR_IMMUTABLE_ID,
            'STREAM_NAME': cls.STREAM_NAME,
            'AZURE_TENANT_ID': cls.AZURE_TENANT_ID,
            'AZURE_CLIENT_ID': cls.AZURE_CLIENT_ID,
            'AZURE_CLIENT_SECRET': '***' if cls.AZURE_CLIENT_SECRET else None,
            'DEBUG': str(cls.DEBUG),
            'HOST': cls.HOST,
            'PORT': str(cls.PORT),
            'LOG_LEVEL': cls.LOG_LEVEL,
            'AUTH_METHOD': cls.get_auth_method()
        }