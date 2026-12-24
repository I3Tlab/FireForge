import ast
import keyword

from fireforge import constants

from abc import ABC
from collections.abc import Mapping, Sequence
from dataclasses import dataclass


class OperationError(ValueError):
    pass

_MISSING = object()

class Expression:
    pass

@dataclass(frozen=True)
class Input(Expression):
    name: str
    default: object = _MISSING


@dataclass(frozen=True)
class Param(Expression):
    name: str
    converter: object = None


@dataclass(frozen=True)
class Global(Expression):
    name: str


@dataclass(frozen=True)
class Connected(Expression):
    name: str


@dataclass(frozen=True)
class Discard(Expression):
    pass


@dataclass(frozen=True)
class Output(Expression):
    name: str


@dataclass(frozen=True)
class Literal(Expression):
    value: object


@dataclass
class CompiledFireForgeOperation:
    imports: list[ast.stmt]
    operation: list[ast.stmt]

class FireForgeOperation(ABC):
    def __init__(
        self,
        *,
        spec,
        args,
        kwargs,
        targets,
        log_before=None,
        log_after=None,
    ):
        spec = spec.replace(constants.KITABBREV, "fireforgekit.engines")
        
        module, separator, function = spec.rpartition(":")
        if not separator or not module or not function:
            raise OperationError(
                "Operation spec must use the form 'package.module:function'"
            )
        if any(
            not part.isidentifier() or keyword.iskeyword(part)
            for part in module.split(".")
        ):
            raise OperationError(f"Invalid operation module: {module!r}")
        if not function.isidentifier() or keyword.iskeyword(function):
            raise OperationError(f"Invalid operation function: {function!r}")

        for name, values in (("args", args), ("targets", targets)):
            if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
                raise OperationError(f"Operation {name} must be an explicit sequence; use () when empty. Perhaps you forgot a comma in the tuple?")
        if not isinstance(kwargs, Mapping):
            raise OperationError("Operation kwargs must be an explicit mapping; use {} when empty")
        for index, value in enumerate(args):
            self.validate_expression(value, f"args[{index}]")
        for name, value in kwargs.items():
            if not isinstance(name, str) or not name.isidentifier() or keyword.iskeyword(name):
                raise OperationError(f"Invalid operation keyword: {name!r}")
            self.validate_expression(value, f"kwargs[{name!r}]")
        for index, value in enumerate(targets):
            if not isinstance(value, (Output, Global, Discard)):
                raise OperationError(f"Operation targets[{index}] must use Output, Global, or Discard")
        for name, value in (("log_before", log_before), ("log_after", log_after)):
            if value is not None and not isinstance(value, str):
                raise OperationError(f"Operation {name} must be a string or None")

        self.spec = spec
        self.module = module
        self.function = function
        self.args = tuple(args)
        self.targets = tuple(targets)
        self.log_before = log_before
        self.log_after = log_after

        self.kwargs = dict(kwargs)

    @staticmethod
    def validate_expression(value, field):
        if not isinstance(value, (Input, Param, Global, Connected, Literal)):
            raise OperationError(
                f"Operation {field} must use Input, Param, Global, Connected, or Literal"
            )

    @property
    def optional_inputs(self):
        optional = set()
        required = set()
        for value in (*self.args, *self.kwargs.values()):
            if isinstance(value, Input):
                if value.default is _MISSING:
                    required.add(value.name)
                else:
                    optional.add(value.name)
        return optional - required

    @staticmethod
    def variable(name, context):
        if not isinstance(name, str) or not name.isidentifier() or keyword.iskeyword(name):
            raise OperationError(f"Invalid generated variable name: {name!r}")
        return ast.Name(id=name, ctx=context)

    @classmethod
    def literal(cls, value):
        if value is None or isinstance(value, (bool, int, float, complex, str, bytes)):
            return ast.Constant(value=value)
        if isinstance(value, list):
            return ast.List(
                elts=[cls.literal(item) for item in value],
                ctx=ast.Load(),
            )
        if isinstance(value, tuple):
            return ast.Tuple(
                elts=[cls.literal(item) for item in value],
                ctx=ast.Load(),
            )
        if isinstance(value, dict):
            return ast.Dict(
                keys=[cls.literal(key) for key in value],
                values=[cls.literal(item) for item in value.values()],
            )
        raise OperationError(
            f"Unsupported literal value of type {type(value).__name__}"
        )

    def expression(self, value, input_vars, params):
        if isinstance(value, Input):
            if value.name in input_vars:
                return self.variable(input_vars[value.name], ast.Load())
            if value.default is not _MISSING:
                return self.literal(value.default)
            raise OperationError(f"Missing operation input port: {value.name!r}")

        if isinstance(value, Param):
            if value.name not in params:
                raise OperationError(f"Missing operation parameter: {value.name!r}")
            parameter = params[value.name]
            if value.converter is not None:
                parameter = value.converter(parameter)
            return self.literal(parameter)

        if isinstance(value, Global):
            return self.variable(value.name, ast.Load())

        if isinstance(value, Connected):
            return self.literal(value.name in input_vars)

        if isinstance(value, Literal):
            return self.literal(value.value)

        raise OperationError(f"Invalid operation expression: {value!r}")

    def generate_ast_imports(self):
        imports = [
            ast.Import(names=[ast.alias(name=self.module)])
        ]
        if self.log_before is not None or self.log_after is not None:
            imports.append(ast.Import(names=[ast.alias(name="logging")]))
        return imports

    @staticmethod
    def log_statement(message):
        return ast.Expr(
            value=ast.Call(
                func=ast.Attribute(
                    value=ast.Name(id="logging", ctx=ast.Load()),
                    attr="debug",
                    ctx=ast.Load(),
                ),
                args=[ast.Constant(value=message)],
                keywords=[],
            )
        )

    def target(self, target, output_vars):
        if isinstance(target, Discard):
            return self.variable("_", ast.Store())
        if isinstance(target, Global):
            return self.variable(target.name, ast.Store())
        if isinstance(target, Output) and target.name in output_vars:
            return self.variable(output_vars[target.name], ast.Store())
        raise OperationError(f"Invalid operation target: {target!r}")

    def generate_ast_operation(self, input_vars, output_vars, params):
        call = ast.Call(
            func=ast.parse(f"{self.module}.{self.function}", mode="eval").body,
            args=[
                self.expression(argument, input_vars, params)
                for argument in self.args
            ],
            keywords=[
                ast.keyword(
                    arg=name,
                    value=self.expression(value, input_vars, params),
                )
                for name, value in self.kwargs.items()
            ],
        )

        targets = [self.target(target, output_vars) for target in self.targets]

        statements = []
        if self.log_before is not None:
            statements.append(self.log_statement(self.log_before))

        if not targets:
            statements.append(ast.Expr(value=call))
        else:
            target = targets[0] if len(targets) == 1 else ast.Tuple(
                elts=targets,
                ctx=ast.Store(),
            )
            statements.append(ast.Assign(targets=[target], value=call))

        if self.log_after is not None:
            statements.append(self.log_statement(self.log_after))
        return statements

    def compile(self, input_vars, output_vars, params=None):
        compiled = CompiledFireForgeOperation(
            imports=self.generate_ast_imports(),
            operation=self.generate_ast_operation(
                input_vars,
                output_vars,
                params or {},
            ),
        )
        ast.fix_missing_locations(
            ast.Module(body=compiled.imports + compiled.operation, type_ignores=[])
        )
        return compiled
