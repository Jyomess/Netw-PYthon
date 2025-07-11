#!/bin/bash

# Azure App Services Deployment Script for Sentinel Webhook
# This script automates the deployment of the webhook application to Azure App Services

set -e

# Configuration - Update these values
RESOURCE_GROUP="your-resource-group"
APP_SERVICE_PLAN="webhook-plan"
WEB_APP_NAME="your-webhook-app"
LOCATION="westus2"
PYTHON_VERSION="3.9"

# Data Collection Rule Configuration - Update these values
DCE_ENDPOINT=""
DCR_IMMUTABLE_ID=""
STREAM_NAME=""

# Optional: Service Principal Configuration (leave empty to use Managed Identity)
AZURE_TENANT_ID=""
AZURE_CLIENT_ID=""
AZURE_CLIENT_SECRET=""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if Azure CLI is installed
check_azure_cli() {
    if ! command -v az &> /dev/null; then
        log_error "Azure CLI is not installed. Please install it first."
        exit 1
    fi
    
    log_info "Azure CLI found: $(az --version | head -n1)"
}

# Check if user is logged in to Azure
check_azure_login() {
    if ! az account show &> /dev/null; then
        log_error "Not logged in to Azure. Please run 'az login' first."
        exit 1
    fi
    
    log_info "Logged in to Azure as: $(az account show --query user.name -o tsv)"
}

# Validate configuration
validate_config() {
    log_info "Validating configuration..."
    
    local errors=0
    
    if [[ -z "$RESOURCE_GROUP" ]]; then
        log_error "RESOURCE_GROUP is not set"
        errors=$((errors + 1))
    fi
    
    if [[ -z "$WEB_APP_NAME" ]]; then
        log_error "WEB_APP_NAME is not set"
        errors=$((errors + 1))
    fi
    
    if [[ -z "$DCE_ENDPOINT" ]]; then
        log_error "DCE_ENDPOINT is not set"
        errors=$((errors + 1))
    fi
    
    if [[ -z "$DCR_IMMUTABLE_ID" ]]; then
        log_error "DCR_IMMUTABLE_ID is not set"
        errors=$((errors + 1))
    fi
    
    if [[ -z "$STREAM_NAME" ]]; then
        log_error "STREAM_NAME is not set"
        errors=$((errors + 1))
    fi
    
    if [[ $errors -gt 0 ]]; then
        log_error "Configuration validation failed. Please fix the errors above."
        exit 1
    fi
    
    log_info "Configuration validation passed"
}

# Create resource group if it doesn't exist
create_resource_group() {
    log_info "Checking if resource group '$RESOURCE_GROUP' exists..."
    
    if az group show --name "$RESOURCE_GROUP" &> /dev/null; then
        log_info "Resource group '$RESOURCE_GROUP' already exists"
    else
        log_info "Creating resource group '$RESOURCE_GROUP'..."
        az group create --name "$RESOURCE_GROUP" --location "$LOCATION"
        log_info "Resource group created successfully"
    fi
}

# Create App Service Plan
create_app_service_plan() {
    log_info "Checking if App Service Plan '$APP_SERVICE_PLAN' exists..."
    
    if az appservice plan show --name "$APP_SERVICE_PLAN" --resource-group "$RESOURCE_GROUP" &> /dev/null; then
        log_info "App Service Plan '$APP_SERVICE_PLAN' already exists"
    else
        log_info "Creating App Service Plan '$APP_SERVICE_PLAN'..."
        az appservice plan create \
            --name "$APP_SERVICE_PLAN" \
            --resource-group "$RESOURCE_GROUP" \
            --location "$LOCATION" \
            --sku B1 \
            --is-linux
        log_info "App Service Plan created successfully"
    fi
}

# Create Web App
create_web_app() {
    log_info "Checking if Web App '$WEB_APP_NAME' exists..."
    
    if az webapp show --name "$WEB_APP_NAME" --resource-group "$RESOURCE_GROUP" &> /dev/null; then
        log_info "Web App '$WEB_APP_NAME' already exists"
    else
        log_info "Creating Web App '$WEB_APP_NAME'..."
        az webapp create \
            --resource-group "$RESOURCE_GROUP" \
            --plan "$APP_SERVICE_PLAN" \
            --name "$WEB_APP_NAME" \
            --runtime "PYTHON|$PYTHON_VERSION"
        log_info "Web App created successfully"
    fi
}

