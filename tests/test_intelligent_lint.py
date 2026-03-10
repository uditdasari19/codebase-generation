#!/usr/bin/env python3

import os
import sys
import argparse

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
                                
from utils.cbdbg.intelligent_lint import intelligent_lint_file
from utils.cbdbg.lint_code import lint_file

# Detect language from file extension
def detect_language_from_extension(file_path: str) -> str:
    ext = os.path.splitext(file_path)[1].lstrip('.').lower()
    aliases = {
        "py": "python",
        "js": "javascript",
        "ts": "typescript",
        "sh": "shell",
        "rb": "ruby",
        "html": "html",
        "css": "css",
        "json": "json",
        "yml": "yaml",
        "yaml": "yaml",
        "php": "php",
        "c": "c",
        "cpp": "cpp",
        "cc": "cpp",
        "md": "markdown"
    }
    return aliases.get(ext, ext)

# Main CLI interface for testing a single file
def main():
    parser = argparse.ArgumentParser(description="Lint a single file with optional language detection.")
    parser.add_argument("file_path", nargs="?", help="Path to the file to lint")
    parser.add_argument("-l", "--language", help="Specify programming language (optional)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Show verbose output and changes")
    parser.add_argument("--all", action="store_true", help="Run on all test_lint files and revert after linting")

    args = parser.parse_args()
    if args.all:
        test_all_languages_in_test_folder(verbose=args.verbose)
        return 0
    file_path = os.path.abspath(args.file_path)

    if not os.path.exists(file_path):
        print(f"Error: File not found: {file_path}")
        return 1

    language = args.language or detect_language_from_extension(file_path)
    print(f"Linting {file_path} (Language: {language})")

    if args.verbose:
        with open(file_path, "r", encoding="utf-8") as f:
            original_content = f.read()
    else:
        original_content = None  # fallback if not verbose

    try:
        success, message = lint_file(file_path, language)

        if success:
            print(f"Success: {message}")
            if args.verbose:
                with open(file_path, "r", encoding="utf-8") as f:
                    new_content = f.read()

                if original_content != new_content:
                    print("\n🔧 Changes made:")
                    for i, (old, new) in enumerate(zip(original_content.splitlines(), new_content.splitlines())):
                        if old != new:
                            print(f"Line {i+1}:\n  - Old: {old}\n  + New: {new}\n")
                else:
                    print(" No changes were needed.")
            return 0
        else:
         print(f"Error: {message}")
         return 1
    finally:
    # Always revert file back if original content was loaded
        if original_content is not None:
            with open(file_path, "w", encoding="utf-8") as f:
             f.write(original_content)
            print("Reverted test file to original state.")

# Batch test all test_lint files and revert changes
def test_all_languages_in_test_folder(verbose=False):
    test_folder = os.path.join(os.path.dirname(__file__), "test_lint")
    if not os.path.exists(test_folder):
        print("Test folder not found.")
        return

    test_files = [
        f for f in os.listdir(test_folder)
        if os.path.isfile(os.path.join(test_folder, f))
    ]

    for filename in test_files:
        file_path = os.path.join(test_folder, filename)
        if file_path.endswith(".class") or not os.path.splitext(file_path)[1]:
            print(f"⚠️ Skipping non-source file: {file_path}")
            continue
        print(f"\n Testing lint on: {file_path}")

        with open(file_path, "r", encoding="utf-8") as f:
            original_content = f.read()

        try:
            lang = detect_language_from_extension(file_path)
            success, message = lint_file(file_path, lang)
            print("Success:" if success else "Failed:", message)

            if verbose:
                with open(file_path, "r", encoding="utf-8") as f:
                    new_content = f.read()

                if original_content != new_content:
                    print("⚠️ File was modified during test.")
                    for i, (old, new) in enumerate(zip(original_content.splitlines(), new_content.splitlines())):
                        if old != new:
                            print(f"Line {i+1}:\n  - Old: {old}\n  + New: {new}")
                else:
                    print("🟢 No changes needed.")
        finally:
            # Always restore the file to its original state
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(original_content)
            print("Reverted to original content.")


# Entry point
if __name__ == "__main__":
    # To test one file via CLI:
    sys.exit(main())

    # To test all files in test_lint folder, comment above and uncomment below:
    # test_all_languages_in_test_folder()
