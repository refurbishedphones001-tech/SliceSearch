"""Offline regression checks for the public-source Practice adapter."""

from unittest.mock import patch
import flame as f


def invoke(action, **kw):
    return f.call(action, {"contract": "agent-search/1", **kw})


def test_roundtrip():
    url = "https://www.iana.org/assignments/character-sets/character-sets.xhtml"
    doc = (
        b"<html><title>Registry</title><table><tr><th>Assignment</th><th>Identifier</th></tr>"
        + b"".join(
            f"<tr><td>Resource {i}</td><td>{1000+i}</td></tr>".encode()
            for i in range(20)
        )
        + b"</table></html>"
    )
    with patch.object(f, "fetch", return_value=doc):
        q = "IANA character sets Resource 17"
        assert invoke("find", query=q)["results"][0]["url"] == url
        res = invoke("inspect", url=url, query=q)
        first = res["outline"][0]
        opened = invoke("open", url=url, slice_id=first["slice_id"])
        assert "Resource 17 | 1017" in opened["content"]
        assert "Assignment | Identifier" in opened["content"]
        assert len(f.enc.encode_ordinary(opened["content"])) == first["tokens"]
        assert opened["kind"] == "table"
        assert "error" in invoke("open", url=url, slice_id="unknown")
    assert "error" in invoke("inspect", url="https://localhost/", query=q)
    assert "error" in invoke("find", query=q, account={"cookie": "test"})
    assert "error" in invoke(
        "find", query=q, source={"search_url": "https://example.com/"}
    )
    assert f.routes("RFC 9111 caching", "")[0][0].endswith("/rfc9111.html")
    assert (
        f.routes("AWS Lambda", "finance")[0] != f.routes("AWS Lambda", "engineering")[0]
    )


def test_source_extraction():
    url = "https://www.rfc-editor.org/rfc/rfc1234.html"
    with patch.object(
        f,
        "fetch",
        return_value=b"<html><p>EXAMPLE_LIMIT is mentioned elsewhere in this document.</p><dl><dt>EXAMPLE_LIMIT</dt><dd>The initial value is 15. Invalid settings trigger RANGE_ERROR.</dd></dl></html>",
    ):
        hit = invoke("inspect", url=url, query="EXAMPLE_LIMIT definition")["outline"][0]
        body = invoke("open", url=url, slice_id=hit["slice_id"])["content"]
        assert "RANGE_ERROR" in body and "elsewhere" not in body
    endpoint = "https://library.sites.hack.produck.dev/search"
    with patch.object(
        f,
        "fetch",
        return_value=b'<a href="https://example.org/">Outside</a><a href="/a">Pricing</a><a href="/b">Engineering guide</a>',
    ):
        results = invoke(
            "find", query="hosting", role="engineering", source={"search_url": endpoint}
        )["results"]
        assert len(results) == 2 and results[0]["url"].endswith("/b")
    url = "https://supreme.justia.com/cases/federal/us/123/456/"
    with patch.object(
        f,
        "fetch",
        return_value=b'<html><p>Commentary about the case appears here.</p><div id="tab-opinion-42">The disputed clause does not apply to this agreement.</div></html>',
    ):
        assert f.parse(url) == [
            (
                "section",
                "Opinion",
                "The disputed clause does not apply to this agreement.",
            )
        ]


def test_fiscal_year():
    url = "https://www.sec.gov/example/ibm-test.htm"

    def table(year, amount):
        return f"<table><tr><td>In millions</td></tr><tr><td>December 31</td><td>{year}</td></tr><tr><td>Assets</td></tr><tr><td>Property and equipment</td><td>{amount}</td></tr><tr><td>Equipment</td><td>105</td></tr></table>"

    doc = ("<html>" + table(2024, 913) + "</html>").encode()
    with patch.object(f, "fetch", return_value=doc):
        result = invoke(
            "inspect", url=url, query="2024 balance sheet property and equipment"
        )
        content = invoke("open", url=url, slice_id=result["outline"][0]["slice_id"])[
            "content"
        ]
        assert "2024" in content and "913" in content and "105" not in content
    with patch.object(
        f,
        "fetch",
        return_value=b'<a href="/volumes/2024.acl-long/">Latest</a><a href="/volumes/2023.acl-long/">Previous</a>',
    ):
        assert "2024.acl" in f.routes("ACL main conference latest", "")[0][0]
        assert "2023.acl" in f.routes("ACL main conference previous", "")[0][0]


if __name__ == "__main__":
    test_fiscal_year()
    test_source_extraction()
    test_roundtrip()
    print("Offline Flame tests passed")
