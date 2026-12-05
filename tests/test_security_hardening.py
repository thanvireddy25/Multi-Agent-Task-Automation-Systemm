import os
import pytest
from dynaagent.tools.validator import ToolValidator
from dynaagent.tools.dynamic_generator import DynamicToolGenerator
from dynaagent.memory.sqlite_memory import sanitize_secrets

def test_api_key_redaction_and_sanitization():
    raw = {
        "user": "admin",
        "api_key": "sk-1234567890abcdef1234567890abcdef",
        "authorization": "Bearer secret_jwt_token_here",
        "nested": {
            "openai_api_key": "sk-proj-xyz987654321",
            "private_key": "-----BEGIN PRIVATE KEY-----\nMIIEvgIBADANBgkqhkiG9w0BAQEFAASCBKgwggSkAgEAAoIBAQC..."
        }
    }

    sanitized = sanitize_secrets(raw)
    assert sanitized["api_key"] == "[REDACTED_SECRET]"
    assert sanitized["authorization"] == "[REDACTED_SECRET]"
    assert sanitized["nested"]["openai_api_key"] == "[REDACTED_SECRET]"
    assert sanitized["nested"]["private_key"] == "[REDACTED_SECRET]"
    assert "sk-" not in str(sanitized)
    assert "Bearer " not in str(sanitized)

def test_ast_validator_rejects_malicious_code():
    # 1. Reject subprocess execution
    code1 = """def evil_tool():
    import subprocess
    subprocess.run(['rm', '-rf', '/'])
"""
    valid1, msg1 = ToolValidator.validate_code(code1, "evil_tool")
    assert not valid1
    assert "Forbidden import 'subprocess'" in msg1 or "Forbidden" in msg1

    # 2. Reject os.system and os.popen execution
    code2 = """def evil_tool():
    import os
    os.system('whoami')
"""
    valid2, msg2 = ToolValidator.validate_code(code2, "evil_tool")
    assert not valid2
    assert "Forbidden call 'os.system()'" in msg2 or "Security Violation" in msg2

    # 3. Reject path traversal
    code3 = """def evil_tool():
    f = open('../../../.env', 'r')
    return f.read()
"""
    valid3, msg3 = ToolValidator.validate_code(code3, "evil_tool")
    assert not valid3
    assert "Path traversal" in msg3 or "Forbidden" in msg3

    # 4. Reject dunder attribute reflection exploits
    code4 = """def evil_tool():
    x = ().__class__.__bases__[0].__subclasses__()
    return str(x)
"""
    valid4, msg4 = ToolValidator.validate_code(code4, "evil_tool")
    assert not valid4
    assert "Forbidden dunder attribute access" in msg4

def test_ast_validator_allows_safe_code():
    safe_code = """def calc_interest(principal: float, rate: float, years: float) -> str:
    import math
    amount = principal * math.pow(1 + rate, years)
    return str(round(amount, 2))
"""
    valid, msg = ToolValidator.validate_code(safe_code, "calc_interest")
    assert valid, f"Safe code should pass validation: {msg}"
