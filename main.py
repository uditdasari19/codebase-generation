
from cdbgen import cbgen
from cdbdbg import editcb
import json
import os
import sys

# Add the current directory to Python path to ensure proper imports
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
import argparse
from datetime import datetime
from utils.watcher import start_watcher, stop_watcher, update_config

# Define a fixed output directory for the codebase
CODEBASE_DIR = ""

def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="Code generation and debugging tool with terminal monitoring and time machine capabilities")
    
    # Create subparsers for different command modes
    subparsers = parser.add_subparsers(dest='mode', help='Operation mode')
    
    # Standard code generation mode (default)
    gen_parser = subparsers.add_parser('gen', help='Generate or edit code (default mode)')
    
    # Add arguments for the main functionality
    gen_parser.add_argument('--output-dir', type=str, default=CODEBASE_DIR,
                        help=f'Output directory for generated code (default: {CODEBASE_DIR})')
    
    # Add arguments for the watcher
    gen_parser.add_argument('--watch', action='store_true',
                         help='Enable terminal watcher that narrates what\'s happening')
    gen_parser.add_argument('--watch-interval', type=int, default=10,
                         help='Interval in seconds between watcher processing (default: 10)')
    gen_parser.add_argument('--watch-max-tokens', type=int, default=5000,
                         help='Maximum tokens to process in one watcher batch (default: 5000)')
    gen_parser.add_argument('--watch-no-save', action='store_true',
                         help='Disable saving watcher narratives to file')
    gen_parser.add_argument('--watch-output-dir', type=str, default='watcher_logs',
                         help='Output directory for watcher logs (default: watcher_logs)')
    gen_parser.add_argument('--watch-silent', action='store_true',
                         help='Disable printing watcher narratives to terminal')
    
    # Time machine mode for viewing and managing snapshots
    time_parser = subparsers.add_parser('time', help='Time machine operations for viewing and managing snapshots')
    time_subparsers = time_parser.add_subparsers(dest='time_cmd', help='Time machine command')
    
    # List snapshots
    list_parser = time_subparsers.add_parser('list', help='List available snapshots')
    list_parser.add_argument('--limit', '-l', type=int, help='Maximum number of snapshots to list')
    list_parser.add_argument('--json', '-j', action='store_true', help='Output in JSON format')
    
    # Get snapshot info
    info_parser = time_subparsers.add_parser('info', help='Get information about a specific snapshot')
    info_parser.add_argument('snapshot_id', help='ID of the snapshot')
    info_parser.add_argument('--json', '-j', action='store_true', help='Output in JSON format')
    
    # Restore snapshot
    restore_parser = time_subparsers.add_parser('restore', help='Restore a snapshot')
    restore_parser.add_argument('snapshot_id', help='ID of the snapshot to restore')
    restore_parser.add_argument('target_dir', help='Directory where to restore the snapshot')
    restore_parser.add_argument('--no-snapshot', action='store_true', help='Do not create snapshots before and after restore')
    
    # Delete snapshot
    delete_parser = time_subparsers.add_parser('delete', help='Delete a snapshot')
    delete_parser.add_argument('snapshot_id', help='ID of the snapshot to delete')
    
    # Cleanup snapshots
    cleanup_parser = time_subparsers.add_parser('cleanup', help='Clean up old snapshots')
    cleanup_parser.add_argument('--keep', '-k', type=int, default=50, help='Number of snapshots to keep')
    
    # Diff snapshots
    diff_parser = time_subparsers.add_parser('diff', help='Compare two snapshots')
    diff_parser.add_argument('snapshot1', help='First snapshot ID')
    diff_parser.add_argument('snapshot2', help='Second snapshot ID')
    diff_parser.add_argument('--json', '-j', action='store_true', help='Output in JSON format')
    
    # Index command
    index_parser = time_subparsers.add_parser('index', help='Index snapshots for semantic search')
    index_group = index_parser.add_mutually_exclusive_group(required=True)
    index_group.add_argument('snapshot_id', nargs='?', help='ID of the snapshot to index')
    index_group.add_argument('--all', '-a', action='store_true', help='Index all snapshots')
    
    # Search command
    search_parser = time_subparsers.add_parser('search', help='Search a snapshot using semantic search')
    search_parser.add_argument('snapshot_id', help='ID of the snapshot to search')
    search_parser.add_argument('query', help='Search query')
    search_parser.add_argument('--limit', '-l', type=int, default=10, help='Maximum number of results to return')
    search_parser.add_argument('--json', '-j', action='store_true', help='Output raw results in JSON format')
    
    # Parse arguments
    args = parser.parse_args()
    
    # Set default mode if none specified
    if not hasattr(args, 'mode') or args.mode is None:
        args.mode = 'gen'
    
    return args

