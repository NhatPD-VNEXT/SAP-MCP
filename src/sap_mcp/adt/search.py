# src/sap_mcp/adt/search.py
"""Tìm object, duyệt package, và grep regex trên source."""
import re

from ..transport.errors import AdtError
from ..transport.session import AdtSession
from . import uri
from .source import get_by_uri
from .xmlutil import attrs, iter_named, localname, parse

# Trần số object cho một lần duyệt package. Mỗi subpackage là một request
# tuần tự, nên đây vừa là trần độ dài kết quả vừa là trần số vòng gọi SAP.
DEFAULT_MAX_OBJECTS = 500


def _has_source(node_type: str) -> bool:
    """Node type từ nodestructure là dạng 'CLAS/OC' — tra bảng uri.KINDS
    thay vì giữ một bản chép tay thứ hai của cùng sự thật."""
    code = (node_type or "").split("/")[0].upper()
    kind = uri.KINDS.get(code)
    return bool(kind and kind.source_path)


def search_objects(session: AdtSession, query: str,
                   max_results: int = 20) -> list[dict]:
    """Quick search theo tên/wildcard, ví dụ 'ZCL_ORDER*'."""
    resp = session.get(f"{uri.ADT}/repository/informationsystem/search",
                       params={"operation": "quickSearch", "query": query,
                               "maxResults": max_results},
                       action=f"tìm {query!r}")
    out = []
    for el in iter_named(resp.content, "objectReference"):
        a = attrs(el)
        if not a.get("name"):
            continue
        out.append({"name": a["name"], "type": a.get("type", ""),
                    "uri": a.get("uri", ""),
                    "package": a.get("packageName", ""),
                    "description": a.get("description", "")})
    return out


def parse_nodestructure(data: bytes) -> list[dict]:
    """Nội dung một package từ repository/nodestructure."""
    root = parse(data)
    if root is None:
        return []
    out = []
    for el in root.iter():
        if localname(el.tag) != "SEU_ADT_REPOSITORY_OBJ_NODE":
            continue
        fields = {localname(c.tag): (c.text or "").strip() for c in el}
        if not fields.get("OBJECT_NAME"):
            continue
        out.append({"type": fields.get("OBJECT_TYPE", ""),
                    "name": fields["OBJECT_NAME"],
                    "uri": fields.get("OBJECT_URI", ""),
                    "description": fields.get("DESCRIPTION", "")})
    return out


def list_package(session: AdtSession, package: str,
                 recursive: bool = False,
                 max_objects: int = DEFAULT_MAX_OBJECTS) -> list[dict]:
    """Object và subpackage trong một package.

    Dừng ở max_objects: recursive=True trên một package lớn vừa bắn hàng trăm
    request tuần tự, vừa trả về nhiều hơn bất kỳ agent nào đọc nổi.
    """
    limit = max(1, int(max_objects))
    result: list[dict] = []
    visited: set[str] = set()

    def fetch(pkg: str) -> None:
        pkg = pkg.upper()
        if pkg in visited or len(result) >= limit:
            return
        visited.add(pkg)
        resp = session.post(f"{uri.ADT}/repository/nodestructure",
                            accept=uri.AS_XML,
                            params={"parent_type": "DEVC/K",
                                    "parent_name": pkg,
                                    "withShortDescriptions": "true"},
                            action=f"liệt kê package {pkg}")
        subpackages = []
        for obj in parse_nodestructure(resp.content):
            if len(result) >= limit:
                return
            obj["package"] = pkg
            result.append(obj)
            if recursive and obj["type"] == "DEVC/K":
                subpackages.append(obj["name"])
        # Đi xuống SAU khi liệt kê hết tầng này: đệ quy ngay giữa vòng lặp làm
        # trần cắt mất phần còn lại của chính package đang đọc, và kết quả phụ
        # thuộc vào thứ tự SAP trả về.
        for child in subpackages:
            fetch(child)

    fetch(package)
    return result


def grep_source(name: str, source: str, pattern: str,
                ignore_case: bool = False) -> list[dict]:
    """Khớp regex trên một source, trả {name, line, text}."""
    try:
        rx = re.compile(pattern, re.IGNORECASE if ignore_case else 0)
    except re.error as e:
        raise ValueError(f"regex {pattern!r} không hợp lệ: {e}") from e
    out = []
    for idx, line in enumerate(source.splitlines(), start=1):
        if rx.search(line):
            out.append({"name": name, "line": idx, "text": line.strip()})
    return out


def _name_from_uri(object_uri: str) -> str:
    return object_uri.split("?")[0].rstrip("/").split("/source")[0] \
        .rstrip("/").rsplit("/", 1)[-1].upper()


def grep_objects(session: AdtSession, uris: list[str], pattern: str,
                 ignore_case: bool = False) -> list[dict]:
    """Grep nhiều object theo ADT URI. Object đọc không được thì bỏ qua."""
    hits: list[dict] = []
    for object_uri in uris:
        try:
            source = get_by_uri(session, object_uri)
        except AdtError:
            continue
        hits.extend(grep_source(_name_from_uri(object_uri), source, pattern,
                                ignore_case))
    return hits


def grep_package(session: AdtSession, package: str, pattern: str,
                 recursive: bool = False, ignore_case: bool = False,
                 max_objects: int = 100) -> list[dict]:
    """Grep mọi object có source trong một package.

    Hai trần chồng nhau: duyệt tối đa DEFAULT_MAX_OBJECTS node, rồi grep tối
    đa max_objects object CÓ SOURCE trong số đó. Package to hơn trần thứ nhất
    thì grep không phủ hết — hỏi từng subpackage.
    """
    objects = [o for o in list_package(session, package, recursive,
                                       DEFAULT_MAX_OBJECTS)
               if o["uri"] and _has_source(o["type"])]
    return grep_objects(session, [o["uri"] for o in objects[:max_objects]],
                        pattern, ignore_case)


def function_group(session: AdtSession, group: str) -> list[dict]:
    """Function module trong một function group."""
    resp = session.post(f"{uri.ADT}/repository/nodestructure",
                        accept=uri.AS_XML,
                        params={"parent_type": "FUGR/F",
                                "parent_name": group.upper(),
                                "withShortDescriptions": "true"},
                        action=f"liệt kê function group {group.upper()}")
    return parse_nodestructure(resp.content)
