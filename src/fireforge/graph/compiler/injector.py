import ast
from pathlib import Path

class InjectionError(Exception):
    pass

class ASTInjector(ast.NodeTransformer):
    def __init__(self, injections, replacements=None):
        self.injections = {
            marker: self.normalize_injection(injection)
            for marker, injection in injections.items()
        }
        
        self.replacements = replacements or {}
        self.injected = set()

    @staticmethod
    def normalize_injection(injection):
        if isinstance(injection, str):
            return ast.parse(injection).body
        if isinstance(injection, ast.Module):
            return injection.body
        if isinstance(injection, ast.stmt):
            return [injection]

        try:
            statements = list(injection)
        except TypeError as error:
            raise InjectionError(
                "Injection must be Python source or AST statements"
            ) from error

        return statements

    def visit_Expr(self, node):
        if isinstance(node.value, ast.Name) and node.value.id in self.injections:
            marker = node.value.id
            self.injected.add(marker)
            return self.injections[marker]
        return self.generic_visit(node)

    def visit_ClassDef(self, node):
        if node.name in self.replacements:
            node.name = self.replacements[node.name]
        return self.generic_visit(node)

    def visit_Name(self, node):
        if node.id in self.replacements:
            return ast.copy_location(ast.Constant(self.replacements[node.id]), node)
        return node

class Injector:
    def __init__(self, template_path, injection, replacements=None):
        self.template_path = Path(template_path)
        self.injection = injection
        self.replacements = replacements

    def get_contents(self):
        template_content = self.template_path.read_text()
        
        if isinstance(self.injection, dict):
            return template_content, self.injection
        if isinstance(self.injection, (str, Path)):
            injection = Path(self.injection).read_text()
        else:
            injection = self.injection
            
        return template_content, {'INJECTION_MARKER': injection}

    def inject(self):
        template_content, injections = self.get_contents()
        tree = ast.parse(template_content)
        injector = ASTInjector(injections, self.replacements)
        modified_tree = injector.visit(tree)

        missing_markers = set(injections) - injector.injected
        if missing_markers:
            markers = ', '.join(sorted(missing_markers))
            raise InjectionError(f'Injection marker(s) not found in template: {markers}')

        ast.fix_missing_locations(modified_tree)
        self.template_path.write_text(ast.unparse(modified_tree) + '\n')
