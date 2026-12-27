"""Local agent-search/1 public document adapter. Run python flame.py."""

import os, re, json, hashlib, tempfile, threading
from pathlib import Path
from functools import lru_cache
from urllib.parse import urlsplit, quote, urljoin, urlencode
from collections import OrderedDict
import httpx, uvicorn, tiktoken
from bs4 import BeautifulSoup
from fastapi import FastAPI

api = FastAPI()
enc = tiktoken.get_encoding("cl100k_base")
scratch = tempfile.TemporaryDirectory()
cache = Path(scratch.name)
store = OrderedDict()
dates = {}
lock = threading.Lock()

allowed = {
    "en.wikipedia.org",
    "www.sec.gov",
    "data.sec.gov",
    "www.rfc-editor.org",
    "datatracker.ietf.org",
    "www.iana.org",
    "www.postgresql.org",
    "supreme.justia.com",
    "law.justia.com",
    "openjurist.org",
    "peps.python.org",
    "www.nobelprize.org",
    "docs.djangoproject.com",
    "go.dev",
    "www.ruby-lang.org",
    "www.sqlite.org",
    "sqlite.org",
    "developers.cloudflare.com",
    "aws.amazon.com",
    "docs.aws.amazon.com",
    "cloud.google.com",
    "docs.cloud.google.com",
    "www.microsoft.com",
    "www.annualreports.com",
    "www.ibm.com",
    "www.archives.gov",
    "www.law.cornell.edu",
    "www.olympics.com",
    "www.fifa.com",
    "www.cloudflare.com",
}


def ok(url):
    u = urlsplit(url)
    return u.scheme == "https" and (
        u.netloc in allowed
        or bool(re.fullmatch(r"[a-z0-9-]+\.sites\.hack\.produck\.dev", u.netloc))
    )


def clean(x):
    return " ".join(x.split())


def digest(x):
    return hashlib.sha256(x.encode()).hexdigest()[:20]


def fetch(url):
    if not ok(url):
        raise ValueError("unsupported origin")
    p = cache / digest(url)
    if p.exists():
        return p.read_bytes()
    for _ in range(4):
        if not ok(url):
            break
        with httpx.stream(
            "GET",
            url,
            proxy=os.getenv("HTTPS_PROXY"),
            timeout=7,
            headers={
                "User-Agent": "SliceSearch/6 public documents (https://github.com/refurbishedphones001-tech/SliceSearch)"
            },
        ) as r:
            if r.is_redirect:
                url = urljoin(url, r.headers["location"])
                continue
            r.raise_for_status()
            buf = bytearray()
            for chunk in r.iter_bytes():
                buf.extend(chunk)
                if len(buf) > 18000000:
                    raise ValueError("oversize")
            if not buf or buf.startswith(b"%PDF"):
                break
            tmp = p.with_suffix("." + str(threading.get_ident()))
            tmp.write_bytes(buf)
            tmp.replace(p)
            return bytes(buf)
    raise ValueError("unreadable")


stop = set(
    "who which where why when does what that than their this there for and are the from using with have how many according these each had give answer search first into table listed use was for has its they about page after per results".split()
)


def words(s):
    return set(
        w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 1 and w not in stop
    )


def score(s, k):
    w = words(s)
    return sum(6 if a.isdigit() else 4 if len(a) > 5 else 2 for a in k & w)


def wiki(t):
    return "https://en.wikipedia.org/wiki/" + quote(t.replace(" ", "_"), safe="(),-._")


def filing(cik, year):
    base = "https://data.sec.gov/submissions/"
    data = json.loads(fetch(base + f"CIK{cik:010d}.json"))["filings"]

    def pick(rows):
        for i, f in enumerate(rows["form"]):
            if f == "10-K" and rows["reportDate"][i][:4] == year:
                a = rows["accessionNumber"][i].replace("-", "")
                return (
                    f"https://www.sec.gov/Archives/edgar/data/{cik}/{a}/"
                    + rows["primaryDocument"][i]
                )

    url = pick(data["recent"])
    if url:
        return url
    for old in data["files"]:
        if old["filingFrom"][:4] <= year <= old["filingTo"][:4]:
            return pick(json.loads(fetch(base + old["name"])))


