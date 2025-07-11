# Azure Sentinel Webhook Log Ingester

A Python Flask webhook application designed to run on Azure App Services for ingesting logs into Microsoft Sentinel using the Data Collection Rule APIs. The application supports multiple JSON formats including JSON objects, JSON arrays, and JSON lines (JSONL).

## Features

- **Multiple JSON Format Support**: JSON objects, JSON arrays, and JSON lines (JSONL)
- **Azure Data Collection Rule Integration**: Uses the modern Logs Ingestion API
- **Flexible Authentication**: Supports both Managed Identity and Service Principal authentication
- **Production Ready**: Configured for Azure App Services with Gunicorn
- **Health Monitoring**: Built-in health check and test endpoints
- **Comprehensive Logging**: Detailed logging for troubleshooting
- **Error Handling**: Robust error handling with proper HTTP status codes

## Architecture

```
External System → Webhook (Azure App Services) → Data Collection Rule → Microsoft Sentinel
```

## Prerequisites

### Azure Resources Required

1. **Microsoft Sentinel Workspace** with Log Analytics
2. **Data Collection Endpoint (DCE)**
3. **Data Collection Rule (DCR)** with custom table schema
4. **Azure App Service** (Linux, Python 3.9+)
5. **Managed Identity** or **Service Principal** with appropriate permissions

### Permissions Required

The application identity (Managed Identity or Service Principal) needs:
- `Monitoring Metrics Publisher` role on the Data Collection Rule
- Access to the Azure subscription and resource group

## Quick Start

### 1. Deploy Azure Infrastructure

First, create the required Azure resources:

#### Create Data Collection Endpoint
```bash
az monitor data-collection endpoint create \
  --name "webhook-dce" \
  --resource-group "your-rg" \
  --location "your-location"
```

#### Create Custom Table in Log Analytics
```powershell
# Use the Azure REST API or Azure PowerShell to create a custom table
# Example table schema:
{
    "properties": {
        "schema": {
            "name": "WebhookLogs_CL",
            "columns": [
                {"name": "TimeGenerated", "type": "datetime"},
                {"name": "Message", "type": "string"},
                {"name": "Level", "type": "string"},
                {"name": "Source", "type": "string"},
                {"name": "_IngestionTime", "type": "datetime"},
                {"name": "_Source", "type": "string"}
            ]
        }
    }
}
```

#### Create Data Collection Rule
```bash
az monitor data-collection rule create \
  --name "webhook-dcr" \
  --resource-group "your-rg" \
  --location "your-location" \
  --rule-file "dcr-config.json"
```

### 2. Deploy to Azure App Services

#### Option A: Deploy from ZIP

1. Package the application files
2. Upload to Azure App Services
3. Configure environment variables

#### Option B: Deploy with Azure CLI

```bash
# Create App Service Plan
az appservice plan create \
  --name "webhook-plan" \
  --resource-group "your-rg" \
  --sku B1 \
  --is-linux

# Create Web App
az webapp create \
  --resource-group "your-rg" \
  --plan "webhook-plan" \
  --name "your-webhook-app" \
  --runtime "PYTHON|3.9"

# Deploy code
az webapp deployment source config-zip \
  --resource-group "your-rg" \
  --name "your-webhook-app" \
  --src "webhook-app.zip"
```

### 3. Configure Environment Variables

Set these environment variables in Azure App Services:

#### Required Variables
```bash
DCE_ENDPOINT=https://your-dce-endpoint.westus2.ingest.monitor.azure.com
DCR_IMMUTABLE_ID=dcr-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
STREAM_NAME=Custom-WebhookLogs_CL
```

#### Optional Variables (for Service Principal auth)
```bash
AZURE_TENANT_ID=your-tenant-id
AZURE_CLIENT_ID=your-client-id
AZURE_CLIENT_SECRET=your-client-secret
```

#### Optional Configuration
```bash
LOG_LEVEL=INFO
DEBUG=False
```

### 4. Enable Managed Identity

If using Managed Identity (recommended):

```bash
# Enable system-assigned managed identity
az webapp identity assign \
  --name "your-webhook-app" \
  --resource-group "your-rg"

# Assign required role to the DCR
az role assignment create \
  --assignee $(az webapp identity show --name "your-webhook-app" --resource-group "your-rg" --query principalId -o tsv) \
  --role "Monitoring Metrics Publisher" \
  --scope "/subscriptions/your-subscription/resourceGroups/your-rg/providers/Microsoft.Insights/dataCollectionRules/webhook-dcr"
```

## Usage

### Webhook Endpoint

The main webhook endpoint accepts POST requests with log data:

```bash
POST https://your-webhook-app.azurewebsites.net/webhook
```

### Supported Formats

#### 1. Single JSON Object
```bash
curl -X POST https://your-webhook-app.azurewebsites.net/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "message": "User login successful",
    "level": "INFO",
    "source": "auth-service",
    "user_id": "12345"
  }'
```

#### 2. JSON Array
```bash
curl -X POST https://your-webhook-app.azurewebsites.net/webhook \
  -H "Content-Type: application/json" \
  -d '[
    {"message": "Event 1", "level": "INFO"},
    {"message": "Event 2", "level": "WARN"}
  ]'
```

#### 3. JSON Lines (JSONL)
```bash
curl -X POST https://your-webhook-app.azurewebsites.net/webhook \
  -H "Content-Type: text/plain" \
  -d '{"message": "Event 1", "level": "INFO"}
{"message": "Event 2", "level": "WARN"}
{"message": "Event 3", "level": "ERROR"}'
```

