from ast_hopping_impl.executor.tools.search_handle import search_handle_tool
from ast_hopping_impl.globals.hoptree import get_hoptree, set_hoptree

if __name__ == "__main__":
    from ast_hopping_impl.hoptree_utils.build_hoptree import build_hoptree_from_directory

    # Load the real HopTree again to make sure it’s fresh
    hoptree = build_hoptree_from_directory("ast_hopping_impl/testing/test_codebase")
    set_hoptree(hoptree)

    query = "Which animals can fly?"
    from ast_hopping_impl.executor.tools.search_handle import search_handle

    results = search_handle(hoptree, query)
    print("[Final Result IDs]", results)
