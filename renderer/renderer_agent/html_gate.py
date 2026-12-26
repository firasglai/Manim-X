"""Mandatory parser-based H2 policy. Authored HTML/JS is never evaluated here."""
from __future__ import annotations

import hashlib
import importlib.metadata
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any
from uuid import uuid4

from renderer_agent.html_runtime import PACKAGE_PINS

POLICY_VERSION = "evs-html-policy-1"
# A restricted drawing API, rather than access to the runtime's DOM/HTML helpers.
DRAWING_API = frozenset("G path T F R E TX texGraphic texPart M chip tokens layRow collapse io out back lin tw prog show hide draw pop pulse stream mix soft camera scene X num reset tick dot arrow panel retire header fx fxp finishFx pulseFx shakeFx floatText TF boot".split())
RUNTIME_NAMES = DRAWING_API | frozenset("ENGINE S P COL W H SCREEN AXIS Y0 HOLD SCORE SND progress render evalTo seek seekInto start setPlaying setSpeed mk st rich card $ h bookSetting seeking captions finishCard".split())
FORBIDDEN = frozenset("window document globalThis self top parent opener frames navigator location history localStorage sessionStorage indexedDB caches cookieStore fetch XMLHttpRequest WebSocket EventSource Worker SharedWorker ServiceWorker importScripts eval Function AsyncFunction GeneratorFunction setTimeout setInterval requestAnimationFrame requestIdleCallback Date performance crypto Audio Image URL Promise Reflect Proxy Object JSON console WebAssembly Atomics SharedArrayBuffer".split())
METHODS = frozenset("map forEach reduce filter slice concat join includes indexOf toFixed toString setAttribute".split())
MATH_METHODS = frozenset("abs acos acosh asin asinh atan atan2 atanh ceil cos cosh exp floor hypot log log10 log2 max min pow round sign sin sinh sqrt tan tanh trunc".split())
NODES = frozenset("Program VariableDeclaration VariableDeclarator Identifier Literal ArrayExpression ObjectExpression Property ArrowFunctionExpression FunctionExpression FunctionDeclaration BlockStatement ExpressionStatement CallExpression MemberExpression BinaryExpression LogicalExpression UnaryExpression ConditionalExpression ReturnStatement IfStatement EmptyStatement SpreadElement ArrayPattern ObjectPattern RestElement TemplateLiteral TemplateElement".split())
TAGS = frozenset("html head body meta title link script style div span p img svg g path rect circle line text".split())
CSS_FUNCTIONS = frozenset("url var calc min max clamp rgb rgba hsl hsla linear-gradient radial-gradient translate translateX translateY scale scaleX scaleY rotate matrix".lower().split())
SCENE_DATA_ATTRIBUTES = {"type": "application/json", "id": "evs-scene"}


