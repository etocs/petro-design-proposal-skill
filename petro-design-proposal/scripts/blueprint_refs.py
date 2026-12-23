"""Dependency-free blueprint reference audit."""
import re

REF_RE = re.compile(r"\[\[(fig|tab|eq):([A-Za-z0-9_\-]+)\]\]")

def crossref_report(spec):
    """Audit body/appendix definitions and authored references in render order."""
    definitions, uses, errors = {}, [], []
    block_types = {"fig": "fig", "table": "tab", "eq": "eq"}
    kind_fields = {"p": ("text",), "quote": ("text",), "bullets": ("items",),
                   "fig": ("caption", "note"), "table": ("caption", "header", "rows", "note"),
                   "callout": ("title", "text")}
    def scan(value, path):
        if isinstance(value, list):
            for i, item in enumerate(value):
                scan(item, "%s[%d]" % (path, i))
        elif isinstance(value, str):
            for match in REF_RE.finditer(value):
                uses.append((match[1], match[2], path))
            if "[[" in REF_RE.sub("", value):
                errors.append("%s: 引用语法不完整或类型不正确" % path)
    def objects(container, field, path):
        values = container.get(field, [])
        if not isinstance(values, list):
            errors.append("%s.%s: 应为数组" % (path, field))
            return
        for i, value in enumerate(values):
            here = "%s.%s[%d]" % (path, field, i)
            if isinstance(value, dict):
                yield value, here
            else:
                errors.append("%s: 应为对象" % here)
    if not isinstance(spec, dict):
        return {"targets": [], "references": 0, "errors": ["$: 应为蓝图对象"]}
    for group in ("chapters", "appendix"):
        for chap, where in objects(spec, group, "$"):
            if group == "chapters" and chap.get("appendix"):
                continue
            for parent, path in list(objects(chap, "sections", where)) + [(chap, where)]:
                for block, here in objects(parent, "blocks", path):
                    typ = block.get("type")
                    if not isinstance(typ, str):
                        errors.append("%s.type: 应为字符串" % here)
                        continue
                    if typ in block_types:
                        key = block.get("key")
                        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", key):
                            errors.append("%s.key: 缺少或无法引用的 key" % here)
                        else:
                            token = (block_types[typ], key)
                            if token in definitions:
                                errors.append("%s: %s:%s 重复，首次位于 %s" %
                                              (here, token[0], key, definitions[token]))
                            else:
                                definitions[token] = here
                    for field in kind_fields.get(typ, ()):
                        scan(block.get(field), here + "." + field)
    counts = {}
    for kind, key, where in uses:
        token = (kind, key)
        counts[token] = counts.get(token, 0) + 1
        if token not in definitions:
            errors.append("%s: 未定义的引用 [[%s:%s]]" % (where, kind, key))
    return {"targets": [{"kind": k, "key": key, "path": path,
                         "uses": counts.get((k, key), 0)} for (k, key), path in definitions.items()],
            "references": len(uses), "errors": errors}
