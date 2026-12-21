from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

_DEFAULT_SCAN_ROOTS = (
    Path(__file__).resolve().parents[1],  # .../src (repo: packages/core/backend/src; container: /app/src)
    Path('/app/src'),
)


def _candidate_roots() -> list[Path]:
    roots: list[Path] = []
    for root in _DEFAULT_SCAN_ROOTS:
        try:
            if root.exists() and root.is_dir():
                resolved = root.resolve()
                if resolved not in roots:
                    roots.append(resolved)
        except Exception:
            continue
    # fallback: walk up from this file to find a "src" dir containing vninvest_core
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == 'src' and (parent / 'vninvest_core').is_dir():
            resolved = parent.resolve()
            if resolved not in roots:
                roots.insert(0, resolved)
            break
    return roots


def _decorator_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _decorator_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    if isinstance(node, ast.Call):
        return _decorator_name(node.func)
    return None


def _is_task_decorator(node: ast.AST) -> bool:
    name = _decorator_name(node) or ''
    return name in {'shared_task', 'app.task'} or name.endswith('.shared_task') or name.endswith('.task')


def _task_name_from_decorator(node: ast.AST, module: str, func_name: str) -> str:
    if isinstance(node, ast.Call):
        for kw in node.keywords:
            if kw.arg == 'name' and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                return kw.value.value
    return f"{module}.{func_name}"


def _queue_from_decorator(node: ast.AST) -> str | None:
    if not isinstance(node, ast.Call):
        return None
    for kw in node.keywords:
        if kw.arg == 'queue' and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
            return kw.value.value
    return None


def _module_name_for(path: Path, root: Path) -> str:
    rel = path.resolve().relative_to(root.resolve())
    parts = list(rel.with_suffix('').parts)
    if parts and parts[-1] == '__init__':
        parts = parts[:-1]
    return '.'.join(parts)


def scan_task_inventory(roots: list[Path] | None = None) -> list[dict[str, Any]]:
    scan_roots = roots or _candidate_roots()
    seen: set[tuple[str, str, int]] = set()
    items: list[dict[str, Any]] = []
    for root in scan_roots:
        for path in sorted(root.rglob('*.py')):
            # skip migrations and __pycache__
            if 'migrations' in path.parts or '__pycache__' in path.parts:
                continue
            try:
                source = path.read_text(encoding='utf-8-sig')
                tree = ast.parse(source, filename=str(path))
            except Exception:
                continue
            module = _module_name_for(path, root)
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for dec in node.decorator_list:
                    if not _is_task_decorator(dec):
                        continue
                    task_name = _task_name_from_decorator(dec, module, node.name)
                    key = (task_name, module, int(node.lineno))
                    if key in seen:
                        continue
                    seen.add(key)
                    item: dict[str, Any] = {
                        'task': task_name,
                        'module': module,
                        'line': int(node.lineno),
                    }
                    q = _queue_from_decorator(dec)
                    if q:
                        item['queue'] = q
                    items.append(item)
    items.sort(key=lambda x: (x['task'], x['module'], x['line']))
    return items


def inventory_as_json(roots: list[Path] | None = None) -> str:
    return json.dumps(scan_task_inventory(roots), ensure_ascii=False, indent=2)


def main(argv: list[str] | None = None) -> int:
    items = scan_task_inventory()
    print(inventory_as_json())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
