"""Exact bounded arithmetic; no eval or execution of model code."""
import ast
from fractions import Fraction
import operator
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}
def calculate(expression):
    if not isinstance(expression,str) or len(expression)>200: raise ValueError('Invalid expression')
    tree=ast.parse(expression.strip(),mode='eval')
    if sum(1 for _ in ast.walk(tree))>64: raise ValueError('Expression too complex')
    def visit(node):
        if isinstance(node,ast.Constant) and type(node.value) in (int,float):
            value=Fraction(str(node.value))
        elif isinstance(node,ast.UnaryOp) and type(node.op) in (ast.UAdd,ast.USub):
            value=visit(node.operand)*(1 if isinstance(node.op,ast.UAdd) else -1)
        elif isinstance(node,ast.BinOp) and type(node.op) in OPS:
            value=OPS[type(node.op)](visit(node.left),visit(node.right))
        else: raise ValueError('Unsupported arithmetic')
        if max(value.numerator.bit_length(),value.denominator.bit_length())>256: raise ValueError('Result too large')
        return value
    return str(visit(tree.body))
