import sys
import os
import json
sys.path.insert(0, '/Users/uditdasari/projects/codebase-generation')
from ast_hopping_impl.hoptree_utils.build_hoptree import build_hoptree_from_directory

if __name__ == "__main__":
    hoptree = build_hoptree_from_directory("/Users/uditdasari/projects/codebase-generation/ast_hopping_impl/parser_utils/test_data")
    # Pretty print the JSON with indentation
    json_str = hoptree.to_json()
    parsed_json = json.loads(json_str)
    formatted_json = json.dumps(parsed_json, indent=2)
    print(formatted_json) 