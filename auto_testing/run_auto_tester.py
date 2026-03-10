#!/usr/bin/env python3
"""
Example script showing how to use the AutoTesterAgent and consume its structured output.
This demonstrates how to call the auto-tester from another script and get detailed results.
"""

import sys
import os
import json
from pathlib import Path

# Add the current directory to the path to import auto_tester_agent
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from auto_tester_agent import AutoTesterAgent

def print_test_results(result: dict) -> None:
    """
    Print formatted test results from the auto-tester agent.
    
    Args:
        result: The structured result dictionary from auto-tester
    """
    print("=" * 80)
    print("🧪 AUTO-TESTER RESULTS")
    print("=" * 80)
    
    # Basic information
    print(f"📁 Target File: {result['target_file']}")
    print(f"🧪 Test File: {result['test_file']}")
    print(f"✅ Success: {result['success']}")
    print(f"🔄 Total Attempts: {result['summary']['total_attempts']}")
    
    # File analysis
    if result.get('file_analysis'):
        analysis = result['file_analysis']
        print(f"\n📊 FILE ANALYSIS:")
        print(f"  - Classes: {len(analysis.get('classes', []))}")
        print(f"  - Functions: {len(analysis.get('functions', []))}")
        print(f"  - Async Functions: {len(analysis.get('async_functions', []))}")
        print(f"  - External Dependencies: {', '.join(analysis.get('external_deps', [])) or 'None'}")
    
    # Final test results
    if result.get('final_test_results'):
        test_results = result['final_test_results']
        print(f"\n🎯 FINAL TEST RESULTS:")
        print(f"  - Total Tests: {test_results.get('total_tests', 0)}")
        print(f"  - ✅ Passed: {test_results.get('passed', 0)}")
        print(f"  - ❌ Failed: {test_results.get('failed', 0)}")
        print(f"  - ⏭️ Skipped: {test_results.get('skipped', 0)}")
        print(f"  - 💥 Errors: {test_results.get('errors', 0)}")
        
        if test_results.get('execution_time'):
            print(f"  - ⏱️ Execution Time: {test_results['execution_time']:.2f}s")
        
        # Detailed test breakdown
        if test_results.get('failed_tests'):
            print(f"\n❌ FAILED TESTS ({len(test_results['failed_tests'])}):")
            for test in test_results['failed_tests']:
                print(f"  - {test['name']}")
                if test.get('failure_details'):
                    # Show first few lines of failure details
                    details_lines = test['failure_details'].split('\n')[:3]
                    for line in details_lines:
                        if line.strip():
                            print(f"    {line.strip()}")
                    if len(test['failure_details'].split('\n')) > 3:
                        print("    ...")
        
        if test_results.get('skipped_tests'):
            print(f"\n⏭️ SKIPPED TESTS ({len(test_results['skipped_tests'])}):")
            for test in test_results['skipped_tests']:
                print(f"  - {test['name']}: {test.get('reason', 'No reason provided')}")
        
        if test_results.get('passed_tests'):
            print(f"\n✅ PASSED TESTS ({len(test_results['passed_tests'])}):")
            for test in test_results['passed_tests'][:5]:  # Show first 5
                print(f"  - {test['name']}")
            if len(test_results['passed_tests']) > 5:
                print(f"  ... and {len(test_results['passed_tests']) - 5} more")
    
    # Code bugs detected
    if result['summary'].get('code_bugs_detected'):
        print(f"\n🐛 CODE BUGS DETECTED:")
        for bug in result['summary']['code_bugs_detected']:
            print(f"  - {bug}")
        print("  ✅ This is GOOD - tests are catching real bugs!")
    
    # Recommendations
    if result['summary'].get('recommendations'):
        print(f"\n💡 RECOMMENDATIONS:")
        for rec in result['summary']['recommendations']:
            print(f"  {rec}")
    
    # Attempt details (if multiple attempts)
    # if len(result.get('attempts', [])) > 1:
    #     print(f"\n🔄 ATTEMPT DETAILS:")
    #     for attempt in result['attempts']:
    #         print(f"  Attempt {attempt['attempt_number']}:")
    #         print(f"    - Test code generated: {attempt['test_code_generated']}")
    #         print(f"    - Test file saved: {attempt['test_file_saved']}")
    #         print(f"    - Tests executed: {attempt['tests_executed']}")
    #         print(f"    - Success: {attempt['success']}")
    #         if attempt.get('failure_analysis') and attempt['failure_analysis'].get('suggestions'):
    #             print(f"    - Issues: {', '.join(attempt['failure_analysis']['suggestions'])}")

def save_results_to_json(result: dict, output_file: str) -> None:
    """
    Save the structured results to a JSON file.
    
    Args:
        result: The structured result dictionary
        output_file: Path to save the JSON file
    """
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"\n💾 Results saved to: {output_file}")
    except Exception as e:
        print(f"\n❌ Failed to save results to JSON: {e}")

def main():
    """Main function to demonstrate auto-tester usage."""
    if len(sys.argv) < 2:
        print("Usage: python run_auto_tester.py <path_to_python_file> [--save-json output.json]")
        print("\nExample:")
        print("  python run_auto_tester.py ../tic-tac-python/game_logic.py")
        print("  python run_auto_tester.py ../models.py --save-json results.json")
        sys.exit(1)
    
    target_file = sys.argv[1]
    save_json = False
    json_output = None
    
    # Parse command line arguments
    if len(sys.argv) > 2 and sys.argv[2] == '--save-json':
        save_json = True
        json_output = sys.argv[3] if len(sys.argv) > 3 else 'auto_tester_results.json'
    
    if not os.path.exists(target_file):
        print(f"❌ Error: File {target_file} does not exist.")
        sys.exit(1)
    
    if not target_file.endswith('.py'):
        print("❌ Error: Target file must be a Python file (.py)")
        sys.exit(1)
    
    print(f"🚀 Starting auto-tester analysis for: {target_file}")
    print("-" * 60)
    
    # Create and run the auto-tester agent
    agent = AutoTesterAgent(target_file)
    result = agent.generate_and_test_with_retry()
    
    # Print formatted results
    print_test_results(result)
    
    # Save to JSON if requested
    if save_json and json_output:
        save_results_to_json(result, json_output)
    
    # Return appropriate exit code
    sys.exit(0 if result["success"] else 1)

if __name__ == "__main__":
    main() 