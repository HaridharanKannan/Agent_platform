"""
ANSA / Sphinx Python API HTML documentation parser.

Parses Sphinx-generated HTML files (pydata-sphinx-theme or classic theme)
and extracts every function / method definition into a structured ToolSpec.

This file is the platform-local copy of the parser originally developed in
MCP_ANSA/dynamic_tools/doc_parser.py.  It is used exclusively by
``rag.collection_manager.ingest_html_docs_folder()`` when indexing API
documentation HTML files (e.g. ANSA Python API docs).

For generic HTML pages (guides, wikis, readmes) use
``rag.html_doc_parser.parse_html_to_text()`` instead — it uses a
content-extraction approach rather than API-symbol matching.

Supported HTML structure (pydata-sphinx-theme):
    <dl class="py function">
      <dt class="sig sig-object py" id="ansa.module.FunctionName">
        <span class="sig-name descname">FunctionName</span>
        <em class="sig-param">param: type</em> ...
        <span class="sig-return-typehint">ReturnType</span>
      </dt>
      <dd>
        description text / line-block
        <dl class="field-list"> Parameters / Returns sections </dl>
        <div class="highlight"> example code </div>
      </dd>
    </dl>
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup, Tag


def _split_camel(name: str) -> str:
    """Split a CamelCase or mixedCase identifier into space-separated words.

    Examples:
        InputPamcrash  → 'Input Pamcrash'
        masterOverlap  → 'master Overlap'
        CollectEntities → 'Collect Entities'
        readPAMCrash   → 'read PAM Crash'
    """
    # Insert a space before any uppercase letter that follows a lowercase letter
    # or before an uppercase letter that is followed by a lowercase letter (handles acronyms)
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", name)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
    return s.strip()


# ── Data models ────────────────────────────────────────────────────────────────

@dataclass
class ParamSpec:
    name: str
    type_hint: str = ""
    optional: bool = False
    description: str = ""


@dataclass
class ToolSpec:
    tool_id: str            # e.g. "ansa.base.CollectEntities"  (from HTML id attr)
    module: str             # "base" / "base.checks.geometry" / "" for root
    function_name: str      # "CollectEntities"
    description: str
    parameters: list[ParamSpec] = field(default_factory=list)
    return_type: str = ""
    return_description: str = ""
    example_code: str = ""
    ansa_api_signature: str = ""

    def to_dict(self) -> dict:
        return {
            "tool_id":           self.tool_id,
            "module":            self.module,
            "function_name":     self.function_name,
            "description":       self.description,
            "parameters": [
                {
                    "name":        p.name,
                    "type":        p.type_hint,
                    "optional":    p.optional,
                    "description": p.description,
                }
                for p in self.parameters
            ],
            "return_type":        self.return_type,
            "return_description": self.return_description,
            "example_code":       self.example_code,
            "ansa_api_signature": self.ansa_api_signature,
            "embedding_text":     self._embedding_text(),
        }

    def _embedding_text(self) -> str:
        """Rich text blob used as the ChromaDB document for similarity search.

        Includes multiple surface forms of the function name so that embedding
        models can match camelCase API names against natural-language queries:
          - original camelCase:   InputPamcrash
          - space-split words:    Input Pamcrash        ← query "input pamcrash" hits this
          - lowercase:            inputpamcrash         ← query "inputpamcrash" hits this
          - fully-qualified name: ansa.base.InputPamcrash
        """
        fn_split = _split_camel(self.function_name)   # "Input Pamcrash"
        fn_lower = self.function_name.lower()          # "inputpamcrash"

        if self.module:
            qualified = f"ansa.{self.module}.{self.function_name}"
        else:
            qualified = f"ansa.{self.function_name}"

        # Name variants first — highest discriminative signal for the model
        parts = [
            self.function_name,   # InputPamcrash
            fn_split,             # Input Pamcrash
            fn_lower,             # inputpamcrash
            qualified,            # ansa.base.InputPamcrash
        ]

        if self.description:
            parts.append(self.description)
        if self.parameters:
            param_text = " ".join(
                f"{p.name} {p.description}".strip()
                for p in self.parameters
            )
            if param_text.strip():
                parts.append(param_text)
        if self.return_description:
            parts.append(f"returns {self.return_description}")
        return " | ".join(p for p in parts if p)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _module_from_filename(filename: str) -> str:
    """Derive the ANSA submodule path from an HTML filename.

    "ansa.html"                        -> ""
    "ansa.base.html"                   -> "base"
    "ansa.base.checks.geometry.html"   -> "base.checks.geometry"
    "ansa.spdrm.process.html"          -> "spdrm.process"
    """
    stem = Path(filename).stem          # e.g. "ansa.base.checks.geometry"
    if stem == "ansa":
        return ""
    if stem.startswith("ansa."):
        return stem[5:]                 # strip leading "ansa."
    return stem


def _clean(element) -> str:
    """Return stripped, single-space collapsed text from a BS4 element."""
    if element is None:
        return ""
    return re.sub(r"\s+", " ", element.get_text(separator=" ", strip=True)).strip()


def _parse_sig_param(em: Tag) -> ParamSpec:
    """Parse one <em class="sig-param"> element.

    Raw text examples:
      "deck:str|None=None"           -> name="deck",  type="str|None",  optional=True
      "entities:Iterable[Entity]"    -> name="entities", type="Iterable[Entity]"
      "length:float"                 -> name="length", type="float"
      "*args"                        -> name="*args", optional=True
    """
    raw = em.get_text(separator="", strip=True)

    # Variadic / keyword-only separators — skip
    if raw in ("*", "/", "**kwargs"):
        return ParamSpec(name="", type_hint="", optional=True)

    if ":" in raw:
        name_part, rest = raw.split(":", 1)
    else:
        name_part, rest = raw, ""

    name     = name_part.strip().lstrip("*")
    optional = False
    type_hint= ""

    if rest:
        if "=" in rest:
            type_part, _ = rest.split("=", 1)
            optional = True
        else:
            type_part = rest
        type_hint = type_part.strip()
        if "None" in type_hint:
            optional = True

    return ParamSpec(name=name, type_hint=type_hint, optional=optional)


def _parse_field_list(dd: Tag) -> tuple[dict[str, str], str, str]:
    """Extract param descriptions and return info from the field-list block.

    Returns:
        (param_descriptions_dict, return_type, return_description)
    """
    params_desc: dict[str, str] = {}
    return_type = ""
    return_desc = ""

    field_list = dd.find("dl", class_="field-list")
    if not field_list:
        return params_desc, return_type, return_desc

    dts = field_list.find_all("dt", recursive=False)
    dds = field_list.find_all("dd", recursive=False)

    for dt, dd_item in zip(dts, dds):
        section = dt.get_text(strip=True).lower().rstrip(":")

        if "parameter" in section:
            inner = dd_item.find("dl")
            if inner:
                for idt, idd in zip(
                    inner.find_all("dt", recursive=False),
                    inner.find_all("dd", recursive=False),
                ):
                    pname = idt.get_text(strip=True).split(":")[0].strip()
                    strong = idt.find("strong")
                    if strong:
                        pname = strong.get_text(strip=True)
                    params_desc[pname] = _clean(idd)

        elif "return" in section:
            inner = dd_item.find("dl")
            if inner:
                type_dts = inner.find_all("dt", recursive=False)
                type_dds = inner.find_all("dd", recursive=False)
                if type_dts:
                    return_type = _clean(type_dts[0])
                if type_dds:
                    return_desc = _clean(type_dds[0])
            else:
                return_desc = _clean(dd_item)

    return params_desc, return_type, return_desc


def _description_from_dd(dd: Tag) -> str:
    """Extract the first human-readable description paragraph from a <dd> element."""
    lb = dd.find("div", class_="line-block")
    if lb:
        text = _clean(lb)
        if text:
            return text

    for child in dd.children:
        if not isinstance(child, Tag):
            continue
        classes    = child.get("class") or []
        class_str  = " ".join(classes)
        if "field-list" in class_str or "admonition" in class_str or "highlight" in class_str:
            break
        if child.name in ("p", "div"):
            text = _clean(child)
            if text:
                return text

    return ""


# ── Main parser ────────────────────────────────────────────────────────────────

def parse_html_file(html_path: Path) -> list[ToolSpec]:
    """Parse one Sphinx HTML API doc file and return all ToolSpec objects.

    Only matches ``dl.py.function`` and ``dl.py.method`` elements — skips
    classes, attributes, and any non-API content.  Returns an empty list for
    HTML files that contain no Sphinx API definitions.

    The file stem is used to derive the module name
    (e.g. ``ansa.base.html`` -> module ``"base"``).
    """
    module = _module_from_filename(html_path.name)

    with open(html_path, encoding="utf-8", errors="replace") as fh:
        soup = BeautifulSoup(fh.read(), "html.parser")

    tools: list[ToolSpec] = []
    seen_ids: set[str]    = set()

    for dl in soup.find_all("dl", class_=re.compile(r"\bpy\s+(function|method)\b")):
        dt = dl.find("dt", class_=re.compile(r"\bsig-object\b"))
        if dt is None:
            continue

        tool_id: str = dt.get("id", "").strip()
        if not tool_id or tool_id in seen_ids:
            continue
        seen_ids.add(tool_id)

        fn_el = dt.find("span", class_="sig-name descname")
        if fn_el is None:
            continue
        function_name = fn_el.get_text(strip=True)

        if function_name.startswith("_"):
            continue

        sig_params: list[ParamSpec] = []
        for em in dt.find_all("em", class_="sig-param"):
            sp = _parse_sig_param(em)
            if sp.name:
                sig_params.append(sp)

        ret_el          = dt.find("span", class_="sig-return-typehint")
        return_type_sig = ret_el.get_text(strip=True) if ret_el else ""

        dd = dl.find("dd")
        if dd is None:
            description  = ""
            return_type  = return_type_sig
            return_desc  = ""
            example_code = ""
        else:
            description              = _description_from_dd(dd)
            params_desc, rt, return_desc = _parse_field_list(dd)
            return_type              = rt or return_type_sig

            for sp in sig_params:
                sp.description = params_desc.get(sp.name, "")

            code_el      = dd.find("pre")
            example_code = code_el.get_text(strip=True)[:800] if code_el else ""

        param_strs = []
        for sp in sig_params:
            s = sp.name
            if sp.type_hint:
                s += f": {sp.type_hint}"
            param_strs.append(s)
        sig_str = ", ".join(param_strs)

        if module:
            ansa_api_sig = f"ansa.{module}.{function_name}({sig_str})"
        else:
            ansa_api_sig = f"ansa.{function_name}({sig_str})"
        if return_type:
            ansa_api_sig += f" -> {return_type}"

        tools.append(ToolSpec(
            tool_id           = tool_id,
            module            = module,
            function_name     = function_name,
            description       = description,
            parameters        = sig_params,
            return_type       = return_type,
            return_description= return_desc,
            example_code      = example_code,
            ansa_api_signature= ansa_api_sig,
        ))

    return tools


def parse_all_docs(docs_dir: Path, pattern: str = "ansa*.html") -> list[ToolSpec]:
    """Parse every HTML file matching *pattern* in *docs_dir*.

    Skips the constants file (no callable functions) and any file that yields
    no ToolSpec objects.
    """
    all_tools: list[ToolSpec] = []
    for html_file in sorted(docs_dir.glob(pattern)):
        if html_file.stem == "ansa.constants":
            continue
        specs = parse_html_file(html_file)
        all_tools.extend(specs)
    return all_tools
