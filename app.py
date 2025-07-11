#!/usr/bin/env python3
"""
Azure App Services Webhook for Microsoft Sentinel Log Ingestion
Supports JSON object and JSON lines format
Uses Azure Data Collection Rule APIs for log ingestion
"""

import os
import json
import logging
import datetime
from typing import List, Dict, Any, Union
from flask import Flask, request, jsonify
from azure.identity import DefaultAzureCredential, ClientSecretCredential
from azure.monitor.ingestion import LogsIngestionClient
from azure.core.exceptions import HttpResponseError
import traceback

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

class SentinelLogIngester:
    """Handles log ingestion to Microsoft Sentinel using Data Collection Rule APIs"""
    
    def __init__(self):
        self.dce_endpoint = os.environ.get('DCE_ENDPOINT')
        self.dcr_immutable_id = os.environ.get('DCR_IMMUTABLE_ID')
        self.stream_name = os.environ.get('STREAM_NAME')
        self.tenant_id = os.environ.get('AZURE_TENANT_ID')
        self.client_id = os.environ.get('AZURE_CLIENT_ID')
        self.client_secret = os.environ.get('AZURE_CLIENT_SECRET')
        
        # Validate required configuration
        required_vars = [
            'DCE_ENDPOINT', 'DCR_IMMUTABLE_ID', 'STREAM_NAME'
        ]
        
        missing_vars = [var for var in required_vars if not os.environ.get(var)]
        if missing_vars:
            raise ValueError(f"Missing required environment variables: {missing_vars}")
        
        self.client = self._create_logs_client()
        logger.info("SentinelLogIngester initialized successfully")
    
    def _create_logs_client(self) -> LogsIngestionClient:
        """Create and return a LogsIngestionClient with appropriate credentials"""
        try:
            # Try service principal authentication first if credentials are provided
            if self.tenant_id and self.client_id and self.client_secret:
                logger.info("Using Service Principal authentication")
                credential = ClientSecretCredential(
                    tenant_id=self.tenant_id,
                    client_id=self.client_id,
                    client_secret=self.client_secret
                )
            else:
                logger.info("Using Default Azure Credential (Managed Identity)")
                credential = DefaultAzureCredential()
            
            return LogsIngestionClient(
                endpoint=self.dce_endpoint,
                credential=credential,
                logging_enable=True
            )
        except Exception as e:
            logger.error(f"Failed to create LogsIngestionClient: {str(e)}")
            raise
    
    def prepare_logs(self, raw_logs: Union[str, List[Dict], Dict]) -> List[Dict[str, Any]]:
        """
        Prepare logs for ingestion by converting to appropriate format
        Supports JSON objects, JSON arrays, and JSON lines
        """
        logs = []
        
        try:
            if isinstance(raw_logs, str):
                # Handle JSON lines format
                if '\n' in raw_logs:
                    for line in raw_logs.strip().split('\n'):
                        line = line.strip()
                        if line:
                            try:
                                log_entry = json.loads(line)
                                logs.append(self._enhance_log_entry(log_entry))
                            except json.JSONDecodeError as e:
                                logger.warning(f"Failed to parse JSON line: {line}. Error: {e}")
                                continue
                else:
                    # Single JSON object as string
                    log_entry = json.loads(raw_logs)
                    if isinstance(log_entry, list):
                        logs.extend([self._enhance_log_entry(entry) for entry in log_entry])
                    else:
                        logs.append(self._enhance_log_entry(log_entry))
            
            elif isinstance(raw_logs, list):
                # Array of JSON objects
                logs.extend([self._enhance_log_entry(entry) for entry in raw_logs])
            
            elif isinstance(raw_logs, dict):
                # Single JSON object
                logs.append(self._enhance_log_entry(raw_logs))
            
            else:
                raise ValueError(f"Unsupported log format: {type(raw_logs)}")
            
            logger.info(f"Prepared {len(logs)} log entries for ingestion")
            return logs
            
        except Exception as e:
            logger.error(f"Error preparing logs: {str(e)}")
            raise
    
    def _enhance_log_entry(self, log_entry: Dict[str, Any]) -> Dict[str, Any]:
        """
        Enhance log entry with additional metadata
        Add TimeGenerated if not present
        """
        enhanced_entry = log_entry.copy()
        
        # Add TimeGenerated if not present
        if 'TimeGenerated' not in enhanced_entry:
            enhanced_entry['TimeGenerated'] = datetime.datetime.utcnow().isoformat() + 'Z'
        
        # Add ingestion metadata
        enhanced_entry['_IngestionTime'] = datetime.datetime.utcnow().isoformat() + 'Z'
        enhanced_entry['_Source'] = 'WebhookIngestion'
        
        return enhanced_entry
    
    def send_logs(self, logs: List[Dict[str, Any]]) -> bool:
        """Send logs to Microsoft Sentinel via Data Collection Rule API"""
        try:
            if not logs:
                logger.warning("No logs to send")
                return True
            
            logger.info(f"Sending {len(logs)} logs to Sentinel")
            logger.debug(f"DCR Immutable ID: {self.dcr_immutable_id}")
            logger.debug(f"Stream Name: {self.stream_name}")
            logger.debug(f"Sample log: {logs[0] if logs else 'None'}")
            
            # Send logs to Sentinel
            self.client.upload(
                rule_id=self.dcr_immutable_id,
                stream_name=self.stream_name,
                logs=logs
            )
            
            logger.info(f"Successfully sent {len(logs)} logs to Sentinel")
            return True
            
        except HttpResponseError as e:
            logger.error(f"HTTP error sending logs to Sentinel: {e}")
            logger.error(f"Response status: {e.status_code}")
            logger.error(f"Response content: {e.response.content if hasattr(e, 'response') else 'No response content'}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending logs to Sentinel: {str(e)}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            return False

# Initialize the Sentinel ingester
try:
    sentinel_ingester = SentinelLogIngester()
except Exception as e:
    logger.error(f"Failed to initialize SentinelLogIngester: {str(e)}")
    sentinel_ingester = None

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    if sentinel_ingester is None:
        return jsonify({
            'status': 'unhealthy',
            'message': 'SentinelLogIngester not initialized'
        }), 503
    
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/webhook', methods=['POST'])
def webhook():
    """
    Main webhook endpoint for receiving logs
    Accepts JSON objects, JSON arrays, and JSON lines format
    """
    if sentinel_ingester is None:
        return jsonify({
            'error': 'Service unavailable',
            'message': 'SentinelLogIngester not initialized'
        }), 503
    
    try:
        # Get the request content type
        content_type = request.content_type or 'application/json'
        
        # Get raw request data
        if request.is_json:
            raw_logs = request.get_json()
        else:
            # Handle text/plain for JSON lines
            raw_logs = request.get_data(as_text=True)
        
        if not raw_logs:
            return jsonify({
                'error': 'Bad request',
                'message': 'No data received'
            }), 400
        
        logger.info(f"Received webhook with content-type: {content_type}")
        logger.debug(f"Raw data type: {type(raw_logs)}")
        
        # Prepare logs for ingestion
        prepared_logs = sentinel_ingester.prepare_logs(raw_logs)
        
        if not prepared_logs:
            return jsonify({
                'error': 'Bad request',
                'message': 'No valid log entries found'
            }), 400
        
        # Send logs to Sentinel
        success = sentinel_ingester.send_logs(prepared_logs)
        
        if success:
            response_data = {
                'message': 'Logs successfully ingested',
                'count': len(prepared_logs),
                'timestamp': datetime.datetime.utcnow().isoformat() + 'Z'
            }
            logger.info(f"Successfully processed {len(prepared_logs)} log entries")
            return jsonify(response_data), 200
        else:
            return jsonify({
                'error': 'Internal server error',
                'message': 'Failed to send logs to Sentinel'
            }), 500
            
    except json.JSONDecodeError as e:
        logger.error(f"JSON decode error: {str(e)}")
        return jsonify({
            'error': 'Bad request',
            'message': f'Invalid JSON format: {str(e)}'
        }), 400
    except ValueError as e:
        logger.error(f"Value error: {str(e)}")
        return jsonify({
            'error': 'Bad request',
            'message': str(e)
        }), 400
    except Exception as e:
        logger.error(f"Unexpected error in webhook: {str(e)}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        return jsonify({
            'error': 'Internal server error',
            'message': 'An unexpected error occurred'
        }), 500

