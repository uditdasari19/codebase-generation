#!/usr/bin/env python3
"""
Test script for dynamic security analyzer helper functions
"""

import os
import time
from helper import run_dynamic_analysis, ensure_analyzer_running, check_report_status

def test_security_analyzer():
    """Test the security analyzer functionality"""
    
    # Step 1: Ensure analyzer is running
    print("\n1. Checking analyzer services...")
    status = ensure_analyzer_running()
    print(f"Status: {status['message']}")
    
    if status['status'] != 'success':
        print("❌ Failed to start analyzer services")
        return
    
    # Step 2: Start analysis
    print("\n2. Starting security analysis...")
    test_url = "https://example.com"
    result = run_dynamic_analysis(test_url)
    
    if result['status'] != 'pending':
        print(f"❌ Failed to start analysis: {result['message']}")
        return
    
    print(f"✅ Analysis started")
    print(f"Report will be saved to: {result['report_path']}")
    
    # Step 3: Monitor progress
    print("\n3. Monitoring analysis progress...")
    max_checks = 30  # Check for 5 minutes (30 * 10 seconds)
    for i in range(max_checks):
        status = check_report_status(result['report_path'])
        
        if status['status'] == 'ready':
            print(f"\n✅ Analysis completed!")
            print(f"Report saved to: {result['report_path']}")
            
            # Show report preview
            try:
                with open(result['report_path'], 'r') as f:
                    content = f.read()
                    print("\nReport Preview:")
                    print("="*50)
                    print(content[:500] + "..." if len(content) > 500 else content)
                    print("="*50)
            except Exception as e:
                print(f"Could not read report: {e}")
            return
            
        elif status['status'] == 'error':
            print(f"\n❌ Analysis failed: {status['message']}")
            return
            
        else:
            print(f"Status: {status['message']} (Check {i+1}/{max_checks})")
            time.sleep(10)  # Wait 10 seconds between checks
    
    print("\n⚠️ Monitoring timed out, but analysis might still be running")
    print(f"You can check the report at: {result['report_path']}")

if __name__ == "__main__":
    test_security_analyzer() 