"""Static check: does each human step function use ctx.answers (the resume rule)? Prints file:line of those that don't.
usage: python scripts/check_resume_rule.py [repo_root]"""
import ast
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
bad = 0
for f in sorted(root.glob("tools/*/*/tool.py")):
    tree = ast.parse(f.read_text())
    funcs = {n.name: n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.Lambda)) and hasattr(n, "name")}
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "Step" and len(n.args) >= 4:
            kind, fn = n.args[2], n.args[3]
            if isinstance(kind, ast.Constant) and kind.value == "human":
                tgt = funcs.get(getattr(fn, "id", None) or getattr(fn, "attr", None))
                body = ast.dump(tgt) if tgt else ""
                if "answers" not in body:
                    bad += 1
                    print(f"{f}:{n.lineno}: human step {ast.unparse(n.args[0])} does not read ctx.answers (resume rule)")
print(f"{bad} human step(s) not following the resume rule")