def setup_watcher(args):
    """Set up and start the terminal watcher if enabled."""
    if args.watch:
        # Update watcher configuration
        update_config(
            process_interval=args.watch_interval,
            max_tokens=args.watch_max_tokens,
            save_to_file=not args.watch_no_save,
            output_dir=args.watch_output_dir,
            print_to_terminal=not args.watch_silent
        )
        
        # Start the watcher
        start_watcher()
        
        print(f"Terminal watcher started with interval={args.watch_interval}s")

def handle_time_machine_commands(args):
    """Handle time machine commands."""
    from utils.timemachine.cli import (
        command_list, command_info, command_restore, 
        command_delete, command_cleanup, command_diff,
        command_index, command_search
    )
    
    # Execute the appropriate command
    if args.time_cmd == 'list':
        return command_list(args)
    elif args.time_cmd == 'info':
        return command_info(args)
    elif args.time_cmd == 'restore':
        return command_restore(args)
    elif args.time_cmd == 'delete':
        return command_delete(args)
    elif args.time_cmd == 'cleanup':
        return command_cleanup(args)
    elif args.time_cmd == 'diff':
        return command_diff(args)
    elif args.time_cmd == 'index':
        return command_index(args)
    elif args.time_cmd == 'search':
        return command_search(args)
    else:
        print("Error: No time machine command specified.")
        print("Available commands: list, info, restore, delete, cleanup, diff, index, search")
        return 1

def run_code_generation(args):
    """Run the code generation process."""
    # Set up terminal watcher if enabled
    setup_watcher(args)
    
    try:
        # Main code generation logic
        print("Generating complex codebase with cbgen...")
        # The watcher is now started automatically by cbgen, so we don't need to start it here
        # We also don't need to stop it as cbgen will handle that
        result = cbgen(
           user_prompt="""
Create a comprehensive Machine Learning Operations (MLOps) platform with the following components:

1. A data ingestion pipeline that can handle streaming and batch data from multiple sources (S3, Kafka, databases) with support for various formats (CSV, Parquet, JSON, Avro).

2. A feature engineering framework supporting vectorization, embedding generation, categorical encoding, and numerical transformations with automated feature selection.

3. A model training pipeline supporting various model types (neural networks, gradient boosting, SVMs, ensemble methods) with hyperparameter optimization using Bayesian methods.

4. A model registry for versioning and cataloging models with their metadata, performance metrics, and lineage tracking.

5. A model deployment system supporting various deployment patterns (canary, blue/green, shadow) with A/B testing capabilities.

6. A model monitoring system for detecting data drift, concept drift, and performance degradation with automated alerting.

7. A feedback loop system for continuous model improvement based on production performance data.

8. A distributed training module for handling large-scale models using parameter servers and data parallelism.

9. A dashboard for visualization of model metrics, data distributions, and system health.

10. An experiment tracking system to compare different model versions and configurations.

11. An automated documentation generator that creates technical and user documentation from code.

12. A comprehensive CI/CD pipeline for testing, building, and deploying the entire platform.

13. A permission and security layer with role-based access control and audit logging.

14. A scheduling system for periodic retraining and batch inference jobs.

Include thorough unit tests, integration tests, benchmarks, and examples of each component's usage. Ensure the platform is modular, extensible, scalable, and follows best practices in software design.
""", output_dir=args.output_dir
        )

        print(f"Generated codebase saved to {args.output_dir}")
        print("Generation complete. Structure overview:")
        print(json.dumps(result.get("stats", {"message": "Stats not available"}), indent=2))
        return 0
    finally:
        # The watcher is now stopped automatically by cbgen, so we don't need to stop it here
        # However, we keep this as a fallback in case it wasn't stopped properly
        if args.watch:
            try:
                stop_watcher()
            except Exception as e:
                print(f"Warning: Error stopping watcher (it may have already been stopped): {e}")