class _ScriptLines(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lines = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and not dict(attrs).get("src") and dict(attrs) != SCENE_DATA_ATTRIBUTES:
            self.lines.append(self.getpos()[0] - 1)


@dataclass(frozen=True)
class HtmlGateResult:
    document: dict[str, Any]

    @property
    def blocked(self) -> bool:
        return self.document["status"] == "blocked"


def run_html_gate(source: str, scene_id: str, renderer: dict[str, Any], resources: list[dict] | None = None) -> HtmlGateResult:
    findings: list[dict] = []
    complete = True
    reason = None
    approved = {item["path"] for item in (resources or [])}

    def finding(rule, message, line=1, column=1):
        item = {"ruleId": rule, "severity": "blocking", "message": message[:2000], "line": max(1, line), "column": max(1, column)}
        if item not in findings:
            findings.append(item)

    def css(text):
        stylesheet = tinycss2.parse_stylesheet(text, skip_whitespace=True, skip_comments=True)
        def tokens(items):
            for token in items:
                if token.type == "error":
                    finding("HTML_PARSE_ERROR", "CSS parsing failed", token.source_line, token.source_column)
                if token.type == "at-rule" and token.lower_at_keyword not in {"font-face", "media", "supports"}:
                    finding("HTML_UNSUPPORTED_SYNTAX", "CSS imports, clocks and unsupported at-rules are forbidden", token.source_line, token.source_column)
                if token.type == "url" and token.value not in approved:
                    finding("HTML_UNAPPROVED_RESOURCE", "CSS resource is outside the approved manifest", token.source_line, token.source_column)
                if token.type == "function" and token.lower_name == "url":
                    values = [t for t in token.arguments if t.type not in {"whitespace", "comment"}]
                    if len(values) != 1 or values[0].type != "string" or values[0].value not in approved:
                        finding("HTML_UNAPPROVED_RESOURCE", "CSS URL must name one approved resource", token.source_line, token.source_column)
                if token.type == "function" and token.lower_name not in CSS_FUNCTIONS:
                    finding("HTML_UNSUPPORTED_SYNTAX", "Unsupported authored CSS function", token.source_line, token.source_column)
                if token.type == "ident" and re.search(r"(?:^|-)(?:animation|transition|behavior|binding)", token.value.lower()):
                    finding("HTML_UNSUPPORTED_SYNTAX", "Authored CSS clocks and bindings are forbidden", token.source_line, token.source_column)
                for attr in ("prelude", "content", "arguments"):
                    nested = getattr(token, attr, None)
                    if isinstance(nested, list):
                        tokens(nested)
        tokens(stylesheet)

    def js(text, line_offset):
        nonlocal complete, reason
        try:
            tree = esprima.parseScript(text, {"loc": True, "tolerant": False}).toDict()
        except Exception:
            complete, reason = False, "JavaScript parser could not analyze the complete script"
            finding("HTML_PARSE_ERROR", reason, line_offset + 1)
            return
        callable_: set[str] = set()
        def names(pattern):
            if not isinstance(pattern, dict):
                return set()
            if pattern.get("type") == "Identifier":
                return {pattern["name"]}
            if pattern.get("type") == "ArrayPattern":
                return set().union(*(names(p) for p in pattern["elements"]), set())
            if pattern.get("type") == "ObjectPattern":
                return set().union(*(names(p.get("value", p.get("argument"))) for p in pattern["properties"]), set())
            if pattern.get("type") == "RestElement":
                return names(pattern["argument"])
            return set()

        globals_ = DRAWING_API | frozenset("S COL SCREEN AXIS Y0 SW SH W H HOLD Math undefined".split())
        def scoped(node, scopes):
            if not isinstance(node, dict) or "type" not in node:
                return
            kind = node["type"]
            if kind in {"Program", "BlockStatement"}:
                bindings = set()
                for statement in node["body"]:
                    if statement["type"] == "VariableDeclaration":
                        for declaration in statement["declarations"]:
                            bindings.update(names(declaration["id"]))
                    elif statement["type"] == "FunctionDeclaration":
                        bindings.update(names(statement["id"]))
                for statement in node["body"]:
                    scoped(statement, scopes + [bindings])
                return
            if kind in {"ArrowFunctionExpression", "FunctionExpression", "FunctionDeclaration"}:
                bindings = names(node.get("id"))
                for param in node["params"]:
                    bindings.update(names(param))
                scoped(node["body"], scopes + [bindings])
                return
            if kind == "VariableDeclarator":
                scoped(node.get("init"), scopes)
                return
            if kind == "Identifier":
                if node["name"] not in globals_ and not any(node["name"] in scope for scope in scopes):
                    finding("HTML_FORBIDDEN_API", f"Identifier is outside the authored API: {node['name']}", node["loc"]["start"]["line"] + line_offset)
                return
            if kind == "MemberExpression":
                scoped(node["object"], scopes)
                if node.get("computed"):
                    scoped(node["property"], scopes)
                return
            if kind == "Property":
                scoped(node["value"], scopes)
                if node.get("computed"):
                    scoped(node["key"], scopes)
                return
            for key, value in node.items():
                if key == "loc":
                    continue
                if isinstance(value, dict):
                    scoped(value, scopes)
                elif isinstance(value, list):
                    for child in value:
                        scoped(child, scopes)
        scoped(tree, [])
        nodes = []
        pending = [tree]
        while pending:
            node = pending.pop()
            if not isinstance(node, dict):
                continue
            nodes.append(node)
            if len(nodes) > 50000:
                complete, reason = False, "JavaScript exceeds the supported analysis budget"
                finding("HTML_UNSUPPORTED_SYNTAX", reason)
                return
            if node.get("type") == "VariableDeclarator" and node.get("id", {}).get("type") == "Identifier":
                name = node["id"]["name"]
                if (node.get("init") or {}).get("type") in {"ArrowFunctionExpression", "FunctionExpression"}:
                    callable_.add(name)
                if name in RUNTIME_NAMES:
                    finding("HTML_RESERVED_NAME", f"Authored declaration replaces runtime name: {name}", node["loc"]["start"]["line"])
            if node.get("type") == "FunctionDeclaration" and node.get("id"):
                callable_.add(node["id"]["name"])
                if node["id"]["name"] in RUNTIME_NAMES:
                    finding("HTML_RESERVED_NAME", "Authored function replaces a runtime name", node["loc"]["start"]["line"])
            for value in node.values():
                if isinstance(value, dict):
                    pending.append(value)
                elif isinstance(value, list):
                    pending.extend(item for item in value if isinstance(item, dict))
        for node in nodes:
            kind = node.get("type")
            if not kind:
                continue  # loc/source-position metadata
            line, col = node["loc"]["start"]["line"] + line_offset, node["loc"]["start"]["column"] + 1
            if kind not in NODES:
                finding("HTML_UNSUPPORTED_SYNTAX", f"Unsupported JavaScript construct: {kind}", line, col)
            if kind == "Identifier" and (node["name"] in FORBIDDEN or node["name"].startswith("__")):
                finding("HTML_FORBIDDEN_API", f"Forbidden authored identifier: {node['name']}", line, col)
            if kind == "Property" and (node.get("computed") or node.get("kind") != "init" or node.get("method")):
                finding("HTML_UNSUPPORTED_SYNTAX", "Computed properties, accessors and methods are unsupported", line, col)
            if kind in {"Property", "MemberExpression"}:
                prop = node.get("key", node.get("property", {}))
                key = prop.get("name", prop.get("value", ""))
                if isinstance(key, str) and (key in FORBIDDEN or key.startswith("__") or key in {"constructor", "prototype", "ownerDocument", "defaultView", "innerHTML", "outerHTML", "srcdoc", "href", "src", "a_href", "a_src", "ask", "audio"} or key.lower().startswith("on")):
                    finding("HTML_FORBIDDEN_API", f"Forbidden property: {key}", line, col)
                if kind == "MemberExpression" and node.get("computed") and not (prop.get("type") == "Literal" and type(key) is int and key >= 0):
                    finding("HTML_UNSUPPORTED_SYNTAX", "Dynamic property lookup is unsupported", line, col)
            if kind == "CallExpression":
                callee = node["callee"]
                if callee["type"] == "Identifier":
                    if callee["name"] not in DRAWING_API | callable_:
                        finding("HTML_FORBIDDEN_API", "Call is outside the approved drawing API", line, col)
                elif callee["type"] == "MemberExpression" and not callee.get("computed"):
                    name = callee["property"].get("name")
                    is_math = callee["object"].get("name") == "Math"
                    if name not in (MATH_METHODS if is_math else METHODS):
                        finding("HTML_FORBIDDEN_API", "Method is outside the authored API", line, col)
                    if name == "setAttribute" and (not node["arguments"] or node["arguments"][0].get("value") != "data-evs-id"):
                        finding("HTML_FORBIDDEN_API", "Only semantic data-evs-id attributes may be set", line, col)
                else:
                    finding("HTML_UNSUPPORTED_SYNTAX", "Dynamic call targets are unsupported", line, col)
            if kind == "Literal" and isinstance(node.get("value"), str):
                value = node["value"].lower()
                if re.search(r"url\s*\(|javascript:|\\(?:href|url|includegraphics)\b", value):
                    finding("HTML_UNAPPROVED_RESOURCE", "Dynamic URL-bearing strings are unsupported", line, col)

    try:
        for package in ("html5lib", "tinycss2", "esprima"):
            if importlib.metadata.version(package) != PACKAGE_PINS[package]:
                raise ValueError("Required parser pin mismatch")
        import html5lib
        import tinycss2
        import esprima
        if not isinstance(source, str) or len(source.encode("utf-8")) > 1024 * 1024:
            raise ValueError("HTML source is missing or exceeds the analysis budget")
        parser = html5lib.HTMLParser(namespaceHTMLElements=False)
        document = parser.parse(source)
        lines = _ScriptLines()
        lines.feed(source)
        if parser.errors:
            complete, reason = False, "HTML parser reported malformed or unsupported markup"
            finding("HTML_PARSE_ERROR", reason)
        scripts = data_blocks = 0
        for element in document.iter():
            tag = element.tag.rsplit("}", 1)[-1] if isinstance(element.tag, str) else ""
            if tag not in TAGS:
                finding("HTML_UNSUPPORTED_SYNTAX", f"Unsupported authored HTML element: {tag}")
            if tag == "script" and element.attrib == SCENE_DATA_ATTRIBUTES:
                # This exact MIME type is inert in Chromium. The manifest builder
                # parses its contents as data, and any separate script still
                # passes through the one-script limit and JS policy below.
                data_blocks += 1
                if data_blocks > 1:
                    finding("HTML_UNSUPPORTED_SYNTAX", "Only one evs-scene data block is supported")
                continue
            for name, value in element.attrib.items():
                name = name.rsplit("}", 1)[-1]
                if name.lower().startswith("on") or name in {"srcdoc", "http-equiv", "srcset", "formaction", "action", "xmlns"}:
                    finding("HTML_FORBIDDEN_API", f"Forbidden authored HTML attribute: {name}")
                if name == "style":
                    css("* {" + value + "}")
                if name in {"src", "href"}:
                    trusted = (tag == "script" and value in {"runtime/engine.js", "runtime/mathjax.js", "runtime/math.js"}) or (tag == "link" and value == "runtime/engine.css")
                    if not trusted and (tag in {"script", "link"} or value not in approved):
                        finding("HTML_UNAPPROVED_RESOURCE", "HTML URL is outside the approved runtime/resources")
                if tag == "script" and name not in {"src", "type"}:
                    finding("HTML_UNSUPPORTED_SYNTAX", "Unsupported script attribute")
            if tag == "script":
                if element.get("type", "text/javascript") not in {"text/javascript", "application/javascript"}:
                    finding("HTML_UNSUPPORTED_SYNTAX", "Only classic authored scripts are supported")
                if element.get("src") and element.text and element.text.strip():
                    finding("HTML_UNSUPPORTED_SYNTAX", "A script cannot combine external and inline source")
                if not element.get("src"):
                    scripts += 1
                    js(element.text or "", lines.lines[scripts - 1] if len(lines.lines) >= scripts else 0)
            elif tag == "style":
                css(element.text or "")
        if scripts != 1:
            finding("HTML_UNSUPPORTED_SYNTAX", "Exactly one inline authored script is required")
    except Exception:
        complete, reason = False, "Required HTML/CSS/JavaScript parser is unavailable or failed"
        finding("HTML_PARSE_ERROR", reason)
    return HtmlGateResult({"schemaVersion": 3, "checkRunId": f"check_{uuid4().hex}",
        "codeHash": hashlib.sha256(source.encode("utf-8")).hexdigest() if isinstance(source, str) else "0" * 64,
        "sceneId": scene_id, "engineKind": "html", "entryPoint": "BEATS", "renderer": renderer,
        "status": "blocked" if findings or not complete else "passed",
        "analysis": {"state": "complete" if complete else "incomplete", "parserName": "html5lib+tinycss2+esprima",
                     "parserVersion": "1.1+1.4.0+4.0.1", "reason": reason},
        "findings": findings, "createdAt": datetime.now(timezone.utc).isoformat()})