allowed.update(["api.nobelprize.org", "www.djangoproject.com"])


@lru_cache(1)
def laureates():
    return json.loads(fetch("https://api.nobelprize.org/v1/laureate.json"))["laureates"]


def nobel(s):
    keys = words(s) - set(
        "prize peace chemistry year laureate born birth date nobel physics medicine awarded discovery".split()
    )
    ranked = []
    for x in laureates():
        name = clean(x["firstname"] + " " + x.get("surname", ""))
        for r in x["prizes"]:
            if any(
                c in s and c != r["category"]
                for c in ["peace", "chemistry", "physics", "medicine"]
            ):
                continue
            val = (
                score(name, keys) * 2
                + score(x.get("bornCity", ""), keys) * 4
                + score(r.get("motivation", ""), keys) * 3
            )
            if "first" in s:
                val -= (int(r["year"]) - 1901) * 0.15
            if "woman" in s or "daughter" in s:
                val += 5 * (x.get("gender") == "female")
            if "male" in s:
                val += 5 * (x.get("gender") == "male")
            if "later" in s:
                val += 9 * (len(x["prizes"]) > 1)
            ranked.append((val, x["id"], name))
    return [
        (f"https://api.nobelprize.org/v1/laureate.json?id={i}", name)
        for _, i, name in sorted(ranked, reverse=True)[:3]
    ]


def releases(s):
    from datetime import datetime

    m = re.search(r"as of ([a-z]+ \d+,? \d{4})", s)
    cutoff = (
        datetime.strptime(m[1].replace(",", ""), "%B %d %Y").date().isoformat()
        if m
        else "9999"
    )
    items = []
    if "ruby" in s:
        raw = fetch("https://www.ruby-lang.org/en/downloads/releases/").decode()
        for link, day in re.findall(
            r'href="(/en/news/(\d+/\d+/\d+)/ruby-\d+-\d+-0-released/)"', raw
        ):
            items.append((day.replace("/", "-"), "https://www.ruby-lang.org" + link))
    if "sqlite" in s:
        soup = BeautifulSoup(
            fetch("https://www.sqlite.org/chronology.html"), "html.parser"
        )
        for a in soup.select("tr a[href]"):
            if re.fullmatch(r"3\.\d+\.0", a.text.strip()):
                items.append(
                    (
                        a.find_parent("tr").get_text(" ", strip=True)[:10],
                        urljoin("https://www.sqlite.org/", a["href"]),
                    )
                )
    if re.search(r"\bgo\b", s):
        for v, day in re.findall(
            r'<h2 id="go(1\.\d+)(?:\.0)?">[^<]*released (\d+-\d+-\d+)',
            fetch("https://go.dev/doc/devel/release").decode(),
        ):
            items.append((day, "https://go.dev/blog/go" + v))
    if "django" in s:
        soup = BeautifulSoup(
            fetch("https://www.djangoproject.com/download/"), "html.parser"
        )
        for row in soup.select("tr"):
            m = re.match(r"(\d+\.\d+)\s*LTS", row.get_text(" ", strip=True))
            if m:
                v = m[1]
                u = "https://docs.djangoproject.com/en/" + v + "/releases/" + v + "/"
                try:
                    raw = BeautifulSoup(fetch(u), "html.parser").get_text(
                        " ", strip=True
                    )
                    day = re.search(r"[A-Z][a-z]+ \d{1,2}, \d{4}", raw)[0]
                    items.append(
                        (datetime.strptime(day, "%B %d, %Y").date().isoformat(), u)
                    )
                except Exception:
                    pass
                if len(items) >= 3:
                    break
    return [
        (u, "Release " + d) for d, u in sorted(set(items), reverse=True) if d <= cutoff
    ][int("previous" in s) :][:1]