def main():
    """Main entry point."""
    # Parse command-line arguments
    args = parse_arguments()
    
    # Execute appropriate action based on mode
    if args.mode == 'gen':
        return run_code_generation(args)
    elif args.mode == 'time':
        return handle_time_machine_commands(args)
    else:
        print(f"Error: Unknown mode '{args.mode}'")
        return 1

    # Now use editcb with a complex debugging task
#     print("\nPerforming complex edits on the generated codebase...")
#     debug_request = """
# The MLOps platform has several critical issues that need to be addressed:

# 1. The data ingestion pipeline doesn't handle schema evolution and data validation efficiently. Implement a schema registry integration with support for backward and forward compatibility checking.

# 2. The feature engineering framework lacks support for online feature computation. Add a real-time feature serving layer with feature consistency guarantees between training and inference.

# 3. The model training pipeline needs better support for distributed deep learning workloads. Implement distributed training with Horovod or PyTorch DDP with fault tolerance and checkpoint management.

# 4. The model registry lacks proper model governance. Add model approval workflows, compliance documentation capabilities, and model risk assessment scoring.

# 5. The deployment system doesn't properly handle model dependencies and environment management. Implement containerization for model deployment with reproducible environments.

# 6. The monitoring system isn't detecting subtle forms of data drift efficiently. Implement advanced statistical methods for multivariate drift detection using Wasserstein distance and KL divergence metrics.

# 7. The feedback loop system isn't properly capturing human feedback alongside automated metrics. Add an annotation interface for domain experts to provide qualitative feedback on model predictions.

# 8. The distributed training module has inefficient gradient communication patterns. Implement gradient compression, gradient accumulation, and mixed precision training to improve training throughput.

# 9. The dashboard lacks predictive maintenance capabilities. Add anomaly detection for system metrics with predictive alerts before system degradation occurs.

# 10. The experiment tracking system doesn't handle large artifacts efficiently. Implement deduplication, compression, and chunked transfers for experiment artifacts.

# 11. The CI/CD pipeline isn't properly testing for performance regressions. Add automated performance benchmarking with historical comparison.

# 12. The permission system doesn't support fine-grained data access controls. Implement column-level and row-level security for data assets.

# 13. The scheduling system doesn't handle complex workflow dependencies. Implement DAG-based workflow orchestration with conditional execution paths.

# 14. Add comprehensive logging for model explainability during inference, including feature importance, attention weights, and counterfactual explanations.

# 15. Implement secure multi-party computation for federated learning across organizational boundaries while preserving data privacy.

# Make sure all changes are consistent with the overall architecture, maintain backward compatibility, and include updated tests and documentation.
# """

#     try:
#         # Edit the codebase in place
#         debug_summary = editcb(result["dag"], result["structure"], debug_request, output_dir=args.output_dir)
#         print("\nComplex edits completed. Summary of changes:")
#         print(json.dumps(debug_summary, indent=2))
        
#         print(f"\nAll operations complete. The updated codebase is available at {args.output_dir}")
#     except Exception as e:
#         print(f"\nError during edit process: {str(e)}")
#         print("Debug process failed, but code generation was completed successfully.")

if __name__ == "__main__":
    sys.exit(main())