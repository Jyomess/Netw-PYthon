#!/usr/bin/env python3
"""
Test script for Azure Sentinel Webhook Log Ingester
Tests various JSON formats and endpoints
"""

import requests
import json
import time
import sys
from datetime import datetime, timezone
from typing import Dict, List, Any

class WebhookTester:
    """Test class for webhook functionality"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'WebhookTester/1.0'
        })
    
    def test_health_endpoint(self) -> bool:
        """Test the health check endpoint"""
        print("Testing health endpoint...")
        try:
            response = self.session.get(f"{self.base_url}/health", timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                print(f"✅ Health check passed: {data.get('status', 'unknown')}")
                return True
            else:
                print(f"❌ Health check failed: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"❌ Health check error: {str(e)}")
            return False
    
    def test_service_info(self) -> bool:
        """Test the service information endpoint"""
        print("Testing service info endpoint...")
        try:
            response = self.session.get(f"{self.base_url}/", timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                print(f"✅ Service info retrieved: {data.get('service', 'unknown')}")
                return True
            else:
                print(f"❌ Service info failed: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"❌ Service info error: {str(e)}")
            return False
    
    def test_single_json_object(self) -> bool:
        """Test with a single JSON object"""
        print("Testing single JSON object...")
        
        test_log = {
            "message": "User authentication successful",
            "level": "INFO",
            "source": "auth-service",
            "user_id": "test-user-123",
            "event_type": "authentication",
            "source_ip": "192.168.1.100",
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "details": {
                "login_method": "password",
                "session_id": "sess_abc123",
                "success": True
            }
        }
        
        return self._send_webhook_request(test_log, "application/json")
    
    def test_json_array(self) -> bool:
        """Test with a JSON array"""
        print("Testing JSON array...")
        
        test_logs = [
            {
                "message": "Failed login attempt",
                "level": "WARN",
                "source": "auth-service",
                "user_id": "test-user-456",
                "event_type": "authentication_failure",
                "source_ip": "192.168.1.200",
                "timestamp": datetime.now(timezone.utc).isoformat()
            },
            {
                "message": "Account locked due to multiple failures",
                "level": "ERROR",
                "source": "auth-service",
                "user_id": "test-user-456",
                "event_type": "account_lockout",
                "source_ip": "192.168.1.200",
                "timestamp": datetime.now(timezone.utc).isoformat()
            },
            {
                "message": "Security alert triggered",
                "level": "CRITICAL",
                "source": "security-monitor",
                "user_id": "test-user-456",
                "event_type": "security_alert",
                "source_ip": "192.168.1.200",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "details": {
                    "alert_type": "brute_force",
                    "failed_attempts": 5
                }
            }
        ]
        
        return self._send_webhook_request(test_logs, "application/json")
    
    def test_json_lines(self) -> bool:
        """Test with JSON lines format"""
        print("Testing JSON lines (JSONL)...")
        
        logs = [
            {
                "message": "Application started",
                "level": "INFO",
                "source": "application-server",
                "event_type": "startup",
                "timestamp": datetime.now(timezone.utc).isoformat()
            },
            {
                "message": "Database connection established",
                "level": "INFO",
                "source": "database-service",
                "event_type": "connection",
                "timestamp": datetime.now(timezone.utc).isoformat()
            },
            {
                "message": "Cache warmed up",
                "level": "INFO",
                "source": "cache-service",
                "event_type": "initialization",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        ]
        
        # Convert to JSON lines format
        jsonl_data = '\n'.join(json.dumps(log) for log in logs)
        
        return self._send_webhook_request(jsonl_data, "text/plain", is_text=True)
    
    def test_webhook_test_endpoint(self) -> bool:
        """Test the built-in test endpoint"""
        print("Testing webhook test endpoint...")
        try:
            response = self.session.post(f"{self.base_url}/webhook/test", timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                print(f"✅ Test endpoint passed: {data.get('message', 'unknown')}")
                return True
            else:
                print(f"❌ Test endpoint failed: {response.status_code}")
                if response.text:
                    print(f"Response: {response.text}")
                return False
                
        except Exception as e:
            print(f"❌ Test endpoint error: {str(e)}")
            return False
    
    def test_invalid_json(self) -> bool:
        """Test with invalid JSON to verify error handling"""
        print("Testing invalid JSON (expecting failure)...")
        
        invalid_json = '{"message": "incomplete json"'
        
        try:
            response = self.session.post(
                f"{self.base_url}/webhook",
                data=invalid_json,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            
            if response.status_code == 400:
                print("✅ Invalid JSON correctly rejected")
                return True
            else:
                print(f"❌ Invalid JSON should return 400, got: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"❌ Invalid JSON test error: {str(e)}")
            return False
    
    def test_empty_request(self) -> bool:
        """Test with empty request body"""
        print("Testing empty request (expecting failure)...")
        
        try:
            response = self.session.post(
                f"{self.base_url}/webhook",
                data='',
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            
            if response.status_code == 400:
                print("✅ Empty request correctly rejected")
                return True
            else:
                print(f"❌ Empty request should return 400, got: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"❌ Empty request test error: {str(e)}")
            return False
    
    def _send_webhook_request(self, data: Any, content_type: str, is_text: bool = False) -> bool:
        """Send webhook request and validate response"""
        try:
            if is_text:
                request_data = data
            else:
                request_data = json.dumps(data) if content_type == "application/json" else data
            
            response = self.session.post(
                f"{self.base_url}/webhook",
                data=request_data,
                headers={'Content-Type': content_type},
                timeout=30
            )
            
            if response.status_code == 200:
                response_data = response.json()
                count = response_data.get('count', 0)
                print(f"✅ Successfully sent {count} log entries")
                return True
            else:
                print(f"❌ Request failed: {response.status_code}")
                if response.text:
                    print(f"Response: {response.text}")
                return False
                
        except Exception as e:
            print(f"❌ Request error: {str(e)}")
            return False
    
    def run_all_tests(self) -> bool:
        """Run all tests and return overall success"""
        print(f"Starting webhook tests for: {self.base_url}")
        print("=" * 60)
        
        tests = [
            ("Health Check", self.test_health_endpoint),
            ("Service Info", self.test_service_info),
            ("Single JSON Object", self.test_single_json_object),
            ("JSON Array", self.test_json_array),
            ("JSON Lines", self.test_json_lines),
            ("Webhook Test Endpoint", self.test_webhook_test_endpoint),
            ("Invalid JSON", self.test_invalid_json),
            ("Empty Request", self.test_empty_request)
        ]
        
        results = []
        
        for test_name, test_func in tests:
            print(f"\n--- {test_name} ---")
            success = test_func()
            results.append((test_name, success))
            
            # Small delay between tests
            time.sleep(1)
        
        # Print summary
        print("\n" + "=" * 60)
        print("TEST SUMMARY")
        print("=" * 60)
        
        passed = 0
        for test_name, success in results:
            status = "PASS" if success else "FAIL"
            print(f"{test_name:<30} {status}")
            if success:
                passed += 1
        
        total = len(results)
        print(f"\nTotal: {passed}/{total} tests passed")
        
        if passed == total:
            print("🎉 All tests passed!")
            return True
        else:
            print("⚠️  Some tests failed. Check configuration and logs.")
            return False

def main():
    """Main function"""
    if len(sys.argv) != 2:
        print("Usage: python test_webhook.py <webhook_url>")
        print("Example: python test_webhook.py https://your-app.azurewebsites.net")
        sys.exit(1)
    
    webhook_url = sys.argv[1]
    
    # Validate URL format
    if not webhook_url.startswith(('http://', 'https://')):
        print("Error: URL must start with http:// or https://")
        sys.exit(1)
    
    tester = WebhookTester(webhook_url)
    success = tester.run_all_tests()
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()