### Other Endpoints

#### Health Check
```bash
GET https://your-webhook-app.azurewebsites.net/health
```

#### Test Endpoint
```bash
POST https://your-webhook-app.azurewebsites.net/webhook/test
```

#### Service Information
```bash
GET https://your-webhook-app.azurewebsites.net/
```

## Configuration

### Environment Variables

| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `DCE_ENDPOINT` | Yes | Data Collection Endpoint URL | `https://dce-xxx.westus2.ingest.monitor.azure.com` |
| `DCR_IMMUTABLE_ID` | Yes | Data Collection Rule Immutable ID | `dcr-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx` |
| `STREAM_NAME` | Yes | Stream name in DCR | `Custom-WebhookLogs_CL` |
| `AZURE_TENANT_ID` | No | Azure Tenant ID (for Service Principal) | `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx` |
| `AZURE_CLIENT_ID` | No | Azure Client ID (for Service Principal) | `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx` |
| `AZURE_CLIENT_SECRET` | No | Azure Client Secret (for Service Principal) | `your-secret` |
| `LOG_LEVEL` | No | Logging level | `INFO` (default) |
| `DEBUG` | No | Enable debug mode | `False` (default) |

### Data Collection Rule Configuration

Your DCR should include a stream definition that matches your custom table schema:

```json
{
  "properties": {
    "dataCollectionEndpointId": "/subscriptions/{subscription}/resourceGroups/{rg}/providers/Microsoft.Insights/dataCollectionEndpoints/{dce-name}",
    "streamDeclarations": {
      "Custom-WebhookLogs_CL": {
        "columns": [
          {"name": "TimeGenerated", "type": "datetime"},
          {"name": "Message", "type": "string"},
          {"name": "Level", "type": "string"},
          {"name": "Source", "type": "string"},
          {"name": "_IngestionTime", "type": "datetime"},
          {"name": "_Source", "type": "string"}
        ]
      }
    },
    "destinations": {
      "logAnalytics": [
        {
          "workspaceResourceId": "/subscriptions/{subscription}/resourceGroups/{rg}/providers/Microsoft.OperationalInsights/workspaces/{workspace}",
          "name": "workspace"
        }
      ]
    },
    "dataFlows": [
      {
        "streams": ["Custom-WebhookLogs_CL"],
        "destinations": ["workspace"],
        "transformKql": "source",
        "outputStream": "Custom-WebhookLogs_CL"
      }
    ]
  }
}
```

## Monitoring and Troubleshooting

### Application Logs

View application logs in Azure App Services:

```bash
az webapp log tail --name "your-webhook-app" --resource-group "your-rg"
```

### Common Issues

#### 1. Authentication Errors
```
Failed to create LogsIngestionClient: DefaultAzureCredential failed to retrieve a token
```
**Solution**: Ensure Managed Identity is enabled or Service Principal credentials are correct.

#### 2. Permission Errors
```
HTTP error sending logs to Sentinel: 403 Forbidden
```
**Solution**: Verify the identity has `Monitoring Metrics Publisher` role on the DCR.

#### 3. Configuration Errors
```
Missing required environment variables: ['DCE_ENDPOINT']
```
**Solution**: Set all required environment variables in App Service configuration.

#### 4. Data Format Errors
```
Invalid JSON format: Expecting value: line 1 column 1
```
**Solution**: Ensure request body contains valid JSON data.

### Health Monitoring

The application provides several monitoring endpoints:

- **Health Check**: `GET /health` - Returns service health status
- **Test Endpoint**: `POST /webhook/test` - Sends a test log to verify functionality
- **Service Info**: `GET /` - Returns service information and available endpoints

### Performance Considerations

- **Batch Size**: The application can handle arrays of log entries for better performance
- **Rate Limiting**: Consider implementing rate limiting for high-volume scenarios
- **Scaling**: Use Azure App Service scaling features for high throughput requirements

## Security

### Authentication Methods

1. **Managed Identity** (Recommended)
   - No secrets to manage
   - Automatic credential rotation
   - Integrated with Azure RBAC

2. **Service Principal**
   - More control over permissions
   - Can be used across tenants
   - Requires secret management

### Network Security

- Use HTTPS endpoints only
- Consider VNet integration for private communication
- Implement IP restrictions if needed

### Data Security

- Logs are transmitted over HTTPS
- No sensitive data is logged by default
- Consider implementing data sanitization for sensitive fields

## Development

### Local Development

1. Clone the repository
2. Install dependencies: `pip install -r requirements.txt`
3. Set environment variables
4. Run: `python app.py`

### Testing

```bash
# Test with single JSON object
curl -X POST http://localhost:8000/webhook \
  -H "Content-Type: application/json" \
  -d '{"message": "test", "level": "INFO"}'

# Test health endpoint
curl http://localhost:8000/health

# Test service info
curl http://localhost:8000/
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For issues and questions:

1. Check the troubleshooting section
2. Review Azure App Services logs
3. Verify Azure Sentinel Data Collection Rule configuration
4. Check Azure Monitor ingestion metrics

## Resources

- [Azure Monitor Logs Ingestion API](https://docs.microsoft.com/en-us/azure/azure-monitor/logs/logs-ingestion-api-overview)
- [Microsoft Sentinel Data Collection Rules](https://docs.microsoft.com/en-us/azure/sentinel/connect-rest-api-template)
- [Azure App Services Python](https://docs.microsoft.com/en-us/azure/app-service/quickstart-python)
- [Azure Identity Python SDK](https://docs.microsoft.com/en-us/python/api/overview/azure/identity-readme)
