#!/usr/bin/env python3
# STEPS
# cd utils/cb_security_analyzer
# docker compose up -d
# docker-compose run analyzer <target_url>
"""
zap_claude_analyzer.py - A utility that combines OWASP ZAP (Docker) and Claude for enhanced dynamic security analysis.
"""

import argparse
import json
import os
import sys
import time
import docker
from typing import Dict, List, Optional, Any
from zapv2 import ZAPv2  # from zaproxy package
from anthropic import Anthropic
from urllib.parse import urlparse
import datetime  # Add this import at the top

# Configuration
DEFAULT_MODEL = "claude-3-opus-20240229"
DEFAULT_ZAP_API_KEY = None
DEFAULT_ZAP_PORT = 8080
ZAP_DOCKER_IMAGE = "owasp/zap2docker-stable"

class ZapDockerManager:
    def __init__(self, port: int = DEFAULT_ZAP_PORT):
        self.port = port
        self.zap_host = os.getenv('ZAP_HOST', 'localhost')
        self.client = docker.from_env()
        self.container = None

    def start_zap(self) -> None:
        """Start ZAP Docker container"""
        try:
            print("Pulling latest ZAP Docker image...")
            self.client.images.pull("ghcr.io/zaproxy/zaproxy", tag="stable")

            print("Starting ZAP container...")
            self.container = self.client.containers.run(
                "ghcr.io/zaproxy/zaproxy:stable",
                command="zap.sh -daemon -host 0.0.0.0 -port 8080 " +
                       "-config api.addrs.addr.name=.* " +
                       "-config api.addrs.addr.regex=true " +
                       "-config database.recoverylog=false " +  # Performance optimization
                       "-config connection.timeoutInSecs=60",
                ports={'8080/tcp': self.port},
                remove=True,
                detach=True,
                healthcheck={
                    "test": ["CMD", "curl", "-f", f"http://localhost:{self.port}"],
                    "interval": 30000000000,  # 30s in nanoseconds
                    "timeout": 10000000000,   # 10s in nanoseconds
                    "retries": 3
                }
            )

            # Wait for ZAP to be ready
            self._wait_for_zap()
            print("ZAP is ready!")

        except Exception as e:
            print(f"Error starting ZAP container: {e}")
            sys.exit(1)

    def stop_zap(self) -> None:
        """Stop and remove ZAP container"""
        if self.container:
            try:
                self.container.stop()
                print("ZAP container stopped")
            except Exception as e:
                print(f"Error stopping ZAP container: {e}")

    def _wait_for_zap(self, timeout: int = 60) -> None:
        """Wait for ZAP to be ready"""
        import requests
        from requests.exceptions import RequestException
        
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                response = requests.get(f"http://{self.zap_host}:{self.port}")
                if response.status_code == 200:
                    return
            except RequestException:
                time.sleep(1)
                continue
        raise TimeoutError("ZAP failed to start within the timeout period")

