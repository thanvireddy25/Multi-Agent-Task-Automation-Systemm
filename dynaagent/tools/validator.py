import ast
import logging
from typing import Tuple, List

logger = logging.getLogger("dynaagent.tools.validator")

FORBIDDEN_CALLS = {
    "eval", "exec", "__import__", "globals", "locals", "compile",
    "open", "input", "breakpoint", "getattr", "setattr", "delattr"
}

FORBIDDEN_MODULES = {
    "subprocess", "shutil", "sys", "pty", "ctypes", "multiprocessing",
    "threading", "socket", "pickle", "marshal", "importlib", "os.path", "pathlib"
}

class ToolValidationError(Exception):
    """Raised when generated tool Python code violates AST security rules."""
    pass

class ToolValidator:
    """
    Validates generated tool source code using AST parsing to enforce strict code safety boundaries.
    """
    @staticmethod
    def validate_code(code: str, expected_function_name: str) -> Tuple[bool, str]:
        if not code or not code.strip():
            return False, "Code string is empty"

        # 1. Path Traversal & Sensitive File Strings Check
        if ".." in code or "/etc/" in code or "C:\\Windows" in code or ".env" in code or "id_rsa" in code:
            return False, "Security Violation: Path traversal or sensitive path access detected in code!"

        # 2. Check Python Syntax via AST
        try:
            tree = ast.parse(code)
        except SyntaxError as se:
            return False, f"Python Syntax Error: {str(se)}"

        found_function = False

        # 3. Inspect AST Nodes for Security & Structure
        for node in ast.walk(tree):
            # Check function definition
            if isinstance(node, ast.FunctionDef):
                if node.name == expected_function_name:
                    found_function = True

            # Check forbidden attribute access (e.g. __class__, __subclasses__, __globals__)
            elif isinstance(node, ast.Attribute):
                if node.attr.startswith("__") and node.attr.endswith("__"):
                    return False, f"Security Violation: Forbidden dunder attribute access '{node.attr}' detected!"
                if isinstance(node.value, ast.Name) and node.value.id in FORBIDDEN_MODULES:
                    return False, f"Security Violation: Forbidden module attribute call '{node.value.id}.{node.attr}' detected!"

            # Check forbidden function calls
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                    return False, f"Security Violation: Forbidden call '{node.func.id}()' detected!"
                elif isinstance(node.func, ast.Attribute):
                    if isinstance(node.func.value, ast.Name):
                        mod_name = node.func.value.id
                        func_name = node.func.attr
                        if mod_name in FORBIDDEN_MODULES:
                            return False, f"Security Violation: Forbidden module call '{mod_name}.{func_name}()' detected!"
                        if mod_name == "os" and func_name in {"system", "popen", "exec", "execl", "execv", "fork", "kill", "remove", "rmdir", "unlink", "rename"}:
                            return False, f"Security Violation: Forbidden call 'os.{func_name}()' detected!"

            # Check forbidden import statements
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name in FORBIDDEN_MODULES or alias.name.split('.')[0] in FORBIDDEN_MODULES:
                        return False, f"Security Violation: Forbidden import '{alias.name}' detected!"

            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if mod in FORBIDDEN_MODULES or mod.split('.')[0] in FORBIDDEN_MODULES:
                    return False, f"Security Violation: Forbidden import from '{mod}' detected!"

        if not found_function:
            return False, f"Validation Error: Expected function definition 'def {expected_function_name}(...)' not found in code!"

        return True, "Code passed security validation"