# Enable Managed Identity
enable_managed_identity() {
    log_info "Enabling system-assigned managed identity..."
    
    PRINCIPAL_ID=$(az webapp identity assign \
        --name "$WEB_APP_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --query principalId -o tsv)
    
    log_info "Managed identity enabled. Principal ID: $PRINCIPAL_ID"
}

# Configure App Settings
configure_app_settings() {
    log_info "Configuring application settings..."
    
    # Prepare settings array
    SETTINGS=(
        "DCE_ENDPOINT=$DCE_ENDPOINT"
        "DCR_IMMUTABLE_ID=$DCR_IMMUTABLE_ID"
        "STREAM_NAME=$STREAM_NAME"
        "SCM_DO_BUILD_DURING_DEPLOYMENT=true"
    )
    
    # Add Service Principal settings if provided
    if [[ -n "$AZURE_TENANT_ID" && -n "$AZURE_CLIENT_ID" && -n "$AZURE_CLIENT_SECRET" ]]; then
        log_info "Adding Service Principal authentication settings"
        SETTINGS+=(
            "AZURE_TENANT_ID=$AZURE_TENANT_ID"
            "AZURE_CLIENT_ID=$AZURE_CLIENT_ID"
            "AZURE_CLIENT_SECRET=$AZURE_CLIENT_SECRET"
        )
    else
        log_info "Using Managed Identity authentication"
    fi
    
    # Apply settings
    az webapp config appsettings set \
        --name "$WEB_APP_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --settings "${SETTINGS[@]}"
    
    log_info "Application settings configured successfully"
}

# Create deployment package
create_deployment_package() {
    log_info "Creating deployment package..."
    
    # Create temporary directory
    TEMP_DIR=$(mktemp -d)
    
    # Copy application files
    cp app.py "$TEMP_DIR/"
    cp config.py "$TEMP_DIR/"
    cp startup.py "$TEMP_DIR/"
    cp requirements.txt "$TEMP_DIR/"
    cp web.config "$TEMP_DIR/"
    
    # Create ZIP package
    (cd "$TEMP_DIR" && zip -r ../webhook-app.zip .)
    
    # Move to current directory
    mv ../webhook-app.zip .
    
    # Cleanup
    rm -rf "$TEMP_DIR"
    
    log_info "Deployment package created: webhook-app.zip"
}

# Deploy application
deploy_application() {
    log_info "Deploying application to Azure App Services..."
    
    az webapp deployment source config-zip \
        --resource-group "$RESOURCE_GROUP" \
        --name "$WEB_APP_NAME" \
        --src "webhook-app.zip"
    
    log_info "Application deployed successfully"
    
    # Get the app URL
    APP_URL=$(az webapp show \
        --name "$WEB_APP_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --query defaultHostName -o tsv)
    
    log_info "Application URL: https://$APP_URL"
}

# Test deployment
test_deployment() {
    log_info "Testing deployment..."
    
    APP_URL=$(az webapp show \
        --name "$WEB_APP_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --query defaultHostName -o tsv)
    
    # Wait a bit for the app to start
    sleep 30
    
    # Test health endpoint
    if curl -f -s "https://$APP_URL/health" > /dev/null; then
        log_info "Health check passed"
    else
        log_warn "Health check failed - the app might still be starting up"
    fi
    
    log_info "You can test your webhook at: https://$APP_URL/webhook"
}

# Main execution
main() {
    log_info "Starting Azure App Services deployment for Sentinel Webhook"
    
    check_azure_cli
    check_azure_login
    validate_config
    create_resource_group
    create_app_service_plan
    create_web_app
    enable_managed_identity
    configure_app_settings
    create_deployment_package
    deploy_application
    test_deployment
    
    log_info "Deployment completed successfully!"
    log_info "Next steps:"
    log_info "1. Assign 'Monitoring Metrics Publisher' role to the managed identity on your DCR"
    log_info "2. Test the webhook endpoint"
    log_info "3. Configure your external systems to send logs to the webhook"
}

# Run the script
main "$@"