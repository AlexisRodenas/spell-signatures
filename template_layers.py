import json
import math
import ast
from matplotlib.patches import Arc, Circle

# ================= SAFE EVAL =================

def safe_eval(expr, env):
    if expr is None:
        return None
    if isinstance(expr, (int, float, bool)):
        return expr

    node = ast.parse(str(expr), mode="eval")

    allowed = (
        ast.Expression, ast.BinOp, ast.UnaryOp, ast.Num, ast.Constant,
        ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow,
        ast.USub, ast.UAdd, ast.Load, ast.Name, ast.Attribute
    )

    def check(n):
        if not isinstance(n, allowed):
            raise ValueError("Expression interdite")
        for c in ast.iter_child_nodes(n):
            check(c)

    check(node)

    safe_globals = {"__builtins__": {}, "math": math}
    safe_globals.update(env)
    return eval(compile(node, "<expr>", "eval"), safe_globals, {})

# ================= TEMPLATE =================

def load_template(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

# ================= RENDER =================

def render_template(ax, spell, template, selection=None):

    selection = selection or {"layer": None, "block": None}

    cx, cy = 0, 0

    for layer in template.get("layers", []):
        if not layer.get("enabled", True):
            continue

        layer_id = layer["id"]
        attr = layer.get("bind_attr")
        value = spell.get(attr, "")

        values = spell.get("_attr_values", {}).get(attr, [value])
        idx = values.index(value) if value in values else 0

        env = {"idx": idx, "cx": cx, "cy": cy, "math": math}

        for block in layer.get("blocks", []):
            block_id = block["id"]

            color = block["style"].get("color", "black")
            lw = block["style"].get("linewidth", 2)

            if selection.get("layer") == layer_id:
                color = "dodgerblue"
                lw = max(lw, 2)

            if selection.get("block") == block_id:
                color = "red"
                lw = max(lw, 3)

            if block["type"] == "arc":
                r = safe_eval(block["geometry"]["r"], env)
                t1 = safe_eval(block["geometry"]["theta1"], env)
                t2 = safe_eval(block["geometry"]["theta2"], env)

                arc = Arc((cx, cy), r*2, r*2,
                          theta1=math.degrees(t1),
                          theta2=math.degrees(t2),
                          color=color,
                          linewidth=lw,
                          zorder=30)
                ax.add_patch(arc)

            elif block["type"] == "circle":
                r = safe_eval(block["geometry"]["radius"], env)
                c = Circle((cx, cy), r,
                           fill=False,
                           edgecolor=color,
                           linewidth=lw,
                           zorder=30)
                ax.add_patch(c)
