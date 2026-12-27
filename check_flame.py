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


if __name__ == "__main__":
    test_roundtrip()
    print("Offline Flame tests passed")