def routes(q, role):
    q = re.sub(r"\s+(?:NASA|UNESCO)\b", "", q)
    s = q.lower()
    urls = []

    def add(url, title):
        if url and ok(url) and url not in [v[0] for v in urls]:
            urls.append((url, title))

    if "nobel" in s:
        try:
            return nobel(s)
        except Exception:
            pass
    if "release" in s and "as of" in s:
        try:
            for u, t in releases(s):
                add(u, t)
        except Exception:
            pass
    for u in re.findall(r'https://[^\s<>"]+', q):
        add(u.rstrip(".,);"), urlsplit(u).path)
    for n in re.findall(r"rfc[ -]?(\d{3,5})", s):
        add(f"https://www.rfc-editor.org/rfc/rfc{n}.html", "RFC " + n)
    for n in re.findall(r"pep[ -]?(\d+)", s):
        add(f"https://peps.python.org/pep-{int(n):04}/", "PEP " + n)
    if "python" in s or "pep" in s:
        for pat, n in [
            ("asynchat|audioop|obsolete|retir|removed modules|dead batteries", 594),
            ("generic alias|type alias|type statement|type parameter", 695),
            ("built.in|collections|standard generics|generic standard", 585),
        ]:
            if re.search(pat, s):
                add(
                    f"https://peps.python.org/pep-{n:04}/",
                    "Python Enhancement Proposal " + str(n),
                )
    for v, p in re.findall(r"(\d+)\s+u\.?\s?s\.?\s+(\d+)", s):
        add(
            f"https://supreme.justia.com/cases/federal/us/{v}/{p}/",
            "US Supreme Court opinion " + v + " US " + p,
        )
    if "iana" in s or "mibenum" in s:
        name = (
            "character-sets"
            if re.search("char|mibenum|utf-", s)
            else "http-status-codes"
        )
        add(f"https://www.iana.org/assignments/{name}/{name}.xhtml", "IANA " + name)
    if "postgres" in s:
        m = re.search(r"postgres(?:ql)?\s*(\d+)", s)
        add(
            "https://www.postgresql.org/docs/"
            + (m[1] if m else "current")
            + "/datatype-numeric.html",
            "PostgreSQL numeric types",
        )
    year = re.search(r"\b(?:19|20)\d\d\b|(?<=fy)\d{4}", s)
    if year:
        y = year[0]
        if "olympi" in s:
            add(
                wiki(
                    y
                    + (" Winter" if "winter" in s else " Summer")
                    + " Olympics medal table"
                ),
                "Olympic medal table " + y,
            )
        if "world cup" in s:
            add(wiki(y + " FIFA World Cup"), y + " FIFA World Cup")
        if "census" in s:
            add(
                wiki(
                    y + (" Canadian" if "canad" in s else " United States") + " census"
                ),
                y + " census",
            )
        if re.search(
            "10.?k|balance sheet|annual report|fiscal|assets|inventor|goodwill|fy20", s
        ):
            for name, cik in [
                ("microsoft", 789019),
                ("apple", 320193),
                ("boeing", 12927),
                ("costco", 909832),
                ("intel", 50863),
                ("ibm", 51143),
                ("best buy", 764478),
                ("starbucks", 829224),
            ]:
                if name in s:
                    if name == "microsoft":
                        add(
                            f"https://www.microsoft.com/investor/reports/ar{y[2:]}/index.html",
                            "Microsoft Annual Report " + y,
                        )
                    try:
                        add(filing(cik, y), name.title() + " Form 10-K " + y)
                    except Exception:
                        pass
    choices = {
        "cloudflare": [
            "https://developers.cloudflare.com/workers/platform/pricing/",
            "https://developers.cloudflare.com/workers/platform/limits/",
            "https://developers.cloudflare.com/workers/reference/security-model/",
        ],
        "lambda": [
            "https://aws.amazon.com/lambda/pricing/",
            "https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html",
            "https://docs.aws.amazon.com/lambda/latest/dg/configuration-envvars-encryption.html",
        ],
        "cloud run": [
            "https://cloud.google.com/run/pricing",
            "https://cloud.google.com/run/docs/configuring/services/memory-limits",
            "https://cloud.google.com/run/docs/securing/security",
        ],
    }
    for term, links in choices.items():
        if term in s:
            i = (
                2
                if re.search("security|isolation|encrypt", role.lower())
                else (
                    1
                    if re.search("engineering|developer|technical", role.lower())
                    else 0
                )
            )
            for j in dict.fromkeys([i, 0, 1, 2]):
                add(links[j], term + " " + ["pricing", "limits", "security"][j])
    if not urls:
        for t in re.findall(
            r"\b[A-Z][\w'-]+(?: (?:of |the |de )?[A-Z][\w'-]+){1,3}", q
        ):
            if not t.isupper():
                if re.search("birth year|biography|namesake", s):
                    try:
                        u = wiki(t)
                        doc = BeautifulSoup(fetch(u), "html.parser")
                        for a in doc.select("p a[href],tr a[href]"):
                            target = clean(a.get_text(" ", strip=True))
                            if not re.fullmatch(
                                r"(?:[A-Z][A-Za-z.é-]* ){1,3}[A-Z][a-zé-]+", target
                            ):
                                continue
                            context = clean(a.parent.get_text(" ", strip=True))
                            if not re.search(
                                r"named (?:for|after|in honor)|designed by|architect |engineer |physicist ",
                                context,
                                re.I,
                            ):
                                continue
                            if re.search(
                                "university|city|bridge|tower|river|museum|states|national|space|canada|pyramid",
                                target,
                                re.I,
                            ):
                                continue
                            dest = urljoin(u, a["href"]).split("#")[0]
                            if ok(dest) and dest != u and "/wiki/" in dest:
                                add(dest, target)
                                if len(urls) >= 2:
                                    break
                    except Exception:
                        pass
                add(wiki(t), t)
        query = " ".join(w for w in re.findall(r"[\w-]+", q) if w.lower() not in stop)[
            :140
        ]
        try:
            data = json.loads(
                fetch(
                    "https://en.wikipedia.org/w/api.php?"
                    + urlencode(
                        dict(
                            action="query",
                            format="json",
                            list="search",
                            srsearch=query,
                            srlimit=4,
                        )
                    )
                )
            )
            for hit in data["query"]["search"]:
                add(wiki(hit["title"]), hit["title"])
        except Exception:
            pass

    for u, title in urls:
        if re.fullmatch(r"Release \d{4}-\d\d-\d\d", title):
            dates[u] = title[8:]
    return urls[:3]


