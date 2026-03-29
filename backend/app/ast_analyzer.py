from ast_grep_py import SgRoot


def find_functions(code: str) -> list[dict]:
    root = SgRoot(code, lang='c')
    nodes = root.root().find_all(kind="function_definition")
    results = []
    for node in nodes:
        func_decl = node.find(kind="function_declarator")
        if func_decl:
            name_node = func_decl.field("declarator")
            if name_node:
                results.append({"name": name_node.text(), "code": node.text()})
    return results
