import ast
import operator
import re
import sys
import math as _math
from pathlib import Path

# ==========================================
# NOVIX INTERPRETER
# ==========================================

CURRENT_LINE = None
SOURCE_LINE_MAP = {}
CURRENT_SOURCE_LINES = []
IMPORTED_MODULES = {}
IMPORT_IN_PROGRESS = []
MODULE_SEARCH_PATHS = []

class Scope(dict):
    """Lexical scope: parent scopes are readable, assignments are local by default."""
    def __init__(self, parent=None):
        super().__init__()
        self.parent = parent
        self.global_names = set()
        self.nonlocal_names = set()

    def __contains__(self, key):
        return dict.__contains__(self, key) or (self.parent is not None and key in self.parent)

    def __getitem__(self, key):
        if dict.__contains__(self, key):
            return dict.__getitem__(self, key)
        if self.parent is not None:
            return self.parent[key]
        raise KeyError(key)

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default

    def __setitem__(self, key, value):
        if key in self.global_names:
            root = self
            while root.parent is not None:
                root = root.parent
            dict.__setitem__(root, key, value)
        elif key in self.nonlocal_names:
            target = self.find_nonlocal_scope(key)
            if target is None:
                raise SyntaxError(f"No enclosing function scope contains '{key}'")
            dict.__setitem__(target, key, value)
        else:
            dict.__setitem__(self, key, value)

    def find_nonlocal_scope(self, name):
        scope = self.parent
        while scope is not None and scope.parent is not None:
            if dict.__contains__(scope, name):
                return scope
            scope = scope.parent
        return None

    def declare_global(self, name):
        if name in self.nonlocal_names:
            raise SyntaxError(f"'{name}' cannot be both global and nonlocal")
        self.global_names.add(name)

    def declare_nonlocal(self, name):
        if name in self.global_names:
            raise SyntaxError(f"'{name}' cannot be both global and nonlocal")
        if self.find_nonlocal_scope(name) is None:
            raise SyntaxError(f"No enclosing function scope contains '{name}'")
        self.nonlocal_names.add(name)


VARIABLES = None


class FunctionDef:
    def __init__(self, name, parameters, body, closure):
        self.name = name
        self.parameters = parameters
        self.body = body
        self.closure = closure
        self.owner_class = None


class NovixClass:
    def __init__(self, name, fields, methods, constructor=None, parent=None,
                 field_visibility=None, static_properties=None, static_methods=None,
                 is_abstract=False, interfaces=None, abstract_methods=None,
                 method_overloads=None, static_overloads=None, parents=None):
        self.name = name
        self.fields = fields
        self.methods = methods
        self.constructor = constructor
        self.parent = parent
        self.parents = list(parents) if parents is not None else ([parent] if parent is not None else [])
        self.field_visibility = field_visibility or {}
        self.static_properties = static_properties or {}
        self.static_methods = static_methods or {}
        self.is_abstract = is_abstract
        self.interfaces = interfaces or []
        self.abstract_methods = abstract_methods or {}
        self.method_overloads = method_overloads or {}
        self.static_overloads = static_overloads or {}


class NovixInterface:
    def __init__(self, name, methods):
        self.name = name
        self.methods = methods


class NovixModule:
    """A NOVIX module namespace containing its own variables and functions."""
    def __init__(self, name, scope):
        self.name = name
        self.scope = scope


class NovixObject:
    def __init__(self, class_def):
        self.class_def = class_def
        self.properties = {}


class NovixSuper:
    """Proxy used by super() and super.method() inside class methods."""
    def __init__(self, obj, parent_class):
        self.obj = obj
        self.parent_class = parent_class



class ReturnSignal(Exception):
    def __init__(self, value=None):
        self.value = value


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


class NovixThrown(Exception):
    """A user-raised exception carrying a NOVIX value."""
    def __init__(self, value):
        self.value = value
        super().__init__(str(value))


# ==========================================
# DATA TYPES
# ==========================================

def convert_type(type_name, value):
    if type_name == "byte":
        result = int(value)
        if not -128 <= result <= 127:
            raise ValueError("byte range: -128 to 127")
        return result

    if type_name == "short":
        result = int(value)
        if not -32768 <= result <= 32767:
            raise ValueError("short range exceeded")
        return result

    if type_name == "int":
        result = int(value)
        if not -(2**31) <= result <= 2**31 - 1:
            raise ValueError("int range exceeded")
        return result

    if type_name == "long":
        result = int(value)
        if not -(2**63) <= result <= 2**63 - 1:
            raise ValueError("long range exceeded")
        return result

    if type_name in ("float", "double"):
        return float(value)

    if type_name == "char":
        result = str(value)
        if len(result) != 1:
            raise ValueError("char must contain one character")
        return result

    if type_name == "str":
        return str(value)

    if type_name == "bool":
        if isinstance(value, bool):
            return value
        value = str(value).strip().lower()
        if value in ("true", "1"):
            return True
        if value in ("false", "0"):
            return False
        raise ValueError("Boolean accepts true, false, 1 or 0")

    raise ValueError(f"Unknown data type: {type_name}")


# ==========================================
# OPERATORS
# ==========================================

BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

COMPARE_OPERATORS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}


def integer_division(left, right):
    if right == 0:
        raise ZeroDivisionError("Division by zero")
    result = abs(left) // abs(right)
    if (left < 0) != (right < 0):
        result = -result
    return result


# ==========================================
# EXPRESSION EVALUATOR
# ==========================================

def convert_novix_fstring(expression, start):
    """Convert f 'text `expression`' into a Python f-string."""
    quote_index = start + 1
    while quote_index < len(expression) and expression[quote_index].isspace():
        quote_index += 1

    quote = expression[quote_index]
    content_start = quote_index + 1
    i = content_start
    escaped = False

    while i < len(expression):
        char = expression[i]
        if escaped:
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == quote:
            break
        i += 1

    if i >= len(expression):
        raise SyntaxError("Unclosed NOVIX f-string")

    content = expression[content_start:i]
    pieces = []
    literal = []
    j = 0

    def flush_literal():
        if literal:
            pieces.append("".join(literal).replace("{", "{{").replace("}", "}}"))
            literal.clear()

    while j < len(content):
        if content[j] == "`":
            closing = content.find("`", j + 1)
            if closing == -1:
                raise SyntaxError("Missing closing backtick in f-string")
            embedded = content[j + 1:closing].strip()
            if not embedded:
                raise SyntaxError("Empty backtick expression in f-string")
            flush_literal()
            pieces.append("{" + embedded + "}")
            j = closing + 1
        else:
            literal.append(content[j])
            j += 1

    flush_literal()
    return "f" + quote + "".join(pieces) + quote, i + 1