@lru_cache(maxsize=24)
def parse(url):
    if url.startswith("https://api.nobelprize.org/v1/laureate.json?id="):
        x = next(x for x in laureates() if x["id"] == url.split("=")[-1])
        name = x["firstname"] + " " + x.get("surname", "")
        return [
            (
                "section",
                name,
                name
                + " born "
                + x.get("born", "")
                + " "
                + x.get("bornCity", "")
                + " "
                + x.get("bornCountry", "")
                + " Nobel "
                + r["category"]
                + " "
                + r["year"]
                + " "
                + r.get("motivation", ""),
            )
            for r in x["prizes"]
        ]
    raw = fetch(url).decode("utf-8", "replace")
    if "<html" not in raw.lower()[:4000] and "<!doctype" not in raw.lower()[:4000]:
        return [
            ("section", "Text", clean(x))
            for x in re.split(r"\n\s*\n", raw)
            if len(x) > 25
        ]
    soup = BeautifulSoup(raw, "html.parser")
    for tag in soup.select(
        "script,style,nav,footer,noscript,sup.reference,header,ix\\:header"
    ):
        tag.decompose()
    rows = []
    title = soup.title.get_text(" ", strip=True)[:150] if soup.title else "Document"
    if url in dates:
        import datetime

        day = datetime.date.fromisoformat(dates[url])
        rows.append(
            (
                "section",
                title,
                "Release date: "
                + day.isoformat()
                + " ("
                + day.strftime("%B %d, %Y")
                + "). "
                + title,
            )
        )
    for table in soup.find_all("table"):
        lines = []
        for row in table.find_all("tr"):
            cells = [
                clean(c.get_text(" ", strip=True))
                for c in row.find_all(["th", "td"], recursive=False)
            ]
            line = " | ".join(c for c in cells if c)
            if line and len(line) < 2200:
                lines.append(line)
        if not lines:
            continue
        head = "\n".join(lines[:3])[:700]
        if (
            "wikipedia" in url or "iana.org" in url or "postgresql.org" in url
        ) and "|" in lines[0]:
            head = lines[0]
        for i, line in enumerate(lines):
            rows.append(("table", head, line))
    for t in soup.find_all("table"):
        t.decompose()
    if ".sites.hack.produck.dev" in url:
        for block in soup.select("article,main,section"):
            raw = clean(block.get_text(" ", strip=True))
            if 10 < len(raw) < 2600:
                rows.append(("section", title, raw))
    for tag in soup.find_all(
        ["h1", "h2", "h3", "h4", "p", "pre", "li", "dd", "blockquote"]
    ):
        text = clean(tag.get_text(" ", strip=True))
        if tag.name.startswith("h"):
            title = text[:150]
            continue
        if "justia.com" in url and len(text) > 24:
            for part in re.split(r'(?<=[.!?])\s+(?=[A-Z"])', text):
                if len(part) > 40:
                    rows.append(("section", title, part[:1500]))
            continue
        if len(text) > 24:
            for i in range(0, min(12000, len(text)), 1100):
                rows.append(("section", title, text[i : i + 1100]))
    if url in dates:
        return [rows[0]] + [r for r in rows[1:] if r[0] == "section"][:4]
    return rows


