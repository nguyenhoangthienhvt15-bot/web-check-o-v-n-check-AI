"""
Math Formatting & LaTeX Density Service:
Chuẩn hóa cú pháp công thức toán học (OMML/LaTeX) và kiểm tra tính sẵn sàng của bộ biên dịch Typst.
"""

import re
from typing import Any, Dict

try:
    import typst as _typst_mod  # noqa: F401
    _HAS_TYPST = True
except ImportError:
    _HAS_TYPST = False


class MCPLatexMathBridge:
    def __init__(self):
        self.supported_functions = [
            "int", "iint", "iiint", "oint", "sum", "prod", "lim",
            "frac", "sqrt", "partial", "nabla", "matrix", "vec",
        ]

    def normalize_latex(self, latex_str: str) -> str:
        """Chuẩn hóa cú pháp LaTeX cơ bản."""
        if not latex_str:
            return ""

        latex_str = re.sub(r'(\w)\s*d([xytlzr]|\\theta|\\phi)\b', r'\1 \, d\2', latex_str)
        latex_str = re.sub(r'_([a-zA-Z0-9]{2,})', r'_{\1}', latex_str)
        latex_str = re.sub(r'\^([a-zA-Z0-9]{2,})', r'^{\1}', latex_str)
        latex_str = re.sub(r'\\sqrt\s*\((.*?)\)', r'\\sqrt{\1}', latex_str)

        return latex_str.strip()

    def audit_math_density(self, text: str) -> Dict[str, Any]:
        """Đánh giá mật độ công thức toán học trong tài liệu."""
        inline_math = re.findall(r'(?<!\$)\$(?!\$)(.*?)(?<!\$)\$(?!\$)', text)
        display_math = re.findall(r'\$\$(.*?)\$\$', text, re.DOTALL)

        total_formulas = len(inline_math) + len(display_math)
        complexity_rating = "CƠ BẢN"
        if total_formulas > 15 or any(
            r'\int' in f or r'\sum' in f or r'\matrix' in f for f in inline_math + display_math
        ):
            complexity_rating = "CAO CẤP (Vi tích phân & Đại số học thuật)"
        elif total_formulas > 5:
            complexity_rating = "TRUNG BÌNH"

        return {
            "total_formulas": total_formulas,
            "inline_count": len(inline_math),
            "display_count": len(display_math),
            "complexity_level": complexity_rating,
            "typst_pdf_ready": _HAS_TYPST,
            "mcp_typst_engine_ready": _HAS_TYPST,
        }


mcp_math_bridge = MCPLatexMathBridge()
