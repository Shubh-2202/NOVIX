# NOVIX Language — Complete Documentation & Reference

**NOVIX 2.0.1 All-in-One Edition · Language reference for the Windows runtime and VS Code extension**

This notebook is the user-facing guide to the NOVIX language: syntax, expressions, arrays, strings, functions, modules, object-oriented programming, advanced OOP, exceptions, CLI usage, debugging, and editor integration.

> **How to use this notebook:** It is a Markdown-first documentation notebook. The fenced code blocks are NOVIX source examples; copy them into `.nvx` files and run them with the NOVIX runtime. This notebook itself is not a NOVIX kernel.

**Project:** [Shubh-2202/NOVIX on GitHub](https://github.com/Shubh-2202/NOVIX)  
**All-in-One release:** [NOVIX 2.0.1 — All-in-One Preview 1](https://github.com/Shubh-2202/NOVIX/releases/tag/v2.0.1-preview.1)  
**Marketplace extension:** [NOVIX Language Support](https://marketplace.visualstudio.com/items?itemName=novix-community.novix-language-support)

---

---

## Table of contents

1. [What is NOVIX?](#What-is-NOVIX?)
2. [Installation and first run](#Installation-and-first-run)
3. [Program structure and syntax rules](#Program-structure-and-syntax-rules)
4. [Variables, values and data conversion](#Variables,-values-and-data-conversion)
5. [Operators and expressions](#Operators-and-expressions)
6. [Output, input and formatted strings](#Output,-input-and-formatted-strings)
7. [Arrays](#Arrays)
8. [Strings](#Strings)
9. [Conditions and control flow](#Conditions-and-control-flow)
10. [Functions](#Functions)
11. [Scope, closures and recursion](#Scope,-closures-and-recursion)
12. [Modules and the math module](#Modules-and-the-math-module)
13. [Object-oriented programming](#Object-oriented-programming)
14. [Advanced OOP](#Advanced-OOP)
15. [Exceptions](#Exceptions)
16. [VS Code, debugger and CLI](#VS-Code,-debugger-and-CLI)
17. [Errors, behavior notes and limitations](#Errors,-behavior-notes-and-limitations)
18. [Complete quick-reference tables](#Complete-quick-reference-tables)

---

## What is NOVIX?

NOVIX is an interpreted programming language with a Java-like block and control-flow style. It has its own `.nvx` source-file format, interpreter/runtime, dynamic arrays, string utilities, functions, module loading, OOP features, exception handling, and a VS Code development extension.

The public Windows All-in-One installer combines:

- The standalone NOVIX runtime and command-line executable.
- NOVIX Language Support for VS Code.
- `.nvx` file association and Windows integration.
- CLI commands such as `novix`, `novix run`, `novix --help`, and `novix --version`.

The executable bundles the runtime so end users do not need a separate Python installation to run NOVIX programs. VS Code language features (highlighting, completions, formatting and debugging integration) are supplied by the NOVIX extension.

### Project and runtime version labels

The GitHub installer/release is named **2.0.1**. The installed runtime currently reports **`NOVIX Runtime 2.0.0-dev`** from `novix --version`. The VS Code language-support extension release documented here is **1.9.7**. These are separate version labels for the installer, runtime and editor extension.

---

## Installation and first run

### Windows All-in-One installation

1. Open the [NOVIX 2.0.1 GitHub release](https://github.com/Shubh-2202/NOVIX/releases/tag/v2.0.1-preview.1).
2. Download `NOVIX-Setup-2.0.1.exe`.
3. Run the installer and follow the setup wizard.
4. The installer installs the runtime, adds its folder to the current user's PATH, registers `.nvx`, and attempts to install the bundled NOVIX VS Code extension into a detected VS Code installation.
5. Reopen VS Code (or run **Developer: Reload Window**) after setup.

The current published installer is unsigned. Windows SmartScreen may show an **Unknown publisher** warning. A publisher string in installer metadata is not a digital signature.

### First NOVIX program

Create a file named `main.nvx`:

```novix
import novix.stdf

out("Hello from NOVIX!")
```

Run it in PowerShell:

```powershell
novix main.nvx
```

or:

```powershell
novix run main.nvx
```

### Other CLI commands

| Command | Purpose |
|---|---|
| `novix main.nvx` | Run a source file |
| `novix run main.nvx` | Run a source file with the explicit `run` subcommand |
| `novix --help` | Show CLI help |
| `novix --version` | Show installed runtime version |

You can also run a `.nvx` file from VS Code using **NOVIX: Run Current File** (`Ctrl+F5`) when the extension is installed.

---

## Program structure and syntax rules

### Required first line

Every main NOVIX program must begin with this exact first non-empty source statement:

```novix
import novix.stdf
```

The current interpreter checks for this preamble before executing the rest of the file. Keep it at the top of every main program and every custom `.nvx` module.

### Blocks and braces

Control-flow bodies, functions, classes, methods, interfaces, and exception blocks use `{` and `}`:

```novix
if (true) {
    out("Inside the block")
}
```

### Comments

Use `//` for a comment:

```novix
import novix.stdf

// This is a full-line comment.
value = 10 // A trailing comment is also removed by source normalization.
out(value)
```

### Statement endings

A trailing semicolon is optional for ordinary statements. The traditional three-part `for` header uses semicolons to separate its initializer, condition and update:

```novix
for (i = 0; i < 3; i++) {
    out(i)
}
```

### Case sensitivity

Identifiers and member names are case-sensitive. For example, `startsWith` and `startswith` are different names; use the spelling shown in this reference.

---

## Variables, values and data conversion

### Dynamic variable assignment

The interpreter stores values dynamically. Assign a value directly; there is no type annotation on a variable assignment in the current interpreter syntax:

```novix
import novix.stdf

name = "NOVIX"
score = 95
ratio = 3.5
active = true
nothing = null

out(name, score, ratio, active, nothing)
```

Variables can be assigned again:

```novix
count = 10
count = count + 5
count++
count += 2
out(count)
```

### Built-in values

| Value | Meaning |
|---|---|
| `true` | Boolean true |
| `false` | Boolean false |
| `null` | Null / no value |

### Type-conversion functions

NOVIX exposes conversion functions as expressions. These are conversions, not declaration keywords:

| Function | Behavior |
|---|---|
| `byte(value)` | Integer in range -128 to 127 |
| `short(value)` | Integer in range -32768 to 32767 |
| `int(value)` | Signed 32-bit integer |
| `long(value)` | Signed 64-bit integer |
| `float(value)` | Floating-point number |
| `double(value)` | Floating-point number |
| `char(value)` | String containing exactly one character |
| `str(value)` | Convert to string |
| `bool(value)` | Accepts boolean values or text `true`, `false`, `1`, `0` |

Example:

```novix
import novix.stdf

quantity = int("42")
price = double("19.95")
grade = char("A")
enabled = bool("true")
label = str(quantity)

out(quantity, price, grade, enabled, label)
```

**Important:** The current interpreter does not implement C/Java-style typed variable declarations such as `int quantity = 42`. Use assignment (`quantity = 42`) and call `int(...)` when you need explicit conversion.

---

## Operators and expressions

### Arithmetic operators

| Operator | Purpose |
|---|---|
| `+` | Addition; also supports string/list concatenation where the operands support it |
| `-` | Subtraction |
| `*` | Multiplication |
| `/` | Division |
| `%` | Modulo |
| `**` | Exponentiation |

When both operands of `/` are integers, NOVIX uses integer division that truncates toward zero. If either operand is floating point, it performs floating-point division. Division by zero raises an error.

```novix
import novix.stdf

out(10 + 5 * 2)   // 20
out(10 / 3)       // 3 (integer division)
out(10.0 / 3)     // 3.333...
out(2 ** 3)       // 8
out(10 % 3)       // 1
```

### Comparison operators

`==`, `!=`, `<`, `<=`, `>`, `>=`

### Boolean operators

| NOVIX operator | Meaning |
|---|---|
| `&&` | Logical AND |
| `||` | Logical OR |
| `!` | Logical NOT |

```novix
import novix.stdf

age = 20
hasID = true

out(age >= 18 && hasID)
out(age < 18 || !hasID)
```

### Unary operators

Unary `+`, unary `-`, and `!` are supported.

### Compound assignment and increment/decrement

The interpreter supports:

```novix
import novix.stdf

x = 10
x += 2
x -= 1
x *= 3
x /= 2
x %= 4

x++
x--

out(x)
```

Supported compound forms: `+=`, `-=`, `*=`, `/=`, `%=`. Increment/decrement statements use `++` and `--`.

---

## Output, input and formatted strings

### `out(...)`

Use `out` to print one or more values. Multiple arguments are printed separated by spaces. Arrays are formatted recursively.

```novix
import novix.stdf

out("Hello", "NOVIX")
out(10, 20, 30)

values = [1, 2, [3, 4]]
out(values)
```

### `in(type("prompt"))`

Use `in(...)` to read input and convert it to the specified type:

```novix
import novix.stdf

name = in(str("Enter your name: "))
age = in(int("Enter your age: "))
height = in(double("Enter your height: "))

out("Hello", name)
out("Age:", age)
out("Height:", height)
```

The supported input conversion names are the same built-in conversion functions: `byte`, `short`, `int`, `long`, `float`, `double`, `char`, `str`, and `bool`.

### Interpolated strings

Use `f` followed by a single- or double-quoted string. Put expressions between backticks:

```novix
import novix.stdf

name = "Shubh"
version = 2
out(f "Hello `name`, welcome to NOVIX `version`!")
```

The backtick sections are evaluated as expressions. Ordinary quoted strings can use either single or double quotes.

---

## Arrays

NOVIX arrays are dynamic, ordered lists. They can contain mixed value types and can be nested.

### Creating arrays

```novix
import novix.stdf

numbers = [10, 20, 30, 40]
names = ["Asha", "Ravi", "Mira"]
mixed = [10, "NOVIX", true, 2.5]
matrix = [[1, 2], [3, 4]]

out(numbers)
out(names)
out(mixed)
out(matrix)
```

### Indexing and updating

Indexes are zero-based. The interpreter checks bounds and rejects negative indexes.

```novix
import novix.stdf

numbers = [10, 20, 30]
out(numbers[0])       // 10
out(numbers[2])       // 30

numbers[1] = 99
out(numbers)          // [10, 99, 30]
```

### Array length

For arrays, `length` is a property:

```novix
import novix.stdf

items = ["red", "green", "blue"]
out(items.length)
```

### Array methods — complete runtime reference

| Method | Call | Behavior / return |
|---|---|---|
| `push` | `arr.push(value)` | Appends one value; returns the new array length |
| `pop` | `arr.pop()` | Removes and returns the last value; error on an empty array |
| `insert` | `arr.insert(index, value)` | Inserts at index; returns `null` |
| `remove` | `arr.remove(index)` | Removes and returns the value at index |
| `clear` | `arr.clear()` | Removes all elements; returns `null` |
| `contains` | `arr.contains(value)` | Returns `true` or `false` |
| `sort` | `arr.sort()` | Sorts ascending in place; returns `null` |
| `reverse` | `arr.reverse()` | Reverses in place; returns `null` |
| `max` | `arr.max()` | Returns largest element; array must be non-empty |
| `min` | `arr.min()` | Returns smallest element; array must be non-empty |
| `sum` | `arr.sum()` | Sum of numeric elements; numeric array required |
| `average` | `arr.average()` | Arithmetic mean; non-empty numeric array required |
| `count` | `arr.count(value)` | Counts occurrences of a value |
| `unique` | `arr.unique()` | Returns a new array with first occurrences preserved |
| `copy` | `arr.copy()` | Returns a shallow copy |
| `slice` | `arr.slice(start, end)` | Returns a new array from `start` up to, but not including, `end` |
| `find` | `arr.find(value)` | First matching index, or `-1` |
| `binarySearch` | `arr.binarySearch(value)` | Index of a match, or `-1`; array must already be sorted ascending |
| `map` | `arr.map(expression)` | Returns a new array containing each mapped result |
| `filter` | `arr.filter(expression)` | Returns a new array containing original elements whose expression is truthy |

### Mutation vs. returned arrays

Some methods change the original array (`push`, `pop`, `insert`, `remove`, `clear`, `sort`, `reverse`). Others return a new array (`unique`, `copy`, `slice`, `map`, `filter`).

**Important `unique()` detail:** `unique()` does not modify the original array. Assign its result if you want to replace the old array:

```novix
import novix.stdf

values = [1, 2, 2, 3, 3, 4, 4]
deduplicated = values.unique()

out(values)          // Original still has duplicates
out(deduplicated)    // [1, 2, 3, 4]

values = values.unique()
out(values)          // The variable now refers to the unique result
```

### `map` and `filter` with the reserved name `item`

These two methods accept one expression, not a function callback. During evaluation, the current element is available as `item`.

```novix
import novix.stdf

numbers = [1, 2, 3, 4, 5]

doubled = numbers.map(item * 2)
large = numbers.filter(item > 3)

out(doubled)   // [2, 4, 6, 8, 10]
out(large)     // [4, 5]
```

### Array search, slice and sorting example

```novix
import novix.stdf

scores = [50, 10, 40, 20, 30]

out(scores.find(40))
out(scores.contains(20))

scores.sort()
out(scores)
out(scores.binarySearch(30))

part = scores.slice(1, 4)
out(part)
```

`binarySearch` expects ascending order. Sort first if necessary.

---

## Strings

Strings are immutable text values. String methods return a value; they do not change the original string in place.

```novix
import novix.stdf

message = "  Hello NOVIX  "
out(message)
out(message.length())
out(message.trim())
```

### String methods — complete runtime reference

| Method | Call | Behavior |
|---|---|---|
| `length` | `text.length()` | Number of characters |
| `uppercase` | `text.uppercase()` | Uppercase copy |
| `lowercase` | `text.lowercase()` | Lowercase copy |
| `trim` | `text.trim()` | Remove leading/trailing whitespace |
| `trimStart` | `text.trimStart()` | Remove leading whitespace |
| `trimEnd` | `text.trimEnd()` | Remove trailing whitespace |
| `split` | `text.split()` or `text.split(separator)` | Split on whitespace or the supplied string separator |
| `replace` | `text.replace(old, new)` | Replace occurrences of a substring |
| `substring` | `text.substring(start)` or `text.substring(start, end)` | Extract a substring; end is exclusive |
| `contains` | `text.contains(part)` | Whether the substring occurs |
| `startsWith` | `text.startsWith(prefix)` | Whether the string begins with the prefix |
| `endsWith` | `text.endsWith(suffix)` | Whether the string ends with the suffix |
| `indexOf` | `text.indexOf(part)` | First index, or `-1` |
| `lastIndexOf` | `text.lastIndexOf(part)` | Last index, or `-1` |
| `charAt` | `text.charAt(index)` | Character at an index |
| `join` | `separator.join(stringArray)` | Join an array of strings using this string as separator |
| `repeat` | `text.repeat(count)` | Repeat the string count times |
| `isEmpty` | `text.isEmpty()` | Whether length is zero |
| `toInt` | `text.toInt()` | Parse the trimmed string as an integer |
| `toDouble` | `text.toDouble()` | Parse the trimmed string as a floating-point number |
| `reverse` | `text.reverse()` | Reversed string |
| `count` | `text.count(part)` | Number of non-overlapping occurrences |
| `capitalize` | `text.capitalize()` | Capitalize the first character |
| `isDigit` | `text.isDigit()` | Whether all characters are digits |
| `isAlpha` | `text.isAlpha()` | Whether all characters are alphabetic |
| `isNumeric` | `text.isNumeric()` | Whether all characters are numeric |
| `padStart` | `text.padStart(targetLength)` or `text.padStart(targetLength, fill)` | Left-pad to target length |
| `padEnd` | `text.padEnd(targetLength)` or `text.padEnd(targetLength, fill)` | Right-pad to target length |

### String examples

```novix
import novix.stdf

title = "novix language"

out(title.uppercase())
out(title.capitalize())
out(title.contains("language"))
out(title.startsWith("novix"))
out(title.indexOf("language"))
out(title.substring(0, 5))
out(title.replace("novix", "NOVIX"))

words = "red,green,blue".split(",")
out(words)

joined = " | ".join(words)
out(joined)

out("ha".repeat(3))
out("42".toInt() + 8)
out("19.5".toDouble() * 2)

out("7".padStart(3, "0"))
out("NOVIX".padEnd(8, "."))
out("NOVIX".reverse())
```

### String method constraints

- `substring(start, end)` uses a non-negative start and an end no smaller than start; end is exclusive.
- `charAt(index)` requires a valid non-negative index.
- `repeat(count)` requires a non-negative integer.
- `padStart` / `padEnd` accept an integer target length and an optional fill consisting of exactly one character.
- `join` requires an array whose elements are all strings.

---

## Conditions and control flow

### `if`, `else if`, `else`

NOVIX uses the two-word spelling `else if`:

```novix
import novix.stdf

marks = 82

if (marks >= 90) {
    out("Grade A")
}
else if (marks >= 75) {
    out("Grade B")
}
else {
    out("Keep practicing")
}
```

### `switch`, `case`, `default`

```novix
import novix.stdf

day = "Saturday"

switch (day) {
    case "Monday":
        out("Start of the week")
        break
    case "Saturday":
        out("Weekend")
        break
    default:
        out("Regular day")
}
```

The interpreter executes the first matching case block and then exits the switch; `break` is accepted as the case terminator. This is not C-style fall-through.

### `while`

```novix
import novix.stdf

i = 1
while (i <= 3) {
    out(i)
    i++
}
```

### `do ... while`

The body executes at least once:

```novix
import novix.stdf

i = 1
do {
    out(i)
    i++
} while (i <= 3)
```

### Traditional three-part `for`

```novix
import novix.stdf

for (i = 0; i < 5; i++) {
    out(i)
}
```

Header format: `for (initializer; condition; update)`.

### Foreach / array traversal

```novix
import novix.stdf

items = ["keyboard", "mouse", "monitor"]

for (item : items) {
    out(item)
}
```

The foreach loop requires an array. It iterates the values, assigning each value to the loop variable.

### `break` and `continue`

- `break` exits the nearest supported loop.
- `continue` skips to the next loop iteration.

```novix
import novix.stdf

for (i = 1; i <= 6; i++) {
    if (i == 2) {
        continue
    }
    if (i == 5) {
        break
    }
    out(i)
}
```

---

## Functions

### Declaring and calling a function

Use `fn` to declare a function. The body is enclosed in braces:

```novix
import novix.stdf

fn add(a, b) {
    return a + b
}

result = add(10, 20)
out(result)
```

### `return`

`return expression` returns a value. A bare `return` exits the function with `null`:

```novix
fn logMessage(message) {
    out(message)
    return
}
```

### Default parameters

Parameters can have default expressions. Required parameters must appear before parameters with defaults:

```novix
import novix.stdf

fn greet(name, greeting = "Hello") {
    out(greeting, name)
}

greet("Shubh")
greet("Shubh", "Welcome")
```

### Named arguments

Calls can provide named arguments:

```novix
import novix.stdf

fn createLabel(name, prefix = "User") {
    return prefix + ": " + name
}

out(createLabel(name = "Mira"))
out(createLabel(prefix = "Admin", name = "Shubh"))
```

### Recursion

```novix
import novix.stdf

fn factorial(n) {
    if (n <= 1) {
        return 1
    }
    return n * factorial(n - 1)
}

out(factorial(5))
```

---

## Scope, closures and recursion

NOVIX functions use lexical scopes. A nested function can read names from the enclosing function's scope.

### Nested function / closure

```novix
import novix.stdf

fn makeMultiplier(factor) {
    fn multiply(value) {
        return value * factor
    }
    return multiply
}

timesThree = makeMultiplier(3)
out(timesThree(10))
```

The inner function retains access to the enclosing scope in which it was created.

### `global`

Use `global` inside a function when an assignment should update the outermost/global scope:

```novix
import novix.stdf

counter = 0

fn incrementGlobal() {
    global counter
    counter += 1
}

incrementGlobal()
out(counter)
```

### `nonlocal`

Use `nonlocal` in a nested function to update a binding in an enclosing function scope:

```novix
import novix.stdf

fn makeCounter() {
    count = 0

    fn nextValue() {
        nonlocal count
        count += 1
        return count
    }

    return nextValue
}

counter = makeCounter()
out(counter())
out(counter())
out(counter())
```

`global` and `nonlocal` must be declared inside a function. A name cannot be declared as both.

---

## Modules and the math module

### Built-in `math` module

The interpreter includes a built-in module named `math`:

```novix
import novix.stdf
import math

out(math.sqrt(25))
out(math.pow(2, 5))
out(math.floor(4.8))
out(math.ceil(4.2))
out(math.pi)
out(math.e)
```

Available names exposed by the current runtime:

| Name | Purpose |
|---|---|
| `sqrt` | Square root |
| `pow` | Power |
| `floor` | Floor |
| `ceil` | Ceiling |
| `fabs` | Absolute floating-point value |
| `factorial` | Factorial |
| `sin`, `cos`, `tan` | Trigonometric functions |
| `log`, `log10` | Logarithms |
| `pi`, `e` | Mathematical constants |

### Your own module

A normal module is a `.nvx` file in the main program's folder (or a resolved module folder). For example, create `math_tools.nvx`:

```novix
import novix.stdf

fn square(value) {
    return value * value
}

fn cube(value) {
    return value * value * value
}
```

Then import and use it from `main.nvx`:

```novix
import novix.stdf
import math_tools

out(math_tools.square(5))
out(math_tools.cube(3))
```

A custom module must also begin with `import novix.stdf`. The loader caches imported modules and reports circular imports.

---

## Object-oriented programming

NOVIX supports classes, fields, constructors, instance methods, object creation, properties and method calls.

### Basic class and object

```novix
import novix.stdf

class Student {
    name = "Unknown"
    marks = 0

    Student(studentName, studentMarks) {
        this.name = studentName
        this.marks = studentMarks
    }

    fn introduce() {
        out("Name:", this.name)
        out("Marks:", this.marks)
    }
}

student = new Student("Shubh", 95)
student.introduce()
```

### Constructor syntax

A constructor uses the same name as its class and does not use the `fn` keyword:

```novix
class Book {
    title = ""

    Book(bookTitle) {
        this.title = bookTitle
    }
}
```

### Creating objects

Both forms are accepted by the current expression normalizer:

```novix
book1 = new Book("NOVIX Guide")
book2 = Book("Language Reference")
```

Prefer `new ClassName(...)` for readability.

### Instance properties and methods

- Declare fields inside the class body: `fieldName = defaultExpression`.
- Read or update a field through the object: `object.fieldName`.
- Use `this.fieldName` inside instance methods and constructors.
- Call methods through the object: `object.method(...)`.

### Method return values

```novix
class Rectangle {
    width = 0
    height = 0

    Rectangle(w, h) {
        this.width = w
        this.height = h
    }

    fn area() {
        return this.width * this.height
    }
}

rect = new Rectangle(5, 4)
out(rect.area())
```

---

## Advanced OOP

### Inheritance with `inherits`

A class can inherit from one parent class:

```novix
import novix.stdf

class Animal {
    name = "Unknown"

    Animal(animalName) {
        this.name = animalName
    }

    fn speak() {
        out(this.name, "makes a sound")
    }
}

class Dog inherits Animal {
    breed = "Mixed"

    Dog(animalName, dogBreed) {
        super(animalName)
        this.breed = dogBreed
    }

    fn speak() {
        out(this.name, "barks")
    }
}

dog = new Dog("Bruno", "Labrador")
dog.speak()
```

The child inherits parent fields and methods. A child can override an inherited method. If the child does not define a constructor, the parent's constructor is inherited.

### `super()` and `super.method()`

- `super(arguments)` calls the parent constructor.
- `super.method(arguments)` calls a parent-class method.

`super` is made available in a method/constructor when the current class has a parent.

```novix
class Base {
    fn describe() {
        out("Base behavior")
    }
}

class Derived inherits Base {
    fn describe() {
        super.describe()
        out("Derived behavior")
    }
}
```

### Access modifiers: `public`, `private`, `protected`

Members are public by default. A modifier can be written before a field or before a method declaration.

| Modifier | Runtime access rule |
|---|---|
| `public` | Accessible without a class-context restriction |
| `private` | Accessible only while executing a method/constructor belonging to the declaring class |
| `protected` | Accessible while executing a method/constructor in the declaring class or a subclass |

```novix
class Account {
    public owner = "Unknown"
    private pin = "1234"
    protected balance = 100

    fn showOwner() {
        out(this.owner)
    }

    private fn verifyPin(candidate) {
        return candidate == this.pin
    }
}
```

The runtime checks private/protected instance fields and methods during member access. Visibility is a runtime access-control rule, not a compile-time type system.

### Static fields and methods

Static members belong to the class and are accessed through the class name rather than an instance:

```novix
import novix.stdf

class User {
    static userCount = 0

    User() {
        User.userCount += 1
    }

    static fn getCount() {
        return User.userCount
    }
}

first = new User()
second = new User()

out(User.getCount())
```

The interpreter supports static properties and static methods. Static methods can use the same visibility prefixes as instance methods. Static property visibility is not enforced in the same way as instance-field visibility in the current runtime.

### Method overloading

Instance methods and static methods can have overloads with the same name and different parameter counts:

```novix
import novix.stdf

class Display {
    fn show(value) {
        out("One:", value)
    }

    fn show(first, second) {
        out("Two:", first, second)
    }
}

display = new Display()
display.show("NOVIX")
display.show("NOVIX", "2.0.1")
```

The runtime chooses an overload using the supplied argument count and parameter names, preferring the narrowest compatible signature. This is not type-based overload resolution. Two overloads with the same method kind, name and parameter count in one class declaration are rejected.

### Interfaces with `interface` and `implements`

An interface declares required method signatures. A class implements one or more interfaces using `implements`:

```novix
import novix.stdf

interface Printable {
    fn print()
}

class Report implements Printable {
    title = "Monthly Report"

    fn print() {
        out(this.title)
    }
}

report = new Report()
report.print()
```

Multiple interface names can be separated by commas:

```novix
class Device implements Printable, Serializable {
    // Implement every required interface method.
}
```

A concrete implementing class must supply the required methods with compatible parameter counts.

### Abstract classes and abstract methods

Use `abstract class` and `abstract fn` to declare a class that cannot be instantiated directly:

```novix
import novix.stdf

abstract class Shape {
    abstract fn area()

    fn describe() {
        out("I am a shape")
    }
}

class Circle inherits Shape {
    radius = 0

    Circle(r) {
        this.radius = r
    }

    fn area() {
        return 3.14159 * this.radius * this.radius
    }
}

circle = new Circle(5)
circle.describe()
out(circle.area())
```

A concrete subclass must implement inherited abstract methods. An abstract class can itself inherit and implement interfaces.

---

## Exceptions

NOVIX supports `throw`, `try`, `catch`, and `finally`.

### Throwing and catching

```novix
import novix.stdf

try {
    throw "Something went wrong"
}
catch(error) {
    out("Caught:", error)
}
finally {
    out("Cleanup always runs")
}
```

### Catching runtime errors

```novix
import novix.stdf

numbers = [10, 20]

try {
    out(numbers[5])
}
catch(error) {
    out("Runtime problem:", error)
}
finally {
    out("Finished checking the array")
}
```

### Notes

- A `try` block must be followed by `catch`, `finally`, or both.
- A thrown NOVIX value is passed to the catch variable as that value.
- Other runtime errors are passed as a string representation.
- `finally` executes whether the try block succeeds or an exception is caught.
- `return`, `break`, and `continue` control signals are not swallowed by the exception handler.

---

## VS Code, debugger and CLI

### What the extension adds

The NOVIX Language Support extension provides:

- `.nvx` language recognition.
- Syntax highlighting and snippets.
- Completion suggestions, including array and string members.
- Document formatting.
- Run and Debug commands.
- A NOVIX Debug Adapter Protocol integration.

The runtime alone can execute `.nvx` files from a terminal. Syntax highlighting, autocomplete, formatting and debugger integration require the VS Code extension. The All-in-One installer installs the extension into a detected VS Code installation automatically.

### Common VS Code commands

| Command | Shortcut |
|---|---|
| NOVIX: Run Current File | `Ctrl+F5` |
| NOVIX: Debug Current File | `Ctrl+Alt+F5` |
| NOVIX: Format Document | `Shift+Alt+F` |

In the Debug view, the NOVIX debugger also supports common stepping controls documented by the project:

- Continue — `F5`
- Step Over — `F10`
- Step Into — `F11`
- Step Out — `Shift+F11`
- Pause
- Source breakpoints and conditional breakpoints
- Locals and call-stack inspection

A conditional breakpoint can use a NOVIX expression, for example `count == 5`.

### Runtime-only use

You do not need VS Code to run a program:

```powershell
novix "C:\path\to\main.nvx"
```

The `.nvx` file association can also launch the NOVIX runtime when a file is double-clicked on a configured Windows system.

---

## Errors, behavior notes and limitations

### Runtime error format

The interpreter prints errors using a consistent format:

```text
NOVIX ERROR: ErrorType
File: path\to\file.nvx
Line: 12
    source line
    ^
Error: explanation
Suggestion: next step
```

Common causes:

| Error family | Typical cause |
|---|---|
| `NameError` | Variable/function is undefined or misspelled |
| `SyntaxError` | Invalid NOVIX statement, missing brace, or malformed structure |
| `TypeError` | Wrong value type, argument count or method input |
| `IndexError` | Array/string index or slice outside supported bounds |
| `AttributeError` | Unknown object field, class member, string method or array method |
| `ZeroDivisionError` | Division by zero |
| `ImportError` | Module file not found or circular import |

### Important behavior details

1. **The required preamble:** Every main program and custom module starts with `import novix.stdf`.
2. **Dynamic variables:** Use assignment (`x = 5`); use conversion functions such as `int("5")` when conversion is needed.
3. **Array length vs. string length:** `arr.length` is an array property; `text.length()` is a string method.
4. **`unique()` returns a new array:** use `arr = arr.unique()` if you want the variable to hold the deduplicated result.
5. **`sort()` and `reverse()` mutate arrays:** their return value is `null`; print the array after calling them.
6. **`map()` and `filter()` take expressions:** the current element is named `item`; these methods do not take a conventional lambda callback.
7. **Negative indexes are rejected:** array and string indexing requires a valid non-negative integer.
8. **`binarySearch()` requires sorted ascending input.**
9. **Foreach requires an array:** `for (item : values)` does not accept a string as its iterable.
10. **Method overloading is by signature compatibility/argument count and names, not by parameter data type.**

### Features not to assume

The current interpreter source does not define a general static type declaration grammar, generic type syntax, lambda syntax, or multiple-parent-class inheritance. Do not assume these Java/C++ constructs work:

```text
int score = 10;       // Not the current variable-declaration form
List<int> values;     // No generic type syntax documented
(x) => x * 2          // No lambda syntax documented
class C inherits A, B // Only one parent class is parsed
```

Use dynamic assignment, expression-based `map`/`filter`, and one parent class with any supported interfaces instead.

---

## Complete quick-reference tables

### Core syntax

| Task | Syntax |
|---|---|
| Required preamble | `import novix.stdf` |
| Assign a value | `name = expression` |
| Print | `out(value)` |
| Read input | `in(int("Prompt: "))` |
| Function | `fn name(parameters) { ... }` |
| Return | `return expression` |
| Condition | `if (condition) { ... }` |
| Else-if | `else if (condition) { ... }` |
| Else | `else { ... }` |
| While | `while (condition) { ... }` |
| Do-while | `do { ... } while (condition)` |
| Traditional for | `for (init; condition; update) { ... }` |
| Foreach | `for (item : array) { ... }` |
| Switch | `switch (value) { case expression: ... default: ... }` |
| Import | `import moduleName` |
| Throw | `throw expression` |
| Exception handling | `try { ... } catch(error) { ... } finally { ... }` |
| Class | `class Name { ... }` |
| Inheritance | `class Child inherits Parent { ... }` |
| Interface | `interface Name { fn method(); }` |
| Implementation | `class C implements Name { ... }` |
| Abstract class | `abstract class Name { ... }` |
| Abstract method | `abstract fn method();` |
| Static member | `static name = expression` / `static fn name(...) { ... }` |
| Visibility | `public`, `private`, `protected` |
| Parent constructor | `super(arguments)` |
| Parent method | `super.method(arguments)` |
| Interpolated string | `f "Value: `name`"` |

### Array method effects

| Method | Mutates original? | Returns |
|---|---:|---|
| `push` | Yes | New length |
| `pop` | Yes | Removed element |
| `insert` | Yes | `null` |
| `remove` | Yes | Removed element |
| `clear` | Yes | `null` |
| `sort` | Yes | `null` |
| `reverse` | Yes | `null` |
| `contains` | No | Boolean |
| `max`, `min` | No | Element |
| `sum`, `average` | No | Number |
| `count`, `find`, `binarySearch` | No | Number |
| `unique` | No | New array |
| `copy` | No | Shallow copy |
| `slice` | No | New array |
| `map` | No | New array |
| `filter` | No | New array |

### String method families

| Category | Methods |
|---|---|
| Size and checks | `length`, `isEmpty`, `contains`, `startsWith`, `endsWith` |
| Case | `uppercase`, `lowercase`, `capitalize` |
| Whitespace | `trim`, `trimStart`, `trimEnd` |
| Search | `indexOf`, `lastIndexOf`, `count`, `charAt` |
| Extract/modify | `substring`, `replace`, `reverse`, `repeat` |
| Split/join | `split`, `join` |
| Convert | `toInt`, `toDouble` |
| Validate | `isDigit`, `isAlpha`, `isNumeric` |
| Padding | `padStart`, `padEnd` |

---

## Complete sample program

Save the following as `novix_reference_demo.nvx` and run it with `novix run novix_reference_demo.nvx`.

```novix
import novix.stdf
import math

// Variables, conversion, output and strings
language = "NOVIX"
release = 2.01
count = int("3")

out(f "Welcome to `language`")
out("Pi:", math.pi)
out("Uppercase:", language.uppercase())

// Arrays
values = [10, 20, 20, 30, 40]
out("Length:", values.length)
out("Sum:", values.sum())
out("Unique:", values.unique())

// Map and filter
doubled = values.map(item * 2)
large = values.filter(item >= 30)
out(doubled)
out(large)

// Functions
fn averageOf(a, b) {
    return (a + b) / 2
}
out("Average:", averageOf(10, 20))

// OOP
class Greeter {
    name = "NOVIX"

    Greeter(value) {
        this.name = value
    }

    fn greet() {
        out("Hello", this.name)
    }
}

greeter = new Greeter("Developer")
greeter.greet()

// Control flow
if (count >= 3) {
    out("Count reached")
}
else {
    out("Count is small")
}

// Exceptions
try {
    out(values[99])
}
catch(error) {
    out("Handled error:", error)
}
finally {
    out("Demo complete")
}
```

---

## Sources and implementation reference

This manual is grounded primarily in the public NOVIX interpreter and repository files. If a syntax detail differs in a future runtime, check the current interpreter source and changelog before relying on this notebook.

- [NOVIX repository](https://github.com/Shubh-2202/NOVIX)
- [Interpreter source (`interpreter/novix.py`)](https://github.com/Shubh-2202/NOVIX/blob/main/interpreter/novix.py)
- [VS Code extension manifest](https://github.com/Shubh-2202/NOVIX/blob/main/vscode-extension/source/package.json)
- [Debugger documentation](https://github.com/Shubh-2202/NOVIX/blob/main/docs/DEBUGGER-README.txt)
- [Phase 3 / language-server notes](https://github.com/Shubh-2202/NOVIX/blob/main/docs/PHASE3-README.txt)
- [Regression tests](https://github.com/Shubh-2202/NOVIX/blob/main/interpreter/test_novix.py)
- [NOVIX All-in-One 2.0.1 release](https://github.com/Shubh-2202/NOVIX/releases/tag/v2.0.1-preview.1)

**Documentation scope note:** The language syntax and method behavior above are taken from the interpreter implementation. CLI and installer instructions also reflect the NOVIX 2.0.1 Windows installation and command tests carried out for this release.