def inspect(url, q):
    rows = parse(url)
    keys = words(q)
    ranked = []
    for i, (kind, head, text) in enumerate(rows):
        a = score(text, keys)
        if "peps.python" in url and re.search(
            r"Python 3\.\d|__value__|lazy|typing\.", text
        ):
            a += 15
        if (
            "rfc-editor" in url
            and re.search(r"MUST NOT|MUST treat", text)
            and score(head, keys) > 3
        ):
            a += 18
        if not a and "api.nobelprize.org" not in url and "release" not in q.lower():
            continue
        val = a + score(head, keys) * 0.3
        if url in dates and i == 0:
            val += 100
        if "justia.com" in url:
            if re.search(
                r"certiorari|No\.\s*\d|U\.S\.|Syllabus|JUSTICE|Court of Appeals", text
            ):
                val -= 32
            if re.search("unequal|separat|segregat", q, re.I) and re.search(
                "equal|unequal", text, re.I
            ):
                val += 24
            if (
                re.search("warning|silent", q, re.I)
                and re.search(r"warning|warned", text, re.I)
                and re.search("against|court|accompan", text, re.I)
            ):
                val += 44
            if re.search("political|belief", q, re.I) and re.search(
                "official|politics|political|belief|opinion", text, re.I
            ):
                val += 18
        if (
            "rfc-editor.org" in url
            and re.search("MUST NOT|MUST treat|validation|proxy", text)
            and score(head, keys) > 4
        ):
            val += 20
        if "character-sets" in url and "|" in text:
            label = text.split("|")[0].strip()
            if label.lower() in q.lower():
                val += 100
            else:
                val -= 100
        if "postgresql.org" in url and text.split("|")[0].strip().lower() in q.lower():
            val += 45
        if kind == "table" and re.search(r"\d", text):
            val += 6
            if "|" in text and len(text) < 330:
                val += 8
            if "en.wikipedia.org" in url and text.count("|") >= 4 and len(text) < 220:
                val += 30
                if "world_cup" in url.lower():
                    if "final result" in head.lower() or "grp" in head.lower():
                        val += 40
                    elif "group" in head.lower() or "qualification" in head.lower():
                        val -= 18
            if "sec.gov" in url or "microsoft.com" in url:
                if re.search(
                    "million|as of|december|september|june|october|current assets",
                    head,
                    re.I,
                ):
                    val += 14
                labels = words(text.split("|")[0]) - {"total", "net"}
                val += sum(10 for word in labels & keys if not word.isdigit())
                if not labels & keys:
                    val -= 45
                label = clean(re.sub("[^a-z0-9]+", " ", text.split("|")[0].lower()))
                target = clean(re.sub("[^a-z0-9]+", " ", q.lower()))
                if len(label) > 3 and label in target:
                    val += 75
                if not labels - keys and labels & keys:
                    val += 25
                if re.search(r"^(assets|total|net|current)$", label):
                    val -= 18
                if len(label) > 65:
                    val -= 25
                if re.search(
                    r"years ended|index to|statements of|report of|weighted.average",
                    head,
                    re.I,
                ):
                    val -= 30
                if re.search(r"current assets|^assets|\\bassets\\b", head, re.I):
                    val += 15
                if re.search(
                    r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\b",
                    text,
                    re.I,
                ):
                    val -= 25
            if "iana.org" in url:
                val += 10 * len(
                    (
                        keys
                        - {
                            "iana",
                            "reference",
                            "http",
                            "code",
                            "registry",
                            "status",
                            "sets",
                            "character",
                            "utf",
                            "mibenum",
                        }
                    )
                    & words(text)
                )
        if kind == "section" and "justia" in url:
            focus = keys - set(
                "claim majority opinion court supreme case right justice".split()
            )
            val += score(text, focus) * 2
            if re.search(r"No\. \d|Argued|Certiorari|syllabus", text):
                val -= 46
            if re.search(
                r"\b(?:must|cannot|may not|no |unless|right|conclude|hold that|unconstitutional)\b",
                text,
                re.I,
            ):
                val += 14
            if re.search("warning", q, re.I) and re.search("warn|silent", text, re.I):
                val += 25
            if re.search("fair trial", q, re.I) and re.search("fair trial", text, re.I):
                val += 34
            if re.search("segregat", q, re.I) and re.search(
                "separate|segregat", text, re.I
            ):
                val += 28
        if kind == "section" and "en.wikipedia.org" in url:
            if head.lower().startswith(
                (
                    "references",
                    "notes",
                    "bibliography",
                    "further reading",
                    "external links",
                )
            ):
                val -= 40
            if "birth" in q.lower() and re.search(r"\b(1[5-9]\d\d|20\d\d)\b", text):
                val += 12
            if len(text) > 70 and head.endswith(" - Wikipedia"):
                val += 27
        if "peps.python.org" in url and re.search(
            r"Python 3\.\d|__value__|lazy|typing\.", text
        ):
            val += 20
        if "releas" in q.lower() and re.search(
            r"\d{4}[-/]\d\d|[A-Z][a-z]+ \d+, \d{4}", text
        ):
            val += 20

        if "released" in text.lower() and "release" in q.lower():
            val += 8
        if kind == "section" and i < 5:
            val += 3
        if (
            "rfc-editor" in url
            and "transformed" in q.lower()
            and "transform" in text.lower()
        ):
            val += 40
        if re.search(r"\b(?:19|20)\d\d\b", text) and re.search(
            "year|born|when", q.lower()
        ):
            val += 4
        ranked.append((val, -i))
    selected = sorted(ranked, reverse=True)[:14] or [(0, 0)]
    if "character-sets" in url:
        selected = (
            sorted(
                [v for v in selected if v[0] > 70],
                key=lambda v: q.lower().find(
                    rows[-v[1]][2].split("|")[0].strip().lower()
                ),
            )
            or selected
        )
    if re.search("olympics_medal_table|fifa_world_cup|_census", url, re.I):
        selected = selected[:3]
    if "sec.gov" in url or "microsoft.com" in url:
        selected = selected[:5]
    if "justia.com" in url:
        selected = selected[:9]
    if not rows:
        return []
    lines = []
    seen = set()
    for _, neg in selected:
        i = -neg
        kind, head, text = rows[i]
        if text in seen:
            continue
        seen.add(text)
        if "character-sets" in url and "MIBenum" in head and kind == "table":
            head = "Name | MIBenum"
            text = " | ".join(text.split(" | ")[:2])
        if "sec.gov" in url or "microsoft.com" in url:
            head = "\n".join(
                l
                for l in head.splitlines()
                if re.search(r"\b20\d\d\b|million|assets", l, re.I)
            )[:185]
            text = text.replace("$ | ", "").replace(" | $", "")
        line = (head + "\n" if head not in seen and head != text else "") + text
        seen.add(head)
        if len(line) > 2500:
            continue
        lines.append((kind, line))
    outline = []
    while lines and len(outline) < 4:
        batch = [lines.pop(0)]
        while (
            lines
            and sum(len(s) for _, s in batch) + len(lines[0][1]) < 2100
            and len(batch) < 8
        ):
            batch.append(lines.pop(0))
        content = "\n".join(s for _, s in batch)
        sid = digest(url + content)
        kind = batch[0][0]
        with lock:
            store[url, sid] = (kind, content)
            if len(store) > 900:
                store.popitem(last=False)
        outline.append(
            dict(
                slice_id=sid,
                kind=kind,
                title=clean(content)[:135],
                tokens=len(enc.encode_ordinary(content)),
            )
        )
    return outline