def normalize_expression(expression):
    """Translate NOVIX operators and backtick-interpolated f-strings."""
    result = []
    i = 0
    quote = None
    escaped = False

    while i < len(expression):
        char = expression[i]

        # Recognize f'...' and f "..." (with optional whitespace).
        if char in ("f", "F") and (i == 0 or not (expression[i - 1].isalnum() or expression[i - 1] == "_")):
            after = i + 1
            while after < len(expression) and expression[after].isspace():
                after += 1
            if after < len(expression) and expression[after] in ("'", '"'):
                converted, i = convert_novix_fstring(expression, i)
                result.append(converted)
                continue

        # Copy ordinary string contents exactly as written.
        if quote is not None:
            result.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            i += 1
            continue

        # Enter an ordinary quoted string.
        if char in ("'", '"'):
            quote = char
            result.append(char)
            i += 1
            continue

        # NOVIX object construction: new ClassName(args) -> ClassName(args).
        # Keep the legacy ClassName(args) syntax working as well.
        if expression.startswith("new", i):
            before_ok = i == 0 or not (expression[i - 1].isalnum() or expression[i - 1] == "_")
            after_new = i + 3
            if before_ok and after_new < len(expression) and expression[after_new].isspace():
                class_start = after_new
                while class_start < len(expression) and expression[class_start].isspace():
                    class_start += 1
                class_match = re.match(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*", expression[class_start:])
                if class_match:
                    call_start = class_start + class_match.end()
                    while call_start < len(expression) and expression[call_start].isspace():
                        call_start += 1
                    if call_start < len(expression) and expression[call_start] == "(":
                        i = class_start
                        continue

        # NOVIX input syntax: in(type("prompt")) -> novix_in(...)
        if expression.startswith("in", i):
            before_ok = i == 0 or not (expression[i - 1].isalnum() or expression[i - 1] == "_")
            after = i + 2
            while after < len(expression) and expression[after].isspace():
                after += 1
            if before_ok and after < len(expression) and expression[after] == "(":
                result.append("novix_in")
                i += 2
                continue

        if expression.startswith("&&", i):
            result.append(" and ")
            i += 2
            continue

        if expression.startswith("||", i):
            result.append(" or ")
            i += 2
            continue

        # Do not alter !=; only standalone ! means logical NOT.
        if char == "!" and not expression.startswith("!=", i):
            result.append(" not ")
            i += 1
            continue

        result.append(char)
        i += 1

    return "".join(result)


def split_top_level(text, delimiter=","):
    parts, start, depth = [], 0, 0
    quote, escaped = None, False
    for index, char in enumerate(text):
        if quote is not None:
            if escaped:
                escaped = False
            elif char == "\\\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == delimiter and depth == 0:
            parts.append(text[start:index].strip())
            start = index + 1
    final = text[start:].strip()
    if final or text.strip():
        parts.append(final)
    return parts


def call_novix_function(function, positional, keyword_values, initial_bindings=None):
    parameter_names = [name for name, _ in function.parameters]
    if len(positional) > len(parameter_names):
        raise TypeError(f"{function.name}() takes {len(parameter_names)} parameters but {len(positional)} were given")
    local_scope = Scope(parent=function.closure)
    assigned = set()
    if initial_bindings:
        for binding_name, binding_value in initial_bindings.items():
            local_scope[binding_name] = binding_value

    # Make super available only when this function belongs to a class and
    # an instance was supplied as `this`.
    current_object = local_scope.get("this")
    if function.owner_class is not None and isinstance(current_object, NovixObject):
        local_scope["__owner_class__"] = function.owner_class
        parent_class = function.owner_class.parent
        if parent_class is not None:
            local_scope["super"] = NovixSuper(current_object, parent_class)
    for index, value in enumerate(positional):
        name, _ = function.parameters[index]
        local_scope[name] = value
        assigned.add(name)
    for name, value in keyword_values.items():
        if name not in parameter_names:
            raise TypeError(f"{function.name}() got an unexpected argument '{name}'")
        if name in assigned:
            raise TypeError(f"{function.name}() got multiple values for '{name}'")
        local_scope[name] = value
        assigned.add(name)
    global VARIABLES
    previous_scope = VARIABLES
    VARIABLES = local_scope
    try:
        # Evaluate defaults inside the new call scope so later defaults can
        # reference parameters that were already supplied or defaulted.
        for name, default_expression in function.parameters:
            if name not in assigned:
                if default_expression is None:
                    raise TypeError(f"{function.name}() missing required argument: '{name}'")
                local_scope[name] = calculate(default_expression)

        try:
            execute_block(function.body)
        except ReturnSignal as signal:
            return signal.value
        return None
    finally:
        VARIABLES = previous_scope


def calculate(expression):
    expression = normalize_expression(expression.strip())

    try:
        node = ast.parse(expression, mode="eval").body
        return evaluate_node(node)
    except Exception as error:
        raise RuntimeError(f"Invalid expression: {expression}\n{error}") from error


def current_class_context():
    """Return the class whose method is currently executing, if any."""
    if VARIABLES is None:
        return None
    return VARIABLES.get("__owner_class__")


def is_same_or_subclass(active_class, owner_class):
    current = active_class
    while current is not None:
        if current is owner_class:
            return True
        current = current.parent
    return False


def check_member_access(owner_class, member_name, visibility="public", kind="property"):
    active_class = current_class_context()

    if visibility == "private":
        allowed = active_class is owner_class
    elif visibility == "protected":
        allowed = is_same_or_subclass(active_class, owner_class)
    else:
        allowed = True

    if not allowed:
        raise AttributeError(
            f"Cannot access {visibility} {kind} '{member_name}' of class '{owner_class.name}'"
        )


def select_overload(overloads, positional, keyword_values, name):
    """Choose the best overload by supplied arguments and parameter names."""
    candidates = []
    supplied_count = len(positional) + len(keyword_values)

    for function in overloads:
        names = [parameter for parameter, _ in function.parameters]
        required = sum(default is None for _, default in function.parameters)
        total = len(names)

        if not (required <= supplied_count <= total):
            continue
        if not all(key in names for key in keyword_values):
            continue
        if any(names[index] in keyword_values for index in range(len(positional))):
            continue

        candidates.append((function, total))

    if not candidates:
        counts = sorted({len(fn.parameters) for fn in overloads})
        raise TypeError(
            f"No matching overload for '{name}' with {supplied_count} argument(s); "
            f"available parameter counts: {counts}"
        )

    # Prefer an exact-arity overload; otherwise prefer the narrowest compatible
    # signature (fewest total parameters), which minimizes default-argument ambiguity.
    best_size = min(total for _, total in candidates)
    best = [function for function, total in candidates if total == best_size]
    if len(best) == 1:
        return best[0]
    raise TypeError(f"Ambiguous overload for '{name}'")


def evaluate_node(node):
    if isinstance(node, ast.Constant):
        return node.value

    # NOVIX f-strings are normalized into Python JoinedStr / FormattedValue AST nodes.
    if isinstance(node, ast.JoinedStr):
        return "".join(str(evaluate_node(part)) for part in node.values)

    if isinstance(node, ast.FormattedValue):
        value = evaluate_node(node.value)
        if node.conversion == 114:
            value = repr(value)
        elif node.conversion == 115:
            value = str(value)
        elif node.conversion == 97:
            value = ascii(value)
        format_spec = evaluate_node(node.format_spec) if node.format_spec else ""
        return format(value, format_spec)

    if isinstance(node, ast.Name):
        if node.id == "true":
            return True
        if node.id == "false":
            return False
        if node.id == "null":
            return None
        if node.id in VARIABLES:
            return VARIABLES[node.id]
        current_object = VARIABLES.get("this") if VARIABLES is not None else None
        if isinstance(current_object, NovixObject) and node.id in current_object.properties:
            return current_object.properties[node.id]
        raise NameError(f"Variable '{node.id}' not defined")

    if isinstance(node, ast.List):
        return [evaluate_node(element) for element in node.elts]

    if isinstance(node, ast.Subscript):
        value = evaluate_node(node.value)
        index = evaluate_node(node.slice)
        if not isinstance(value, (list, str)):
            raise TypeError("Indexing requires an array or string")
        if type(index) is not int:
            raise TypeError("Index must be an integer")
        if index < 0 or index >= len(value):
            raise IndexError("Index out of range")
        return value[index]

    if isinstance(node, ast.Attribute):
        value = evaluate_node(node.value)
        if isinstance(value, NovixModule):
            if node.attr in value.scope:
                return value.scope[node.attr]
            raise AttributeError(f"Module '{value.name}' has no member '{node.attr}'")
        if isinstance(value, NovixObject):
            if node.attr in value.properties:
                visibility = value.class_def.field_visibility.get(node.attr, "public")
                if visibility in ("private", "protected"):
                    owner = value.class_def.field_owners.get(node.attr, value.class_def)
                    check_member_access(owner, node.attr, visibility, "property")
                return value.properties[node.attr]
            raise AttributeError(f"Object '{value.class_def.name}' has no property '{node.attr}'")
        if isinstance(value, NovixClass):
            if node.attr in value.static_properties:
                return value.static_properties[node.attr]
            if node.attr in value.static_methods:
                return value.static_methods[node.attr]
            raise AttributeError(f"Class '{value.name}' has no static member '{node.attr}'")
        if isinstance(value, NovixSuper):
            if node.attr in value.parent_class.methods:
                return value.parent_class.methods[node.attr]
            raise AttributeError(
                f"Parent class '{value.parent_class.name}' has no method '{node.attr}'"
            )
        if isinstance(value, list) and node.attr == "length":
            return len(value)
        if isinstance(value, list):
            raise AttributeError(f"Unknown array property: {node.attr}")
        if isinstance(value, str):
            raise AttributeError(f"Unknown string property: {node.attr}")
        raise TypeError("Property access requires an object, array or string")

    if isinstance(node, ast.BinOp):
        left = evaluate_node(node.left)
        right = evaluate_node(node.right)
        if isinstance(node.op, ast.Div):
            if type(left) is int and type(right) is int:
                return integer_division(left, right)
            if right == 0:
                raise ZeroDivisionError("Division by zero")
            return left / right
        op_type = type(node.op)
        if op_type in BINARY_OPERATORS:
            return BINARY_OPERATORS[op_type](left, right)

    if isinstance(node, ast.UnaryOp):
        value = evaluate_node(node.operand)
        if isinstance(node.op, ast.USub):
            return -value
        if isinstance(node.op, ast.UAdd):
            return +value
        if isinstance(node.op, ast.Not):
            return not value

    if isinstance(node, ast.Compare):
        left = evaluate_node(node.left)
        for op, comparator in zip(node.ops, node.comparators):
            right = evaluate_node(comparator)
            op_type = type(op)
            if op_type not in COMPARE_OPERATORS:
                raise ValueError("Unsupported comparison")
            if not COMPARE_OPERATORS[op_type](left, right):
                return False
            left = right
        return True

    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            return all(evaluate_node(value) for value in node.values)
        if isinstance(node.op, ast.Or):
            return any(evaluate_node(value) for value in node.values)

    if isinstance(node, ast.Call):
        # ARRAY METHODS: arr.push(), arr.pop(), etc.
        if isinstance(node.func, ast.Attribute):
            value = evaluate_node(node.func.value)
            method = node.func.attr

            if isinstance(value, NovixClass):
                if method not in value.static_methods:
                    raise AttributeError(
                        f"Class '{value.name}' has no static method '{method}'"
                    )
                positional = [evaluate_node(arg) for arg in node.args]
                keyword_values = {
                    keyword.arg: evaluate_node(keyword.value)
                    for keyword in node.keywords
                    if keyword.arg is not None
                }
                if len(keyword_values) != len(node.keywords):
                    raise TypeError("NOVIX static method arguments must use named parameters")
                overloads = value.static_overloads.get(method, [value.static_methods[method]])
                target_method = select_overload(overloads, positional, keyword_values, method)
                return call_novix_function(target_method, positional, keyword_values)

            if isinstance(value, NovixSuper):
                if method not in value.parent_class.methods:
                    raise AttributeError(
                        f"Parent class '{value.parent_class.name}' has no method '{method}'"
                    )
                positional = [evaluate_node(arg) for arg in node.args]
                keyword_values = {
                    keyword.arg: evaluate_node(keyword.value)
                    for keyword in node.keywords
                    if keyword.arg is not None
                }
                if len(keyword_values) != len(node.keywords):
                    raise TypeError("NOVIX super method arguments must use named parameters")
                overloads = value.parent_class.method_overloads.get(
                    method, [value.parent_class.methods[method]]
                )
                target_method = select_overload(overloads, positional, keyword_values, method)
                method_visibility = getattr(target_method, "visibility", "public")
                if method_visibility in ("private", "protected"):
                    check_member_access(
                        target_method.owner_class, method, method_visibility, "method"
                    )
                return call_novix_function(
                    target_method, positional, keyword_values, {"this": value.obj}
                )

            if isinstance(value, NovixModule):
                if method not in value.scope:
                    raise AttributeError(f"Module '{value.name}' has no member '{method}'")
                target = value.scope[method]
                positional = [evaluate_node(arg) for arg in node.args]
                keyword_values = {
                    keyword.arg: evaluate_node(keyword.value)
                    for keyword in node.keywords
                    if keyword.arg is not None
                }
                if len(keyword_values) != len(node.keywords):
                    raise TypeError("Module function arguments must use named parameters")
                if isinstance(target, FunctionDef):
                    return call_novix_function(target, positional, keyword_values)
                if isinstance(target, NovixClass):
                    class_def = target
                    if class_def.is_abstract:
                        raise TypeError(f"Cannot instantiate abstract class '{class_def.name}'")
                    if class_def.abstract_methods:
                        missing = ", ".join(sorted(class_def.abstract_methods))
                        raise TypeError(f"Class '{class_def.name}' has unimplemented abstract method(s): {missing}")
                    if len(keyword_values) != len(node.keywords):
                        raise TypeError("NOVIX constructor arguments must use named parameters")
                    obj = NovixObject(class_def)
                    for property_name, default_expression in class_def.fields.items():
                        obj.properties[property_name] = calculate(default_expression)
                    if class_def.constructor is not None:
                        call_novix_function(class_def.constructor, positional, keyword_values, {"this": obj})
                    elif positional or keyword_values:
                        raise TypeError(f"{class_def.name}() does not take arguments")
                    return obj
                if callable(target):
                    return target(*positional, **keyword_values)
                raise TypeError(f"Module member '{method}' is not callable")

            if isinstance(value, NovixObject):
                if method not in value.class_def.methods:
                    raise AttributeError(f"Class '{value.class_def.name}' has no method '{method}'")
                positional = [evaluate_node(arg) for arg in node.args]
                keyword_values = {
                    keyword.arg: evaluate_node(keyword.value)
                    for keyword in node.keywords
                    if keyword.arg is not None
                }
                if len(keyword_values) != len(node.keywords):
                    raise TypeError("NOVIX method arguments must use named parameters")
                overloads = value.class_def.method_overloads.get(
                    method, [value.class_def.methods[method]]
                )
                target_method = select_overload(overloads, positional, keyword_values, method)
                method_visibility = getattr(target_method, "visibility", "public")
                if method_visibility in ("private", "protected"):
                    check_member_access(
                        target_method.owner_class, method, method_visibility, "method"
                    )
                return call_novix_function(
                    target_method, positional, keyword_values, {"this": value}
                )

            if node.keywords:
                raise ValueError("Methods do not accept named arguments")

            # STRING METHODS
            if isinstance(value, str):
                args = [evaluate_node(arg) for arg in node.args]

                if method == "length":
                    if args:
                        raise ValueError("length() does not accept arguments")
                    return len(value)

                if method == "uppercase":
                    if args:
                        raise ValueError("uppercase() does not accept arguments")
                    return value.upper()

                if method == "lowercase":
                    if args:
                        raise ValueError("lowercase() does not accept arguments")
                    return value.lower()

                if method == "trim":
                    if args:
                        raise ValueError("trim() does not accept arguments")
                    return value.strip()

                if method == "split":
                    if len(args) > 1:
                        raise ValueError("split() accepts zero or one argument")
                    if not args:
                        return value.split()
                    if not isinstance(args[0], str):
                        raise TypeError("split() separator must be a string")
                    return value.split(args[0])

                if method == "replace":
                    if len(args) != 2:
                        raise ValueError("replace() requires old and new strings")
                    if not all(isinstance(arg, str) for arg in args):
                        raise TypeError("replace() arguments must be strings")
                    return value.replace(args[0], args[1])

                if method == "substring":
                    if len(args) not in (1, 2):
                        raise ValueError("substring() requires start and optional end")
                    if any(type(arg) is not int for arg in args):
                        raise TypeError("substring() indices must be integers")
                    start = args[0]
                    end = args[1] if len(args) == 2 else len(value)
                    if start < 0 or end < start or end > len(value):
                        raise IndexError("substring() indices out of range")
                    return value[start:end]

                if method == "contains":
                    if len(args) != 1 or not isinstance(args[0], str):
                        raise TypeError("contains() requires one string argument")
                    return args[0] in value

                if method == "startsWith":
                    if len(args) != 1 or not isinstance(args[0], str):
                        raise TypeError("startsWith() requires one string argument")
                    return value.startswith(args[0])

                if method == "endsWith":
                    if len(args) != 1 or not isinstance(args[0], str):
                        raise TypeError("endsWith() requires one string argument")
                    return value.endswith(args[0])

                if method == "indexOf":
                    if len(args) != 1 or not isinstance(args[0], str):
                        raise TypeError("indexOf() requires one string argument")
                    return value.find(args[0])

                if method == "charAt":
                    if len(args) != 1 or type(args[0]) is not int:
                        raise TypeError("charAt() requires one integer index")
                    if args[0] < 0 or args[0] >= len(value):
                        raise IndexError("charAt() index out of range")
                    return value[args[0]]

                if method == "join":
                    if len(args) != 1 or not isinstance(args[0], list):
                        raise TypeError("join() requires one array of strings")
                    if any(not isinstance(item, str) for item in args[0]):
                        raise TypeError("join() array elements must all be strings")
                    return value.join(args[0])

                if method == "repeat":
                    if len(args) != 1 or type(args[0]) is not int:
                        raise TypeError("repeat() requires one integer count")
                    if args[0] < 0:
                        raise ValueError("repeat() count cannot be negative")
                    return value * args[0]

                if method == "isEmpty":
                    if args:
                        raise ValueError("isEmpty() does not accept arguments")
                    return len(value) == 0

                if method == "toInt":
                    if args:
                        raise ValueError("toInt() does not accept arguments")
                    return int(value.strip())

                if method == "toDouble":
                    if args:
                        raise ValueError("toDouble() does not accept arguments")
                    return float(value.strip())

                if method == "reverse":
                    if args:
                        raise ValueError("reverse() does not accept arguments")
                    return value[::-1]

                if method == "count":
                    if len(args) != 1 or not isinstance(args[0], str):
                        raise TypeError("count() requires one string argument")
                    return value.count(args[0])

                if method == "lastIndexOf":
                    if len(args) != 1 or not isinstance(args[0], str):
                        raise TypeError("lastIndexOf() requires one string argument")
                    return value.rfind(args[0])

                if method == "capitalize":
                    if args:
                        raise ValueError("capitalize() does not accept arguments")
                    return value.capitalize()

                if method == "trimStart":
                    if args:
                        raise ValueError("trimStart() does not accept arguments")
                    return value.lstrip()

                if method == "trimEnd":
                    if args:
                        raise ValueError("trimEnd() does not accept arguments")
                    return value.rstrip()

                if method == "isDigit":
                    if args:
                        raise ValueError("isDigit() does not accept arguments")
                    return value.isdigit()

                if method == "isAlpha":
                    if args:
                        raise ValueError("isAlpha() does not accept arguments")
                    return value.isalpha()

                if method == "isNumeric":
                    if args:
                        raise ValueError("isNumeric() does not accept arguments")
                    return value.isnumeric()

                if method in ("padStart", "padEnd"):
                    if len(args) not in (1, 2):
                        raise ValueError(f"{method}() requires a target length and optional fill character")
                    target_length = args[0]
                    fill = args[1] if len(args) == 2 else " "
                    if type(target_length) is not int:
                        raise TypeError(f"{method}() target length must be an integer")
                    if not isinstance(fill, str) or len(fill) != 1:
                        raise TypeError(f"{method}() fill must be exactly one character")
                    if target_length < 0:
                        raise ValueError(f"{method}() target length cannot be negative")
                    if method == "padStart":
                        return value.rjust(target_length, fill)
                    return value.ljust(target_length, fill)

                raise AttributeError(f"Unknown string method: {method}")

            if not isinstance(value, list):
                raise TypeError("Methods can only be used on arrays or strings")

            array = value

            # MAP / FILTER use the reserved variable `item` for each element.
            # Examples: arr.map(item * 2), arr.filter(item > 10)
            if method in ("map", "filter"):
                if len(node.args) != 1:
                    raise ValueError(f"{method}() requires exactly one expression")

                result = []
                had_item = "item" in VARIABLES
                previous_item = VARIABLES.get("item")
                try:
                    for element in array:
                        VARIABLES["item"] = element
                        value = evaluate_node(node.args[0])
                        if method == "map":
                            result.append(value)
                        elif value:
                            result.append(element)
                finally:
                    if had_item:
                        VARIABLES["item"] = previous_item
                    else:
                        VARIABLES.pop("item", None)
                return result

            args = [evaluate_node(arg) for arg in node.args]

            if method == "push":
                if len(args) != 1:
                    raise ValueError("push() requires exactly one argument")
                array.append(args[0])
                return len(array)

            if method == "pop":
                if len(args) != 0:
                    raise ValueError("pop() does not accept arguments")
                if not array:
                    raise IndexError("Cannot pop from an empty array")
                return array.pop()

            if method == "insert":
                if len(args) != 2:
                    raise ValueError("insert() requires index and value")
                index, value = args
                if type(index) is not int:
                    raise TypeError("insert() index must be an integer")
                if index < 0 or index > len(array):
                    raise IndexError("insert() index out of range")
                array.insert(index, value)
                return None

            if method == "remove":
                if len(args) != 1:
                    raise ValueError("remove() requires an index")
                index = args[0]
                if type(index) is not int:
                    raise TypeError("remove() index must be an integer")
                if index < 0 or index >= len(array):
                    raise IndexError("remove() index out of range")
                return array.pop(index)

            if method == "clear":
                if len(args) != 0:
                    raise ValueError("clear() does not accept arguments")
                array.clear()
                return None

            if method == "contains":
                if len(args) != 1:
                    raise ValueError("contains() requires exactly one argument")
                return args[0] in array

            # SORT: sort the array in ascending order (in place).
            if method == "sort":
                if len(args) != 0:
                    raise ValueError("sort() does not accept arguments")
                array.sort()
                return None

            # REVERSE: reverse the array in place.
            if method == "reverse":
                if len(args) != 0:
                    raise ValueError("reverse() does not accept arguments")
                array.reverse()
                return None

            # MAX / MIN: return the largest / smallest element.
            if method == "max":
                if len(args) != 0:
                    raise ValueError("max() does not accept arguments")
                if not array:
                    raise ValueError("max() requires a non-empty array")
                return max(array)

            if method == "min":
                if len(args) != 0:
                    raise ValueError("min() does not accept arguments")
                if not array:
                    raise ValueError("min() requires a non-empty array")
                return min(array)

            # SUM / AVERAGE: numeric arrays only.
            if method == "sum":
                if len(args) != 0:
                    raise ValueError("sum() does not accept arguments")
                if any(type(value) not in (int, float) for value in array):
                    raise TypeError("sum() requires an array of numbers")
                return sum(array)

            if method == "average":
                if len(args) != 0:
                    raise ValueError("average() does not accept arguments")
                if not array:
                    raise ValueError("average() requires a non-empty array")
                if any(type(value) not in (int, float) for value in array):
                    raise TypeError("average() requires an array of numbers")
                return sum(array) / len(array)

            # COUNT: number of occurrences of a value.
            if method == "count":
                if len(args) != 1:
                    raise ValueError("count() requires exactly one argument")
                return array.count(args[0])

            # UNIQUE: return a new array, preserving first-occurrence order.
            if method == "unique":
                if len(args) != 0:
                    raise ValueError("unique() does not accept arguments")
                result = []
                for value in array:
                    if value not in result:
                        result.append(value)
                return result

            # COPY: return a new array (shallow copy).
            if method == "copy":
                if len(args) != 0:
                    raise ValueError("copy() does not accept arguments")
                return array.copy()

            # SLICE: end index is exclusive, like Python.
            if method == "slice":
                if len(args) != 2:
                    raise ValueError("slice() requires start and end indices")
                start, end = args
                if type(start) is not int or type(end) is not int:
                    raise TypeError("slice() indices must be integers")
                if start < 0 or end < start or end > len(array):
                    raise IndexError("slice() indices out of range")
                return array[start:end]

            # FIND: return the first matching index, or -1 if not found.
            if method == "find":
                if len(args) != 1:
                    raise ValueError("find() requires exactly one value")
                try:
                    return array.index(args[0])
                except ValueError:
                    return -1

            # BINARY SEARCH: array must already be sorted in ascending order.
            if method == "binarySearch":
                if len(args) != 1:
                    raise ValueError("binarySearch() requires exactly one value")
                target = args[0]
                low = 0
                high = len(array) - 1
                while low <= high:
                    mid = (low + high) // 2
                    if array[mid] == target:
                        return mid
                    if array[mid] < target:
                        low = mid + 1
                    else:
                        high = mid - 1
                return -1

            raise AttributeError(f"Unknown array method: {method}")

        if not isinstance(node.func, ast.Name):
            raise ValueError("Invalid function")

        name = node.func.id

        if name == "super":
            super_proxy = VARIABLES.get("super")
            if not isinstance(super_proxy, NovixSuper):
                raise RuntimeError("super() can only be used inside a child class constructor or method")
            if super_proxy.parent_class.constructor is None:
                if node.args or node.keywords:
                    raise TypeError(
                        f"Parent class '{super_proxy.parent_class.name}' has no constructor"
                    )
                return None
            positional = [evaluate_node(arg) for arg in node.args]
            keyword_values = {
                keyword.arg: evaluate_node(keyword.value)
                for keyword in node.keywords
                if keyword.arg is not None
            }
            if len(keyword_values) != len(node.keywords):
                raise TypeError("NOVIX super() arguments must use named parameters")
            return call_novix_function(
                super_proxy.parent_class.constructor,
                positional,
                keyword_values,
                {"this": super_proxy.obj}
            )

        if name in VARIABLES and isinstance(VARIABLES[name], FunctionDef):
            function = VARIABLES[name]
            positional = [evaluate_node(arg) for arg in node.args]
            keyword_values = {
                keyword.arg: evaluate_node(keyword.value)
                for keyword in node.keywords
                if keyword.arg is not None
            }
            if len(keyword_values) != len(node.keywords):
                raise TypeError("NOVIX function arguments must use named parameters")
            return call_novix_function(function, positional, keyword_values)

        if name in VARIABLES and isinstance(VARIABLES[name], NovixInterface):
            raise TypeError(f"Cannot instantiate interface '{name}'")

        if name in VARIABLES and isinstance(VARIABLES[name], NovixClass):
            class_def = VARIABLES[name]
            if class_def.is_abstract:
                raise TypeError(f"Cannot instantiate abstract class '{class_def.name}'")
            if class_def.abstract_methods:
                missing = ", ".join(sorted(class_def.abstract_methods))
                raise TypeError(f"Class '{class_def.name}' has unimplemented abstract method(s): {missing}")
            positional = [evaluate_node(arg) for arg in node.args]
            keyword_values = {
                keyword.arg: evaluate_node(keyword.value)
                for keyword in node.keywords
                if keyword.arg is not None
            }
            if len(keyword_values) != len(node.keywords):
                raise TypeError("NOVIX constructor arguments must use named parameters")
            obj = NovixObject(class_def)
            for property_name, default_expression in class_def.fields.items():
                obj.properties[property_name] = calculate(default_expression)
            if class_def.constructor is not None:
                call_novix_function(
                    class_def.constructor,
                    positional,
                    keyword_values,
                    {"this": obj}
                )
            elif positional or keyword_values:
                raise TypeError(f"{class_def.name}() does not take arguments")
            return obj

        if name == "novix_in":
            if len(node.args) != 1 or not isinstance(node.args[0], ast.Call):
                raise ValueError('Use in(int("Enter value: "))')
            input_node = node.args[0]
            if not isinstance(input_node.func, ast.Name) or len(input_node.args) != 1:
                raise ValueError("Invalid input type or prompt")
            input_type = input_node.func.id
            prompt = evaluate_node(input_node.args[0])
            value = input(str(prompt))
            return convert_type(input_type, value)

        if name == "out":
            args = [evaluate_node(arg) for arg in node.args]
            def format_output(value):
                """Convert NOVIX values to printable text, including nested arrays."""
                if value is None:
                    return "null"
                if isinstance(value, list):
                    return "[" + ", ".join(format_output(item) for item in value) + "]"
                # join() requires strings; returning raw ints/floats breaks out(arr).
                return str(value)
            print(*(format_output(arg) for arg in args))
            return None

        if name in ("byte", "short", "int", "long", "float", "double", "char", "str", "bool"):
            if len(node.args) != 1:
                raise ValueError(f"{name}() requires one argument")
            return convert_type(name, evaluate_node(node.args[0]))

    raise ValueError("Unsupported expression")


# ==========================================
# BLOCK HANDLING
# ==========================================

def find_block_end(lines, start):
    depth = 0
    for i in range(start, len(lines)):
        depth += lines[i].count("{")
        depth -= lines[i].count("}")
        if depth == 0:
            return i
    raise SyntaxError("Missing closing brace }")


def get_block(lines, start):
    end = find_block_end(lines, start)
    return lines[start + 1:end], end


# ==========================================
# MODULE SYSTEM
# ==========================================

def _load_novix_module(module_name):
    if not re.fullmatch(r"[A-Za-z_]\w*", module_name):
        raise SyntaxError(f"Invalid module name: {module_name}")

    if module_name in IMPORTED_MODULES:
        return IMPORTED_MODULES[module_name]
    if module_name in IMPORT_IN_PROGRESS:
        chain = " -> ".join(IMPORT_IN_PROGRESS + [module_name])
        raise ImportError(f"Circular import detected: {chain}")

    if module_name == "math":
        scope = Scope()
        for name in ("sqrt", "pow", "floor", "ceil", "fabs", "factorial",
                     "sin", "cos", "tan", "log", "log10", "pi", "e"):
            scope[name] = getattr(_math, name)
        module = NovixModule("math", scope)
        IMPORTED_MODULES[module_name] = module
        return module

    parts = module_name.split(".")
    candidates = [Path(directory).joinpath(*parts).with_suffix(".nvx")
                  for directory in MODULE_SEARCH_PATHS]
    module_file = next((item for item in candidates if item.is_file()), None)
    if module_file is None:
        raise ImportError(
            f"Module '{module_name}' not found. Create '{module_name}.nvx' "
            "in the same folder as the main NOVIX program."
        )

    IMPORT_IN_PROGRESS.append(module_name)
    previous_scope = VARIABLES
    previous_line = CURRENT_LINE
    previous_source = CURRENT_SOURCE_LINES[:]
    previous_map = dict(SOURCE_LINE_MAP)
    try:
        module_scope = Scope()
        globals()["VARIABLES"] = module_scope
        source = module_file.read_text(encoding="utf-8")
        globals()["CURRENT_SOURCE_LINES"] = source.splitlines()
        module_lines = normalize_lines(source)
        first_line = next((line for line in module_lines if line), "")
        if first_line != "import novix.stdf":
            raise SyntaxError(
                f"Module '{module_name}' must start with: import novix.stdf"
            )
        execute_block(module_lines[1:])
        module = NovixModule(module_name, module_scope)
        IMPORTED_MODULES[module_name] = module
        return module
    finally:
        IMPORT_IN_PROGRESS.pop()
        globals()["VARIABLES"] = previous_scope
        globals()["CURRENT_LINE"] = previous_line
        globals()["CURRENT_SOURCE_LINES"] = previous_source
        globals()["SOURCE_LINE_MAP"] = previous_map


def import_novix_module(module_name):
    module = _load_novix_module(module_name)
    VARIABLES[module_name.split(".")[0]] = module
    return module


# ==========================================
# STATEMENT EXECUTION
# ==========================================

def execute_statement(line):
    line = line.strip().rstrip(";").strip()
    if not line:
        return

    import_match = re.fullmatch(r"import\s+([A-Za-z_]\w*(?:\.\w+)*)", line)
    if import_match:
        import_novix_module(import_match.group(1))
        return

    if line.startswith("throw "):
        expression = line[len("throw "):].strip()
        if not expression:
            raise SyntaxError("throw requires a value")
        raise NovixThrown(calculate(expression))

    if line == "break":
        raise BreakSignal()
    if line == "continue":
        raise ContinueSignal()

    if line == "return" or line.startswith("return "):
        expression = line[len("return"):].strip()
        raise ReturnSignal(calculate(expression) if expression else None)

    if line.startswith("global "):
        names = [name.strip() for name in line[len("global "):].split(",")]
        if not isinstance(VARIABLES, Scope) or VARIABLES.parent is None:
            raise SyntaxError("global can only be used inside a function")
        for name in names:
            if not re.fullmatch(r"[A-Za-z_]\w*", name):
                raise SyntaxError(f"Invalid global variable name: {name}")
            VARIABLES.declare_global(name)
        return

    if line.startswith("nonlocal "):
        names = [name.strip() for name in line[len("nonlocal "):].split(",")]
        if not isinstance(VARIABLES, Scope) or VARIABLES.parent is None:
            raise SyntaxError("nonlocal can only be used inside a nested function")
        for name in names:
            if not re.fullmatch(r"[A-Za-z_]\w*", name):
                raise SyntaxError(f"Invalid nonlocal variable name: {name}")
            VARIABLES.declare_nonlocal(name)
        return

    # Array element update: arr[index] = value
    match = re.fullmatch(r'([a-zA-Z_]\w*)\s*\[\s*(.+?)\s*\]\s*=\s*(.+)', line)
    if match:
        name, index_expression, value_expression = match.groups()
        if name not in VARIABLES:
            raise NameError(f"Array '{name}' not defined")
        array = VARIABLES[name]
        if not isinstance(array, list):
            raise TypeError(f"'{name}' is not an array")
        index = calculate(index_expression)
        value = calculate(value_expression)
        if type(index) is not int:
            raise TypeError("Array index must be an integer")
        if index < 0 or index >= len(array):
            raise IndexError("Array index out of range")
        array[index] = value
        return

    match = re.fullmatch(r'([a-zA-Z_]\w*)\s*(\+\+|--)', line)
    if match:
        name, operation_name = match.groups()
        if name not in VARIABLES:
            raise NameError(f"Variable '{name}' not defined")
        VARIABLES[name] += 1 if operation_name == "++" else -1
        return

    match = re.fullmatch(r'([a-zA-Z_]\w*)\s*(\+=|-=|\*=|/=|%=)\s*(.+)', line)
    if match:
        name, operation_name, expression = match.groups()
        if name not in VARIABLES:
            raise NameError(f"Variable '{name}' not defined")
        left = VARIABLES[name]
        right = calculate(expression)
        if operation_name == "+=":
            VARIABLES[name] = left + right
        elif operation_name == "-=":
            VARIABLES[name] = left - right
        elif operation_name == "*=":
            VARIABLES[name] = left * right
        elif operation_name == "/=":
            if type(left) is int and type(right) is int:
                VARIABLES[name] = integer_division(left, right)
            else:
                if right == 0:
                    raise ZeroDivisionError("Division by zero")
                VARIABLES[name] = left / right
        elif operation_name == "%=":
            VARIABLES[name] = left % right
        return

    # Compound update for object properties: object.property += value.
    match = re.fullmatch(r'([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*(\+=|-=|\*=|/=|%=)\s*(.+)', line)
    if match:
        object_name, property_name, operation_name, expression = match.groups()
        if object_name not in VARIABLES:
            raise NameError(f"Variable '{object_name}' not defined")
        obj = VARIABLES[object_name]
        if isinstance(obj, NovixClass):
            if property_name not in obj.static_properties:
                raise AttributeError(f"Class '{obj.name}' has no static property '{property_name}'")
            left = obj.static_properties[property_name]
            right = calculate(expression)
            if operation_name == "+=":
                result = left + right
            elif operation_name == "-=":
                result = left - right
            elif operation_name == "*=":
                result = left * right
            elif operation_name == "/=":
                result = integer_division(left, right) if type(left) is int and type(right) is int else left / right
            else:
                result = left % right
            obj.static_properties[property_name] = result
            return
        if not isinstance(obj, NovixObject):
            raise TypeError(f"'{object_name}' is not an object")
        if property_name not in obj.properties:
            raise AttributeError(f"Object '{obj.class_def.name}' has no property '{property_name}'")
        visibility = obj.class_def.field_visibility.get(property_name, "public")
        if visibility in ("private", "protected"):
            owner = obj.class_def.field_owners.get(property_name, obj.class_def)
            check_member_access(owner, property_name, visibility, "property")
        left = obj.properties[property_name]
        right = calculate(expression)
        if operation_name == "+=":
            result = left + right
        elif operation_name == "-=":
            result = left - right
        elif operation_name == "*=":
            result = left * right
        elif operation_name == "/=":
            result = integer_division(left, right) if type(left) is int and type(right) is int else left / right
        else:
            result = left % right
        obj.properties[property_name] = result
        return

    # Object property update: object.property = value (also supports this.property).
    match = re.fullmatch(r'([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*=\s*(.+)', line)
    if match:
        object_name, property_name, value_expression = match.groups()
        if object_name not in VARIABLES:
            raise NameError(f"Variable '{object_name}' not defined")
        obj = VARIABLES[object_name]
        if isinstance(obj, NovixClass):
            if property_name not in obj.static_properties:
                raise AttributeError(f"Class '{obj.name}' has no static property '{property_name}'")
            obj.static_properties[property_name] = calculate(value_expression)
            return
        if not isinstance(obj, NovixObject):
            raise TypeError(f"'{object_name}' is not an object")
        visibility = obj.class_def.field_visibility.get(property_name, "public")
        if visibility in ("private", "protected"):
            owner = obj.class_def.field_owners.get(property_name, obj.class_def)
            check_member_access(owner, property_name, visibility, "property")
        if property_name not in obj.properties:
            raise AttributeError(f"Object '{obj.class_def.name}' has no property '{property_name}'")
        obj.properties[property_name] = calculate(value_expression)
        return

    # Typed variable declaration: name : Type = expression
    typed_match = re.fullmatch(r"([A-Za-z_]\w*)\s*:\s*[A-Za-z_]\w*\s*=\s*(.+)", line)
    if typed_match:
        name, expression = typed_match.groups()
        VARIABLES[name] = calculate(expression)
        return

    match = re.fullmatch(r'([a-zA-Z_]\w*)\s*=\s*(.+)', line)
    if match:
        name, expression = match.groups()
        value = calculate(expression)
        current_object = VARIABLES.get("this") if VARIABLES is not None else None
        if isinstance(current_object, NovixObject) and name in current_object.properties and name not in VARIABLES:
            current_object.properties[name] = value
        else:
            VARIABLES[name] = value
        return

    calculate(line)


# ==========================================
# CONTROL FLOW
# ==========================================

def execute_block(lines):
    global VARIABLES, CURRENT_LINE
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line:
            CURRENT_LINE = SOURCE_LINE_MAP.get(line, CURRENT_LINE)
        if not line or line.startswith("//") or line == "}":
            i += 1
            continue

        # INTERFACE DECLARATION: interface Name { fn method(); }
        interface_match = re.fullmatch(r"interface\s+([A-Za-z_]\w*)\s*\{", line)
        if interface_match:
            interface_name = interface_match.group(1)
            interface_body, interface_end = get_block(lines, i)
            required_methods = {}
            for declaration in interface_body:
                declaration = declaration.strip().rstrip(";").strip()
                signature = re.fullmatch(r"fn\s+([A-Za-z_]\w*)\s*\((.*)\)", declaration)
                if not signature:
                    if declaration and declaration != "}":
                        raise SyntaxError(f"Invalid interface member: {declaration}")
                    continue
                method_name, parameter_text = signature.groups()
                params = []
                if parameter_text.strip():
                    for parameter in split_top_level(parameter_text):
                        parameter_name = parameter.split("=", 1)[0].strip()
                        if not re.fullmatch(r"[A-Za-z_]\w*", parameter_name):
                            raise SyntaxError(f"Invalid interface parameter: {parameter_name}")
                        params.append((parameter_name, None))
                if method_name in required_methods:
                    raise SyntaxError(f"Duplicate interface method: {method_name}")
                required_methods[method_name] = params
            VARIABLES[interface_name] = NovixInterface(interface_name, required_methods)
            i = interface_end + 1
            continue

        # CLASS DECLARATION: optional abstract, inheritance and interfaces.
        class_match = re.fullmatch(
            r"(?:(abstract)\s+)?class\s+([A-Za-z_]\w*)(?:\s+inherits\s+([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*))?(?:\s+implements\s+([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*))?\s*\{",
            line
        )
        if class_match:
            abstract_keyword, class_name, parent_text, interface_text = class_match.groups()
            is_abstract_class = bool(abstract_keyword)
            parent_classes = []
            if parent_text:
                for parent_name in [part.strip() for part in parent_text.split(",")]:
                    if parent_name not in VARIABLES:
                        raise NameError(f"Parent class '{parent_name}' is not defined")
                    parent_class_item = VARIABLES[parent_name]
                    if not isinstance(parent_class_item, NovixClass):
                        raise TypeError(f"'{parent_name}' is not a class")
                    pending = [parent_class_item]
                    seen_ancestors = set()
                    while pending:
                        ancestor = pending.pop()
                        if id(ancestor) in seen_ancestors:
                            continue
                        seen_ancestors.add(id(ancestor))
                        if ancestor.name == class_name:
                            raise SyntaxError(f"Circular inheritance involving '{class_name}'")
                        pending.extend(getattr(ancestor, "parents", [ancestor.parent] if ancestor.parent else []))
                    if parent_class_item not in parent_classes:
                        parent_classes.append(parent_class_item)
            parent_class = parent_classes[0] if parent_classes else None

            implemented_interfaces = []
            for inherited_parent in parent_classes:
                for inherited_interface in inherited_parent.interfaces:
                    if inherited_interface not in implemented_interfaces:
                        implemented_interfaces.append(inherited_interface)
            if interface_text:
                for interface_name in [part.strip() for part in interface_text.split(",")]:
                    if interface_name not in VARIABLES or not isinstance(VARIABLES[interface_name], NovixInterface):
                        raise NameError(f"Interface '{interface_name}' is not defined")
                    interface_def = VARIABLES[interface_name]
                    if interface_def not in implemented_interfaces:
                        implemented_interfaces.append(interface_def)
            class_body, class_end = get_block(lines, i)
            # Copy inherited members first. Child declarations can override them.
            # Left-to-right parent precedence: first parent wins conflicts.
            fields, methods, field_visibility, field_owners = {}, {}, {}, {}
            static_properties, static_methods = {}, {}
            method_overloads, static_overloads, abstract_methods = {}, {}, {}
            for inherited_parent in reversed(parent_classes):
                fields.update(inherited_parent.fields)
                methods.update(inherited_parent.methods)
                field_visibility.update(inherited_parent.field_visibility)
                field_owners.update(getattr(inherited_parent, "field_owners", {}))
                static_properties.update(inherited_parent.static_properties)
                static_methods.update(inherited_parent.static_methods)
                for inherited_name, inherited_items in inherited_parent.method_overloads.items():
                    method_overloads[inherited_name] = list(inherited_items)
                for inherited_name, inherited_items in inherited_parent.static_overloads.items():
                    static_overloads[inherited_name] = list(inherited_items)
                abstract_methods.update(inherited_parent.abstract_methods)
            constructor = None
            declared_fields = set()
            declared_methods = set()
            declared_signatures = set()
            j = 0

            while j < len(class_body):
                member_line = class_body[j].strip()
                if not member_line or member_line == "}":
                    j += 1
                    continue

                # Abstract method signature: abstract fn name(parameters)
                abstract_match = re.fullmatch(r"abstract\s+fn\s+([A-Za-z_]\w*)\s*\((.*)\)\s*;?", member_line)
                if abstract_match:
                    if not is_abstract_class:
                        raise SyntaxError("Abstract methods can only be declared in abstract classes")
                    abstract_name, abstract_params = abstract_match.groups()
                    parsed_params = []
                    if abstract_params.strip():
                        for parameter in split_top_level(abstract_params):
                            parameter_name = parameter.split("=", 1)[0].strip()
                            if not re.fullmatch(r"[A-Za-z_]\\w*", parameter_name):
                                raise SyntaxError(f"Invalid abstract method parameter: {parameter_name}")
                            parsed_params.append((parameter_name, None))
                    abstract_methods[abstract_name] = parsed_params
                    j += 1
                    continue

                # Constructor: ClassName(parameters) { ... } (no fn keyword).
                constructor_match = re.fullmatch(
                    rf"{re.escape(class_name)}\s*\((.*)\)\s*\{{",
                    member_line
                )
                method_match = re.fullmatch(
                    r"(?:(public|private|protected)\s+)?(static\s+)?fn\s+([A-Za-z_]\w*)\s*\((.*)\)\s*\{",
                    member_line
                )

                if constructor_match or method_match:
                    is_constructor = constructor_match is not None
                    visibility = "public" if is_constructor else (method_match.group(1) or "public")
                    is_static = False if is_constructor else bool(method_match.group(2))
                    if is_constructor:
                        member_name, parameter_text = class_name, constructor_match.group(1)
                    else:
                        _, _, member_name, parameter_text = method_match.groups()

                    parameters = []
                    seen_parameters = set()
                    if parameter_text.strip():
                        for parameter in split_top_level(parameter_text):
                            pieces = parameter.split("=", 1)
                            parameter_name = pieces[0].strip()
                            if not re.fullmatch(r"[A-Za-z_]\w*", parameter_name):
                                raise SyntaxError(f"Invalid parameter name: {parameter_name}")
                            if parameter_name == "this":
                                raise SyntaxError("'this' is reserved inside class methods")
                            if parameter_name in seen_parameters:
                                raise SyntaxError(f"Duplicate parameter: {parameter_name}")
                            seen_parameters.add(parameter_name)
                            default_expression = pieces[1].strip() if len(pieces) == 2 else None
                            if len(pieces) == 2 and not default_expression:
                                raise SyntaxError(f"Missing default value for parameter: {parameter_name}")
                            if any(default is not None for _, default in parameters) and default_expression is None:
                                raise SyntaxError("Required parameters cannot follow default parameters")
                            parameters.append((parameter_name, default_expression))

                    member_body, member_end = get_block(class_body, j)
                    function = FunctionDef(member_name, parameters, member_body, VARIABLES)
                    function.visibility = visibility
                    if is_constructor:
                        if constructor is not None:
                            raise SyntaxError(f"Class '{class_name}' has more than one constructor")
                        constructor = function
                    else:
                        overload_map = static_overloads if is_static else method_overloads
                        overload_list = overload_map.setdefault(member_name, [])
                        signature_arity = len(parameters)
                        signature_key = (is_static, member_name, signature_arity)
                        if signature_key in declared_signatures:
                            raise SyntaxError(
                                f"Duplicate overload for '{member_name}' with {signature_arity} parameter(s)"
                            )
                        declared_signatures.add(signature_key)
                        replaced = False
                        for overload_index, existing in enumerate(overload_list):
                            if len(existing.parameters) == signature_arity:
                                overload_list[overload_index] = function
                                replaced = True
                                break
                        if not replaced:
                            overload_list.append(function)
                        declared_methods.add(member_name)
                        if member_name in abstract_methods:
                            required_count = len(abstract_methods[member_name])
                            if len(parameters) != required_count:
                                raise TypeError(
                                    f"Method '{member_name}' must have {required_count} parameter(s) "
                                    "to implement the abstract method"
                                )
                        if is_static:
                            static_methods[member_name] = function
                        else:
                            methods[member_name] = function
                        abstract_methods.pop(member_name, None)
                    j = member_end + 1
                    continue

                static_field_match = re.fullmatch(
                    r"(?:(public|private|protected)\s+)?static\s+([A-Za-z_]\w*)\s*=\s*(.+)",
                    member_line
                )
                if static_field_match:
                    _, static_field_name, static_default = static_field_match.groups()
                    if static_field_name in static_properties:
                        raise SyntaxError(f"Duplicate static property: {static_field_name}")
                    static_properties[static_field_name] = static_default.strip().rstrip(";").strip()
                    j += 1
                    continue

                field_match = re.fullmatch(r"(?:(public|private|protected)\s+)?([A-Za-z_]\w*)(?:\s*:\s*[A-Za-z_]\w*)?\s*=\s*(.+)", member_line)
                if field_match:
                    visibility, field_name, default_expression = field_match.groups()
                    visibility = visibility or "public"
                    if field_name in declared_fields:
                        raise SyntaxError(f"Duplicate property: {field_name}")
                    declared_fields.add(field_name)
                    fields[field_name] = default_expression.strip().rstrip(";").strip()
                    field_visibility[field_name] = visibility
                    field_owners[field_name] = None  # assigned to this class below
                    j += 1
                    continue

                raise SyntaxError(f"Invalid class member in '{class_name}': {member_line}")

            # If the child has no constructor, it inherits the parent's constructor.
            if constructor is None and parent_class is not None:
                constructor = parent_class.constructor

            # A concrete class must implement all abstract methods and interface contracts.
            for interface in implemented_interfaces:
                for required_name, required_params in interface.methods.items():
                    if required_name not in methods:
                        if not is_abstract_class:
                            raise TypeError(
                                f"Class '{class_name}' does not implement interface method '{required_name}'"
                            )
                    else:
                        available = method_overloads.get(required_name, [methods[required_name]])
                        if not any(len(fn.parameters) == len(required_params) for fn in available):
                            if not is_abstract_class:
                                raise TypeError(
                                    f"Method '{required_name}' has incompatible parameters for interface '{interface.name}'"
                                )
                        abstract_methods.pop(required_name, None)

            if not is_abstract_class and abstract_methods:
                missing = ", ".join(sorted(abstract_methods))
                raise TypeError(f"Class '{class_name}' must implement abstract method(s): {missing}")

            evaluated_static_properties = dict(static_properties)
            class_def = NovixClass(
                class_name, fields, methods, constructor, parent_class, field_visibility,
                evaluated_static_properties, static_methods, is_abstract_class,
                implemented_interfaces, abstract_methods, method_overloads, static_overloads,
                parents=parent_classes
            )
            class_def.field_owners = field_owners
            for field_name in declared_fields:
                if field_visibility.get(field_name) in ("private", "protected"):
                    field_owners[field_name] = class_def
            if constructor is not None and constructor.owner_class is None:
                constructor.owner_class = class_def
            for method_name in declared_methods:
                for function in method_overloads.get(method_name, []):
                    function.owner_class = class_def
                for function in static_overloads.get(method_name, []):
                    function.owner_class = class_def
            VARIABLES[class_name] = class_def
            for static_name, static_expression in list(class_def.static_properties.items()):
                if isinstance(static_expression, str):
                    class_def.static_properties[static_name] = calculate(static_expression)
            i = class_end + 1
            continue

        # FUNCTION DECLARATION: fn name(parameters) {
        function_match = re.fullmatch(r"fn\s+([A-Za-z_]\w*)\s*\((.*)\)\s*\{", line)
        if function_match:
            function_name, parameter_text = function_match.groups()
            parameters = []
            seen_parameters = set()
            if parameter_text.strip():
                for parameter in split_top_level(parameter_text):
                    pieces = parameter.split("=", 1)
                    parameter_name = pieces[0].strip()
                    if not re.fullmatch(r"[A-Za-z_]\w*", parameter_name):
                        raise SyntaxError(f"Invalid parameter name: {parameter_name}")
                    if parameter_name in seen_parameters:
                        raise SyntaxError(f"Duplicate parameter: {parameter_name}")
                    seen_parameters.add(parameter_name)
                    default_expression = pieces[1].strip() if len(pieces) == 2 else None
                    if len(pieces) == 2 and not default_expression:
                        raise SyntaxError(f"Missing default value for parameter: {parameter_name}")
                    if any(default is not None for _, default in parameters) and default_expression is None:
                        raise SyntaxError("Required parameters cannot follow default parameters")
                    parameters.append((parameter_name, default_expression))
            function_body, function_end = get_block(lines, i)
            VARIABLES[function_name] = FunctionDef(function_name, parameters, function_body, VARIABLES)
            i = function_end + 1
            continue

        # TRY / CATCH / FINALLY
        if re.fullmatch(r'try\s*\{?', line):
            try_block, try_end = get_block(lines, i)
            next_index = try_end + 1
            catch_name = None
            catch_block = None
            finally_block = None

            if next_index < len(lines):
                catch_match = re.fullmatch(r'catch\s*\(\s*([A-Za-z_]\w*)\s*\)\s*\{?', lines[next_index].strip())
                if catch_match:
                    catch_name = catch_match.group(1)
                    catch_block, catch_end = get_block(lines, next_index)
                    next_index = catch_end + 1

            if next_index < len(lines) and re.fullmatch(r'finally\s*\{?', lines[next_index].strip()):
                finally_block, finally_end = get_block(lines, next_index)
                next_index = finally_end + 1

            if catch_block is None and finally_block is None:
                raise SyntaxError("try must be followed by catch and/or finally")

            try:
                try:
                    execute_block(try_block)
                except (ReturnSignal, BreakSignal, ContinueSignal):
                    raise
                except Exception as error:
                    if catch_block is None:
                        raise
                    if isinstance(error, NovixThrown):
                        error_value = error.value
                    else:
                        error_value = str(error)
                    previous_scope = VARIABLES
                    catch_scope = Scope(parent=previous_scope)
                    catch_scope[catch_name] = error_value
                    VARIABLES = catch_scope
                    try:
                        execute_block(catch_block)
                    finally:
                        VARIABLES = previous_scope
            finally:
                if finally_block is not None:
                    execute_block(finally_block)

            i = next_index
            continue

        # IF / ELSE IF / ELSE
        if re.match(r'^if\s*\(', line):
            branches = []
            condition = line[line.find("(") + 1:line.rfind(")")]
            block, end = get_block(lines, i)
            branches.append((condition, block))
            i = end + 1

            while i < len(lines):
                next_line = lines[i].strip()
                if next_line.startswith("else if"):
                    condition = next_line[next_line.find("(") + 1:next_line.rfind(")")]
                    block, end = get_block(lines, i)
                    branches.append((condition, block))
                    i = end + 1
                elif next_line.startswith("else"):
                    block, end = get_block(lines, i)
                    branches.append((None, block))
                    i = end + 1
                    break
                else:
                    break

            for condition, branch_block in branches:
                if condition is None or calculate(condition):
                    execute_block(branch_block)
                    break
            continue

        # WHILE
        if re.match(r'^while\s*\(', line):
            condition = line[line.find("(") + 1:line.rfind(")")]
            block, end = get_block(lines, i)
            while calculate(condition):
                try:
                    execute_block(block)
                except ContinueSignal:
                    continue
                except BreakSignal:
                    break
            i = end + 1
            continue

        # DO-WHILE (match the keyword exactly; do not catch variables like `doubled`)
        if re.fullmatch(r'do\s*\{?', line):
            block, end = get_block(lines, i)
            if end + 1 >= len(lines):
                raise SyntaxError("Missing while after do block")
            condition_line = lines[end + 1].strip()
            condition = condition_line[condition_line.find("(") + 1:condition_line.rfind(")")]
            while True:
                try:
                    execute_block(block)
                except ContinueSignal:
                    pass
                except BreakSignal:
                    break
                if not calculate(condition):
                    break
            i = end + 2
            continue

        # FOR-EACH: for(item : array)
        foreach_match = re.match(r'^for\s*\(\s*([a-zA-Z_]\w*)\s*:\s*(.+?)\s*\)\s*\{?$', line)
        if foreach_match:
            variable_name, iterable_expression = foreach_match.groups()
            iterable = calculate(iterable_expression)
            if not isinstance(iterable, list):
                raise TypeError("NOVIX foreach loop requires an array")
            block, end = get_block(lines, i)
            for element in iterable:
                VARIABLES[variable_name] = element
                try:
                    execute_block(block)
                except ContinueSignal:
                    continue
                except BreakSignal:
                    break
            i = end + 1
            continue

        # Traditional FOR: for(init; condition; update)
        if re.match(r'^for\s*\(', line):
            header = line[line.find("(") + 1:line.rfind(")")]
            parts = header.split(";")
            if len(parts) != 3:
                raise SyntaxError("Invalid for loop")
            init, condition, update = [part.strip() for part in parts]
            execute_statement(init)
            block, end = get_block(lines, i)
            while calculate(condition):
                try:
                    execute_block(block)
                except ContinueSignal:
                    pass
                except BreakSignal:
                    break
                execute_statement(update)
            i = end + 1
            continue

        # SWITCH
        if re.match(r'^switch\s*\(', line):
            expression = line[line.find("(") + 1:line.rfind(")")]
            switch_value = calculate(expression)
            block, end = get_block(lines, i)
            cases = []
            current_case = None
            current_block = []

            for item in block:
                item = item.strip()
                if item.startswith("case") or item.startswith("default"):
                    if current_case is not None or current_block:
                        cases.append((current_case, current_block))
                    if item.startswith("case"):
                        current_case = item[4:].strip().rstrip(":")
                    else:
                        current_case = None
                    current_block = []
                elif item not in ("break", "break;"):
                    current_block.append(item)
            if current_case is not None or current_block:
                cases.append((current_case, current_block))

            default_block = None
            matched = False
            for case_value, case_block in cases:
                if case_value is None:
                    default_block = case_block
                    continue
                if calculate(case_value) == switch_value:
                    execute_block(case_block)
                    matched = True
                    break
            if not matched and default_block is not None:
                execute_block(default_block)
            i = end + 1
            continue

        execute_statement(line)
        i += 1


# ==========================================
# SOURCE NORMALIZATION
# ==========================================

def normalize_lines(source):
    """Normalize source while retaining original line numbers for diagnostics."""
    global SOURCE_LINE_MAP
    expanded = []
    for line_number, original in enumerate(source.splitlines(), start=1):
        cleaned = re.sub(r"//[^\n]*", "", original)
        cleaned = cleaned.replace("{", "{\n").replace("}", "\n}\n")
        for part in cleaned.splitlines():
            part = part.strip()
            if part:
                expanded.append((part, line_number))

    lines = []
    SOURCE_LINE_MAP = {}
    pending = ""
    pending_line = None
    bracket_depth = 0

    for part, line_number in expanded:
        if pending:
            pending += " " + part
        else:
            pending = part
            pending_line = line_number
        bracket_depth += part.count("[") - part.count("]")
        if bracket_depth <= 0:
            lines.append(pending)
            SOURCE_LINE_MAP.setdefault(pending, pending_line)
            pending = ""
            pending_line = None
            bracket_depth = 0

    if pending:
        raise SyntaxError("Unclosed array bracket [")
    return lines


# ==========================================
# RUN NOVIX FILE
# ==========================================

def run_file(filename):
    global VARIABLES, CURRENT_LINE, CURRENT_SOURCE_LINES
    global IMPORTED_MODULES, IMPORT_IN_PROGRESS, MODULE_SEARCH_PATHS
    VARIABLES = Scope()
    CURRENT_LINE = None
    CURRENT_SOURCE_LINES = []
    IMPORTED_MODULES = {}
    IMPORT_IN_PROGRESS = []
    main_path = Path(filename).resolve()
    MODULE_SEARCH_PATHS = [main_path.parent, Path.cwd()]

    with open(filename, "r", encoding="utf-8") as file:
        source = file.read()

    CURRENT_SOURCE_LINES = source.splitlines()
    lines = normalize_lines(source)
    first_line = next((line for line in lines if line), "")
    if first_line != "import novix.stdf":
        raise SyntaxError("NOVIX program must start with: import novix.stdf")

    execute_block(lines[1:])


# ==========================================
# NOVIX ERROR DIAGNOSTICS
# ==========================================

def get_error_suggestion(error):
    """Return a practical hint for common NOVIX runtime errors."""
    message = str(error)

    if isinstance(error, NameError) or "not defined" in message:
        return "Check the variable or function name, spelling, and declaration order."
    if isinstance(error, ZeroDivisionError):
        return "Make sure the divisor is not zero before performing division."
    if isinstance(error, SyntaxError):
        return "Check NOVIX syntax, brackets, braces, commas, and statement structure."
    if isinstance(error, IndexError):
        return "Check the array index and make sure it is within the valid range."
    if isinstance(error, AttributeError):
        return "Check whether the object or class defines this property or method."
    if isinstance(error, TypeError):
        return "Check the value types and the number and names of function arguments."
    if isinstance(error, FileNotFoundError):
        return "Check the file path and make sure the NOVIX source file exists."
    if isinstance(error, ValueError):
        return "Check the supplied value and make sure it matches the expected format."
    return "Review the statement that caused this error and check its inputs."


def format_novix_error(error, filename=None):
    """Format interpreter errors consistently without hiding the original message."""
    error_name = type(error).__name__
    if isinstance(error, NovixThrown):
        error_name = "NOVIX Exception"
        message = str(getattr(error, "value", error))
    else:
        message = str(error) or "An unexpected error occurred."
        # The expression evaluator wraps some underlying errors in RuntimeError.
        if "not defined" in message or "not defined" in repr(error):
            error_name = "NameError"
        elif "Division by zero" in message:
            error_name = "ZeroDivisionError"

    lines = [f"NOVIX ERROR: {error_name}"]
    if filename:
        lines.append(f"File: {filename}")
    if CURRENT_LINE is not None:
        lines.append(f"Line: {CURRENT_LINE}")
        if 1 <= CURRENT_LINE <= len(CURRENT_SOURCE_LINES):
            source_line = CURRENT_SOURCE_LINES[CURRENT_LINE - 1]
            lines.append(f"    {source_line.strip()}")
            lines.append("    " + " " * len(source_line[:len(source_line) - len(source_line.lstrip())]) + "^")
    lines.append(f"Error: {message}")
    suggestion = get_error_suggestion(error)
    if suggestion:
        lines.append(f"Suggestion: {suggestion}")
    return "\n".join(lines)


# ==========================================
# MAIN
# ==========================================

NOVIX_VERSION = "2.0.3"


def print_cli_help():
    print("NOVIX Runtime", NOVIX_VERSION)
    print()
    print("Usage:")
    print("  novix <file.nvx>       Run a NOVIX source file")
    print("  novix run <file.nvx>   Run a NOVIX source file")
    print("  novix --version        Show runtime version")
    print("  novix --help           Show this help message")


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)

    if not args or args[0] in ("--help", "-h", "help"):
        print_cli_help()
        return 0

    if args[0] in ("--version", "-v", "version"):
        print("NOVIX Runtime", NOVIX_VERSION)
        return 0

    if args[0] == "run":
        args = args[1:]

    if not args:
        print_cli_help()
        return 0

    if args[0].startswith("-"):
        print(f"NOVIX ERROR: Unknown option '{args[0]}'".replace("NOVIX", "NOVIX"))
        print("Use 'novix --help' to see available commands.")
        return 2

    if len(args) > 1:
        print("NOVIX ERROR: This version accepts one source file at a time.")
        print_cli_help()
        return 2

    filename = args[0]
    try:
        run_file(filename)
        return 0
    except Exception as error:
        print(format_novix_error(error, filename))
        return 1


if __name__ == "__main__":
    sys.exit(main())