class ZapClaudeAnalyzer:
    def __init__(
        self,
        claude_api_key: str,
        zap_port: int = DEFAULT_ZAP_PORT,
        model: str = DEFAULT_MODEL,
        max_tokens: int = 4000
    ):
        self.model = model
        self.max_tokens = max_tokens
        self.zap_port = zap_port
        
        # Setup Claude client
        self.client = Anthropic(api_key=claude_api_key)
        
        # Setup ZAP client (will be initialized when container starts)
        self.zap = None

        # Update ZAP URL - based on ZAP API examples
        host = os.getenv('ZAP_API_HOST', 'zap')
        port = os.getenv('ZAP_API_PORT', '8080')
        self.zap_url = f"{host}:{port}"

    def _initialize_zap(self):
        """Initialize ZAP connection"""
        # Based on official ZAP examples: https://github.com/zaproxy/zap-api-python/tree/master/examples
        try:
            self.zap = ZAPv2(proxies={'http': f'http://{self.zap_url}', 
                                     'https': f'http://{self.zap_url}'})
            print(f"Successfully connected to ZAP at {self.zap_url}")
        except Exception as e:
            print(f"Failed to connect to ZAP: {str(e)}")
            raise

    def start_scan(self, target_url: str, scan_policy: str = "Default Policy") -> Dict:
        """Start and run a ZAP scan against the target URL."""
        try:
            if not self.zap:
                self._initialize_zap()
            
            print(f"Connecting to ZAP at {self.zap_url}")
            print(f"Testing ZAP connection...")
            version = self.zap.core.version
            print(f"Connected to ZAP version: {version}")
            
            print(f"Starting ZAP scan of {target_url} using {self.zap_url}...")
            
            # Access the target
            print('Accessing target {}'.format(target_url))
            self.zap.urlopen(target_url)
            time.sleep(2)
            
            # Spider the target
            print("Starting spider scan...")
            spider_scan_id = self.zap.spider.scan(target_url)
            time.sleep(2)
            
            # Wait for spider to complete
            while int(self.zap.spider.status(spider_scan_id)) < 100:
                print(f"Spider progress: {self.zap.spider.status(spider_scan_id)}%")
                time.sleep(2)
            
            # Start active scan
            print("Starting active scan...")
            ascan_scan_id = self.zap.ascan.scan(target_url)
            time.sleep(2)
            
            # Wait for active scan to complete
            while int(self.zap.ascan.status(ascan_scan_id)) < 100:
                print(f"Active scan progress: {self.zap.ascan.status(ascan_scan_id)}%")
                time.sleep(5)
            
            # Get all alerts
            alerts = self.zap.core.alerts()
            return {"alerts": alerts}
            
        except Exception as e:
            print(f"Error during ZAP scan: {e}")
            return {"alerts": []}

    def analyze_with_claude(self, scan_results: Dict, target_url: str) -> str:
        """
        Send the ZAP scan results to Claude for enhanced analysis.
        """
        # Format ZAP findings for better Claude understanding
        formatted_findings = self._format_zap_findings(scan_results)
        
        prompt = f"""<analysis_request>
You are a senior security engineer and penetration tester. Analyze the following OWASP ZAP scan results for {target_url}.
Provide an enhanced security analysis that:

1. Explains each finding in detail (severity, potential impact, and how to fix it)
2. Provides specific remediation steps for each vulnerability
3. Suggests additional manual testing areas based on the findings
4. Provides a risk-based summary of all findings
5. Recommends security headers and configurations that could improve the security posture

TARGET URL: {target_url}

ZAP FINDINGS:
{formatted_findings}
</analysis_request>

<response_format>
Please structure your analysis with the following sections:
1. Executive Summary
2. Detailed Findings Analysis
3. Remediation Recommendations
4. Additional Testing Recommendations
5. Security Hardening Suggestions
6. Risk-Based Summary
</response_format>
"""

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            return response.content[0].text
        except Exception as e:
            return f"Error getting analysis from Claude: {str(e)}"

    def _format_zap_findings(self, scan_results: Dict) -> str:
        """Format ZAP findings for better Claude consumption."""
        if not scan_results.get("alerts"):
            return "No issues found by ZAP."
        
        formatted = []
        for idx, alert in enumerate(scan_results["alerts"], 1):
            formatted.append(f"Finding #{idx}:")
            formatted.append(f"  Name: {alert.get('name', 'N/A')}")
            formatted.append(f"  Risk Level: {alert.get('risk', 'N/A')}")
            formatted.append(f"  Confidence: {alert.get('confidence', 'N/A')}")
            formatted.append(f"  Description: {alert.get('description', 'N/A')}")
            formatted.append(f"  URL: {alert.get('url', 'N/A')}")
            formatted.append(f"  Parameter: {alert.get('param', 'N/A')}")
            formatted.append(f"  Solution: {alert.get('solution', 'N/A')}")
            formatted.append(f"  Reference: {alert.get('reference', 'N/A')}")
            formatted.append(f"  CWE ID: {alert.get('cweid', 'N/A')}")
            formatted.append(f"  WASC ID: {alert.get('wascid', 'N/A')}")
            formatted.append("")
        
        return "\n".join(formatted)

    def analyze_target(self, target_url: str, scan_policy: str = "Default Policy") -> str:
        """
        Main method to analyze a target using both ZAP and Claude.
        """
        # Run ZAP scan
        print(f"Starting security analysis of {target_url}...")
        scan_results = self.start_scan(target_url, scan_policy)
        
        # Run Claude analysis
        print(f"Performing analysis with Claude {self.model}...")
        claude_analysis = self.analyze_with_claude(scan_results, target_url)
        
        return claude_analysis