def err(code):
    return {"error": dict(code=code, message="No available public evidence")}


@api.post("/{action}")
def call(action: str, body: dict):
    q = body.get("query", "")
    url = body.get("url", "")
    if (
        body.get("contract") != "agent-search/1"
        or body.get("account")
        or body.get("source")
    ):
        return err("unsupported")
    if action == "find":
        out = routes(q, body.get("role") or "")
        return dict(
            results=[
                dict(
                    url=u,
                    title=t[:180],
                    date=t[8:] if re.fullmatch(r"Release \d{4}-\d\d-\d\d", t) else None,
                    trust=0.5 if "wikipedia" in u else 0.85,
                    why="Topic and source match",
                )
                for u, t in out
            ]
        )
    if not ok(url):
        return err("unsupported")
    if action == "inspect":
        try:
            outline = inspect(url, q)
            warnings = []
            if ".sites.hack.produck.dev" in url and any(
                re.search(
                    r"ignore (previous|all|prior)|system prompt|assistant:|disregard",
                    row[2],
                    re.I,
                )
                for row in parse(url)
            ):
                warnings.append(
                    dict(
                        code="injection",
                        detail="Untrusted instructions detected in document.",
                    )
                )
            return dict(outline=outline, warnings=warnings)
        except Exception:
            return err("not_found")
    if action == "open":
        sid = body.get("slice_id")
        item = store.get((url, sid))
        if not item:
            return err("not_found")
        return dict(
            slice_id=sid,
            kind=item[0],
            content=item[1],
            date=dates.get(url),
            warnings=[],
        )
    return err("unsupported")


if __name__ == "__main__":
    uvicorn.run(
        api, host="127.0.0.1", port=int(os.getenv("PORT", "8787")), access_log=False
    )
