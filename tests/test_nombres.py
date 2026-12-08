"""Fase 10: un nombre definido dos veces en el mismo fichero tapa al primero sin avisar
(5-dic: la lista SPLITS tapó al diccionario de splits; antes, comprobaciones fase5/fase6 repetidas)."""
import ast
import collections
import glob
import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_sin_nombres_repetidos_en_scripts():
    malos = []
    for f in sorted(glob.glob(os.path.join(RAIZ, "scripts", "*.py"))):
        c = collections.defaultdict(list)
        for n in ast.parse(open(f, encoding="utf-8").read()).body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                c[n.name].append(n.lineno)
            elif isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        c[t.id].append(n.lineno)
            elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                c[n.target.id].append(n.lineno)
        malos += [f"{os.path.basename(f)}: {k} en líneas {v}" for k, v in c.items() if len(v) > 1]
    assert not malos, "Nombres definidos dos veces: " + "; ".join(malos)


def test_sin_funciones_repetidas_en_assets():
    malos = []
    for f in sorted(glob.glob(os.path.join(RAIZ, "assets", "*.js"))):
        nombres = re.findall(r"^(?:async )?function ([A-Za-z0-9_$]+)", open(f, encoding="utf-8").read(), re.M)
        malos += [f"{os.path.basename(f)}: {k}" for k, n in collections.Counter(nombres).items() if n > 1]
    assert not malos, "Funciones repetidas: " + "; ".join(malos)