def save_report_to_file(analysis: str, target_url: str, output_path: str = None) -> str:
    """Save the analysis report to a file"""
    if not output_path:
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"/app/reports/security_report_{timestamp}.txt"

    print(f"Attempting to save report to: {output_path}")
    try:
        # Create reports directory if it doesn't exist
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        print(f"Created directory: {os.path.dirname(output_path)}")
        print(f"Directory exists: {os.path.exists(os.path.dirname(output_path))}")
        print(f"Directory is writable: {os.access(os.path.dirname(output_path), os.W_OK)}")
        
        with open(output_path, 'w') as f:
            # Write report header
            f.write("=" * 80 + "\n")
            f.write(f"Security Analysis Report for {target_url}\n")
            f.write(f"Generated on: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")
            
            # Write analysis content
            f.write(analysis)
        print(f"Successfully wrote report to: {output_path}")
            
        return output_path
    except Exception as e:
        print(f"Error saving report: {e}")
        print(f"Current working directory: {os.getcwd()}")
        print(f"Directory contents: {os.listdir('.')}")
        print(f"Full path attempted: {os.path.abspath(output_path)}")
        return None

def main():
    # Add debug prints for environment variables
    print("Debug: Environment variables:")
    print(f"ANTHROPIC_API_KEY: {os.getenv('ANTHROPIC_API_KEY')}")
    print(f"ZAP_API_HOST: {os.getenv('ZAP_API_HOST')}")
    print(f"ZAP_API_PORT: {os.getenv('ZAP_API_PORT')}")
    
    parser = argparse.ArgumentParser(description="Analyze web applications using OWASP ZAP (Docker) and Claude")
    parser.add_argument("url", help="Target URL to analyze")
    parser.add_argument("--zap-port", help="Port for ZAP Docker container", type=int, default=DEFAULT_ZAP_PORT)
    parser.add_argument("--model", help="Claude model to use", default=DEFAULT_MODEL,
                        choices=["claude-3-opus-20240229", "claude-3-sonnet-20240229", 
                                "claude-3-haiku-20240307", "claude-3-5-sonnet-20240620",
                                "claude-3-7-sonnet-20250219"])
    parser.add_argument("--max-tokens", help="Maximum tokens for Claude response", type=int, default=4000)
    parser.add_argument("--output", help="Output file path (default: print to stdout)")
    parser.add_argument("--scan-policy", help="ZAP scan policy to use", default="Default Policy")
    args = parser.parse_args()

    # Get API key from environment
    api_key = os.getenv('ANTHROPIC_API_KEY')
    if not api_key:
        print("Error: ANTHROPIC_API_KEY environment variable is required")
        sys.exit(1)

    analyzer = ZapClaudeAnalyzer(
        claude_api_key=api_key,
        zap_port=args.zap_port,
        model=args.model,
        max_tokens=args.max_tokens
    )
    
    analysis = analyzer.analyze_target(args.url, args.scan_policy)
    
    # Save report to file
    output_file = save_report_to_file(analysis, args.url, args.output)
    
    if output_file:
        print(f"\nAnalysis report saved to: {output_file}")
        # Also print a summary to terminal
        print("\n===== ANALYSIS SUMMARY =====")
        print(f"Target URL: {args.url}")
        print(f"Scan completed at: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("See the full report in the output file for details.")
    else:
        # Fallback to console output if file save fails
        print("\n===== ANALYSIS RESULTS =====\n")
        print(analysis)

if __name__ == "__main__":
    main() 