@app.route('/webhook/test', methods=['POST'])
def test_webhook():
    """Test endpoint for validating webhook functionality"""
    try:
        sample_log = {
            'message': 'Test log entry',
            'level': 'INFO',
            'source': 'webhook-test',
            'timestamp': datetime.datetime.utcnow().isoformat() + 'Z'
        }
        
        if sentinel_ingester:
            prepared_logs = sentinel_ingester.prepare_logs(sample_log)
            success = sentinel_ingester.send_logs(prepared_logs)
            
            if success:
                return jsonify({
                    'message': 'Test successful',
                    'test_log': sample_log
                }), 200
            else:
                return jsonify({
                    'error': 'Test failed',
                    'message': 'Could not send test log to Sentinel'
                }), 500
        else:
            return jsonify({
                'error': 'Service unavailable',
                'message': 'SentinelLogIngester not initialized'
            }), 503
            
    except Exception as e:
        logger.error(f"Error in test webhook: {str(e)}")
        return jsonify({
            'error': 'Test failed',
            'message': str(e)
        }), 500

@app.route('/', methods=['GET'])
def index():
    """Root endpoint with basic information"""
    return jsonify({
        'service': 'Microsoft Sentinel Webhook Log Ingester',
        'version': '1.0.0',
        'endpoints': {
            'webhook': '/webhook (POST)',
            'test': '/webhook/test (POST)',
            'health': '/health (GET)'
        },
        'supported_formats': [
            'JSON objects',
            'JSON arrays',
            'JSON lines (JSONL)'
        ]
    })

@app.errorhandler(404)
def not_found(error):
    return jsonify({
        'error': 'Not found',
        'message': 'The requested endpoint was not found'
    }), 404

@app.errorhandler(405)
def method_not_allowed(error):
    return jsonify({
        'error': 'Method not allowed',
        'message': 'The requested method is not allowed for this endpoint'
    }), 405

if __name__ == '__main__':
    # For local development
    app.run(debug=False, host='0.0.0.0', port=8000)