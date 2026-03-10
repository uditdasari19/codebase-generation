#!/usr/bin/env python3
"""
test_semgrep_claude_analyzer.py - Test suite for the Semgrep-Claude Analyzer
"""

import os
import sys
import unittest
import json
import tempfile
import subprocess
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Ensure we have API key
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
if not ANTHROPIC_API_KEY:
    print("Error: ANTHROPIC_API_KEY not found in .env file")
    sys.exit(1)

# Path to analyzer script - using normalized Windows path
ANALYZER_SCRIPT = os.path.normpath(os.path.join("utils", "cb_security_analyzer", "static_analyzer_util.py"))

# Sample vulnerable code for testing
VULNERABLE_FLASK_APP = '''
from flask import Flask, request, redirect, render_template_string, session
import subprocess
import sqlite3
import os
import pickle
import hashlib

app = Flask(__name__)
app.secret_key = "hardcoded_secret_key_1234"  # Hardcoded secret key

def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/search')
def search():
    query = request.args.get('q', '')
    
    # SQL Injection vulnerability
    conn = get_db_connection()
    results = conn.execute(f"SELECT * FROM messages WHERE content LIKE '%{query}%'").fetchall()
    conn.close()
    
    return render_template_string('<h1>Results</h1>')

@app.route('/ping', methods=['POST'])
def ping_server():
    server = request.form.get('server', '')
    
    # Command injection vulnerability
    result = subprocess.check_output(f"ping -c 1 {server}", shell=True)
    
    return result.decode()

if __name__ == '__main__':
    app.run(debug=True)  # Debug mode enabled
'''

SQL_INJECTION_SAMPLE = '''
import sqlite3

def get_user(username):
    conn = sqlite3.connect('users.db')
    cur = conn.cursor()
    # SQL Injection vulnerability
    query = f"SELECT * FROM users WHERE username = '{username}'"
    cur.execute(query)
    return cur.fetchone()
'''

