import os
import math
from agents import WebSearchTool, function_tool

# 1. Base Search Tool
search = WebSearchTool()

# 2. Base Calculator Tool
@function_tool
def calculator(operation: str, a: float, b: float) -> float:
    """Performs mathematical operations on numbers."""
    op = operation.lower().strip()
    if op in ["+", "add", "addition", "plus", "sum"]:
        return a + b
    elif op in ["-", "subtract", "minus", "difference"]:
        return a - b
    elif op in ["*", "multiply", "times", "product"]:
        return a * b
    elif op in ["/", "divide", "division", "divided by"]:
        return a / b if b != 0 else float("inf")
    elif op in ["^", "pow", "power", "exponent"]:
        return math.pow(a, b)
    elif op in ["sqrt", "square root"]:
        return math.sqrt(a) if a >= 0 else float("nan")
    else:
        return 0.0

BASE_TOOLS = {
    "calculator": calculator,
    "search": search
}
