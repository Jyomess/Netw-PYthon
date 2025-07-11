# Azure Sentinel Webhook Log Ingester - Project Summary

## 🎯 Project Overview

This project provides a production-ready Python Flask webhook application designed to run on Azure App Services for ingesting logs into Microsoft Sentinel using the modern Data Collection Rule APIs. The solution supports multiple JSON formats and includes comprehensive deployment automation.

## 📦 What's Included

### Core Application Files
- **`app.py`** - Main Flask webhook application with comprehensive log processing
- **`config.py`** - Configuration management and validation
- **`requirements.txt`** - Python dependencies
- **`startup.py`** - Production startup script for Azure App Services
- **`web.config`** - Azure App Services configuration

### Deployment & Configuration
- **`deploy.sh`** - Automated deployment script for Azure
- **`.env.template`** - Environment variable template
- **`examples/dcr-config.json`** - Sample Data Collection Rule configuration

### Testing & Validation
- **`test_webhook.py`** - Comprehensive test suite for webhook functionality
- **`README.md`** - Complete documentation and setup guide

### Project Management
- **`.gitignore`** - Git ignore file for sensitive data protection

## 🚀 Key Features

### ✅ Multi-Format JSON Support
- Single JSON objects
- JSON arrays  
- JSON Lines (JSONL) format
- Automatic format detection

### ✅ Azure Integration
- Data Collection Rule API integration
- Managed Identity authentication (preferred)
- Service Principal authentication (alternative)
- Azure App Services optimized

### ✅ Production Ready
- Comprehensive error handling
- Health monitoring endpoints
- Detailed logging and diagnostics
- Gunicorn WSGI server configuration

### ✅ Development Friendly
- Local development support
- Automated testing suite
- Configuration validation
- Deployment automation

## 🛠 Supported Authentication Methods

1. **Managed Identity** (Recommended)
   - No secrets to manage
   - Automatic credential rotation
   - Azure RBAC integration

2. **Service Principal**
   - Cross-tenant support
   - Explicit permission control
   - Manual secret management

## 📊 Architecture Flow

```
External Systems → Azure App Services Webhook → Data Collection Rule → Microsoft Sentinel
```

## 🎛 Configuration Requirements

### Required Environment Variables
- `DCE_ENDPOINT` - Data Collection Endpoint URL
- `DCR_IMMUTABLE_ID` - Data Collection Rule Immutable ID  
- `STREAM_NAME` - DCR Stream name matching your table schema

### Optional Configuration
- Azure authentication credentials (for Service Principal)
- Logging and debugging settings
- Application server configuration

## 🧪 Testing & Validation

The project includes a comprehensive test suite (`test_webhook.py`) that validates:
- Health check endpoints
- Single JSON object ingestion
- JSON array processing
- JSON Lines (JSONL) format
- Error handling and validation
- Service information endpoints

## 📈 Deployment Options

### Automated Deployment
Use the included `deploy.sh` script for one-command deployment:
```bash
./deploy.sh
```

### Manual Deployment
Follow the step-by-step instructions in the README.md

### Local Development
Set up environment variables and run locally for testing:
```bash
python app.py
```

## 🔒 Security Features

- HTTPS-only communication
- Azure RBAC integration
- Secure credential management
- Input validation and sanitization
- Comprehensive error handling without information disclosure

## 📋 Prerequisites

### Azure Resources
1. Microsoft Sentinel workspace
2. Data Collection Endpoint (DCE)
3. Data Collection Rule (DCR) with custom table
4. Azure App Service (Linux, Python 3.9+)

### Permissions
- `Monitoring Metrics Publisher` role on the DCR
- Azure subscription access for deployment

## 🚀 Quick Start

1. **Clone and configure**: Update `deploy.sh` with your Azure resource details
2. **Deploy infrastructure**: Run the deployment script
3. **Configure permissions**: Assign required roles to the managed identity
4. **Test functionality**: Use the test script to validate operation
5. **Configure external systems**: Point your log sources to the webhook URL

## 📚 Documentation

Complete setup, configuration, and troubleshooting documentation is available in the `README.md` file, including:
- Step-by-step deployment guide
- Configuration reference
- Usage examples
- Troubleshooting guide
- Security best practices

## 🏆 Benefits

- **Modern API Integration**: Uses the latest Azure Logs Ingestion API
- **Production Scalability**: Designed for high-volume log ingestion
- **Operational Excellence**: Comprehensive monitoring and diagnostics
- **Developer Productivity**: Automated deployment and testing
- **Security First**: Follows Azure security best practices
- **Cost Effective**: Serverless architecture with Azure App Services

This solution provides a robust, secure, and scalable webhook infrastructure for ingesting logs into Microsoft Sentinel, suitable for production environments and enterprise deployments.