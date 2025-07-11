#!/usr/bin/env python3
"""
Startup script for Azure App Services
Configures Gunicorn server for production deployment
"""

import os
import sys

# Ensure the application directory is in the path
sys.path.insert(0, os.path.dirname(__file__))

# Import the Flask app
from app import app

if __name__ == "__main__":
    # Get port from environment (set by Azure App Services)
    port = int(os.environ.get('PORT', 8000))
    
    # For Azure App Services, use Gunicorn for production
    if os.environ.get('WEBSITE_SITE_NAME'):
        # Running on Azure App Services - use Gunicorn
        import subprocess
        import sys
        
        cmd = [
            sys.executable, '-m', 'gunicorn',
            '--bind', f'0.0.0.0:{port}',
            '--workers', '2',
            '--timeout', '300',
            '--access-logfile', '-',
            '--error-logfile', '-',
            'app:app'
        ]
        subprocess.call(cmd)
    else:
        # Local development - use Flask dev server
        app.run(host='0.0.0.0', port=port, debug=False)