class TestSemgrepClaudeAnalyzer(unittest.TestCase):
    def setUp(self):
        # Check if semgrep is installed
        try:
            subprocess.run(["semgrep", "--version"], capture_output=True, check=True)
        except (subprocess.SubprocessError, FileNotFoundError):
            self.skipTest("Semgrep not found. Please install semgrep: pip install semgrep")
            
        # Create temporary directory for test files
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)
        
        # Windows-friendly file paths
        self.flask_app_path = self.temp_path / "vulnerable_flask_app.py"
        self.sql_injection_path = self.temp_path / "sql_injection.py"
        self.output_path = self.temp_path / "analysis_output.txt"
        
        # Create vulnerable Flask app file
        with open(self.flask_app_path, "w", encoding="utf-8") as f:
            f.write(VULNERABLE_FLASK_APP)
        
        # Create SQL injection sample file
        with open(self.sql_injection_path, "w", encoding="utf-8") as f:
            f.write(SQL_INJECTION_SAMPLE)

    def tearDown(self):
        # Clean up temporary directory
        self.temp_dir.cleanup()

    def run_analyzer(self, file_path, ruleset="p/security-audit"):
        """Run the Semgrep-Claude analyzer on a file"""
        # Check if analyzer script exists
        if not os.path.exists(ANALYZER_SCRIPT):
            raise FileNotFoundError(f"Analyzer script not found at {os.path.abspath(ANALYZER_SCRIPT)}")
            
        # Convert paths to strings with proper escaping for Windows
        file_path_str = str(file_path).replace('\\', '\\\\')
        output_path_str = str(self.output_path).replace('\\', '\\\\')
            
        cmd = [
            sys.executable,
            ANALYZER_SCRIPT,
            file_path_str,
            "--semgrep-config", ruleset,
            "--output", output_path_str,
            "--api-key", ANTHROPIC_API_KEY
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        # Read the output file
        if self.output_path.exists():
            with open(self.output_path, "r") as f:
                analysis_output = f.read()
        else:
            analysis_output = ""
            
        return {
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "analysis": analysis_output
        }

    def test_flask_app_analysis(self):
        """Test analyzing the vulnerable Flask application"""
        result = self.run_analyzer(self.flask_app_path)
        
        # Check that the analysis completed successfully
        self.assertEqual(result["returncode"], 0, 
                         f"Analyzer returned non-zero code: {result['stderr']}")
        
        # Check that analysis output exists
        self.assertTrue(len(result["analysis"]) > 0, 
                        "No analysis output was generated")
        
        # Check for detection of specific vulnerabilities
        analysis = result["analysis"].lower()
        
        self.assertIn("sql injection", analysis, 
                     "Failed to detect SQL injection vulnerability")
        
        self.assertIn("command injection", analysis, 
                     "Failed to detect command injection vulnerability")
        
        self.assertIn("hardcoded secret", analysis, 
                     "Failed to detect hardcoded secret key")
        
        self.assertIn("debug", analysis, 
                     "Failed to detect debug mode in production")
                     
        # Print summary
        print(f"Vulnerabilities detected in Flask app analysis: {analysis.count('vulnerability')}")
        
    def test_direct_analyzer_call(self):
        """Test direct function calls to the analyzer instead of subprocess"""
        # Add import with proper path handling
        import sys
        import os
        
        # Get the project root directory
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        if project_root not in sys.path:
            sys.path.insert(0, project_root)
            
        try:
            from utils.cb_security_analyzer.static_analyzer_util import SemgrepClaudeAnalyzer
        except ImportError as e:
            self.skipTest(f"Could not import analyzer module: {e}")
            return
        
        analyzer = SemgrepClaudeAnalyzer(
            api_key=ANTHROPIC_API_KEY,
            model="claude-3-7-sonnet-20250219"  # Use a faster model for testing
        )
        
        # Call the analyze_file method directly
        analysis = analyzer.analyze_file(str(self.flask_app_path))
        
        # Print the full analysis to see Claude's output
        print("\n===== DIRECT ANALYSIS RESULTS =====\n")
        print(analysis)
        
        # Basic assertions
        self.assertTrue(len(analysis) > 0)
        self.assertIn("sql injection", analysis.lower())

    def test_sql_injection_analysis(self):
        """Test analyzing the SQL injection sample"""
        result = self.run_analyzer(self.sql_injection_path)
        
        # Check that the analysis completed successfully
        self.assertEqual(result["returncode"], 0, 
                         f"Analyzer returned non-zero code: {result['stderr']}")
        
        # Check that analysis output exists
        self.assertTrue(len(result["analysis"]) > 0, 
                        "No analysis output was generated")
        
        # Check for detection of SQL injection
        analysis = result["analysis"].lower()
        self.assertIn("sql injection", analysis, 
                     "Failed to detect SQL injection vulnerability")
                     
        # Print summary
        print(f"Vulnerabilities detected in SQL injection analysis: {analysis.count('vulnerability')}")

    def test_different_rulesets(self):
        """Test using different Semgrep rulesets"""
        rulesets = ["p/owasp-top-ten", "p/flask"]
        
        for ruleset in rulesets:
            with self.subTest(ruleset=ruleset):
                result = self.run_analyzer(self.flask_app_path, ruleset)
                
                # Check that the analysis completed successfully
                self.assertEqual(result["returncode"], 0, 
                                f"Analyzer with ruleset {ruleset} failed: {result['stderr']}")
                
                # Check that analysis output exists
                self.assertTrue(len(result["analysis"]) > 0, 
                                f"No analysis output was generated for ruleset {ruleset}")
                
                # Print summary
                analysis = result["analysis"].lower()
                print(f"Ruleset {ruleset} detected {analysis.count('vulnerability')} vulnerabilities")

def run_tests():
    print("Starting Semgrep-Claude Analyzer tests...")
    
    # Validate analyzer script path
    analyzer_path = os.path.abspath(ANALYZER_SCRIPT)
    print(f"Looking for analyzer at: {analyzer_path}")
    
    if not os.path.exists(analyzer_path):
        print(f"WARNING: Analyzer script not found at {analyzer_path}")
        print("Please ensure the correct path is specified.")
        user_input = input("Continue with tests anyway? (y/n): ")
        if user_input.lower() != 'y':
            sys.exit(1)
    
    unittest.main(argv=['first-arg-is-ignored'], exit=False)

if __name__ == "__main__":
    run_tests()