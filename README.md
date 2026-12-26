# SliceSearch • Hack the Flame 2.0
I built this local search prototype for blocker 1. It retrieves a source sentence using SQLite FTS5 BM25 and returns the section and source with it. No API key required.

## Run
Use Python 3.12 with SQLite FTS5. On Windows extract the ZIP and run Start.cmd with the Python launcher installed. Alternatively run these commands in a virtual environment.

    python -m pip install -r requirements.txt
    python app.py

First launch downloads the cl100k_base tokenizer. Open http://127.0.0.1:8000 and use /docs for interactive REST examples.

## Demo
1. Search “How many uploads per minute?” Show the 100 uploads per minute per workspace quote and expand the highlighted source.
2. Click Refund window. Compare the full text token count against the cited JSON response.
3. Add text from another document with # headings and search for a distinctive phrase. For a public static HTML page run this in a second terminal with the same Python environment.

       python app.py https://pypi.org/project/beautifulsoup4/

   On Windows use .venv\Scripts\python.exe instead of python. Refresh and search for screen scraping. Optionally supply a verified publication date as YYYY-MM-DD after the URL. Only import trusted public URLs. Some sites deny automated requests. Dynamic pages and PDFs are outside this prototype.

## Agent interface
GET /find?query=uploads searches indexed pages. Optional role gives literal matches a boost. Optional freshness is an earliest ISO date and excludes undated sources. Trust 0 means unverified. Pass the returned url and query to GET /inspect for an outline, warnings and candidate IDs. Pass url and slice_id to GET /open for the cited sentence. URL-encode parameters. The dashboard uses /search for diagnostics.

## Evaluation and limits
Run python check.py. Each results.txt line gives question, full text tokens, compact /open JSON tokens and percent saved. The eight hand-written tests use two fictional English documents. Counts exclude find, inspect, HTTP headers and dashboard requests. This is a retrieval comparison, not end-to-end agent usage or an official score. A short document may cost more with metadata. Keyword matches can be irrelevant or miss qualifications. Check the full source. No semantic verification or prompt injection protection. Keep local. Documents persist in index.sqlite in plain text. Stop the server and remove that file to reset all documents.

## Version 0.2
Use the Pitch link for the 5-slide walkthrough. For the live demo, choose Wikipedia, search Earth and check the article link. The query is sent to English Wikipedia. We index up to three introductory extracts locally and select the first article. Use the source selector to switch. The token baseline for this mode is the introduction only. Cached documents remain available through keyword search. A web query needs internet access.

Use Check an exact quote below a passage. Change 14 to 40 in the refund example. POST /verify with JSON fields url and claim returns evidence only for a whole sentence present in the index. Paraphrases can fail and a matching source can still be wrong.

For optional AI search run AI-Setup.cmd once online, then Start.cmd. On other platforms install ai.txt alongside requirements.txt. FastEmbed downloads sentence-transformers/all-MiniLM-L6-v2. Select AI and try “How do I get my money back?” Embeddings use up to 1000 characters each from the newest 256 candidate passages. The model missed “forgotten login credentials” during testing. Similarity is not confidence. Run python phase2.py after setup to reproduce the quote tests and print neural and live results.

The hosted demo uses in-browser keyword overlap and a separate tokenizer implementation. Its pasted documents disappear on reload. The Python server and neural option run locally only. Do not expose the local server to the public.

## Browser demo
Run python -m http.server 8080 --bind 127.0.0.1 --directory demo and open http://127.0.0.1:8080. GitHub Actions runs the eight retrieval tests and a JavaScript syntax check on pushes and pull requests.

## Live web search
Select Live web · Exa in the browser and enter a query. Only a submitted web query is sent directly to Exa's hosted MCP search service. Public search has rate limits. Avoid sensitive queries. Wikipedia remains an independent option. The Python /web route still serves the Wikipedia integration. Browser web results are kept separate from the local SQLite index.

The app requests five results. Expand a title to read its excerpt or visit the source. The starred source supplied the top passage. Ranking uses query overlap, source position and passage length. The result may be incomplete or incorrect. Quote checking is limited to the selected excerpt.


## Full-page measurements and suggestions
This supersedes the excerpt-only calculation above. For a live search we now request the cited URL through Exa web_fetch_exa without a relevance query. We follow explicit continuations up to six calls, remove the provider envelope, and require the returned passage to appear verbatim. Only the cited page contributes to the baseline. The full page is the reader's extracted document, which can differ from rendered HTML, dynamic content or the latest site revision.

Savings = 100 × (1 − compact cited JSON tokens / extracted page tokens), using cl100k_base. This measures agent context, excluding discovery, inspection, transport and provider costs. Missing, capped or mismatched text is unmeasured. Old records cannot be reliably recalculated because they lack original snapshots. Local samples use indexed text and are excluded from the full-page total.

## Live predictions and compact responses

With Live suggestions checked, web prefixes of 2–100 characters go to Google through the SliceSearch endpoint after a 280 ms pause. Wikipedia provides backup suggestions. Disable the checkbox for local history and examples only. Arrows select, Right completes, Enter searches and Escape dismisses. The standalone demo and Python UI use the hosted suggestion endpoint. The endpoint code is in suggestions.mjs.

For web queries we return [URL, exact passage]. Agent response JSON also offers [source number, exact passage] if the caller already has the source list. The number is one-based and valid only for that list. Only the standalone response contributes to the dashboard total. For local API clients, append &compact=true to /open and optionally &source_number=1 when the client already associates the URL with source 1. The original response remains the default.

## Controlled retrieval benchmark

I froze 100 new software and technology questions and expected-answer patterns before evaluating them. These are project tests, not an official or externally blinded set. The benchmark uses one predetermined page per question from 100 distinct hostnames. I corrected unavailable URLs using the same question and answer pattern. The final URLs and SHA256 fingerprints are in SliceSearch-100.csv. We extract HTML body text with BeautifulSoup, including navigation, without scripts, styling or hidden elements. The webResult function sees that page as its only candidate. This tests selection and packing separately from live Exa discovery, network failures, and page verification. I compared two formats on identical inputs using cl100k_base.

| Group | Mean original savings | Mean compact savings | Minimum compact | Pattern hits before and after |
|---|---:|---:|---:|---:|
| 100 pages | 95.54% | 96.80% | 85.06% | 47/100 |
| 16 pages of 500 tokens or less | 89.45% | 92.62% | 85.06% | 14/16 |

The total output fell from 3,941 to 2,886 tokens. All 100 returned passages stayed byte-identical. Matching an expected term can miss paraphrases or reward a wrong statement. A high compression score alone cannot establish correctness. Pages ranged from 198 to 78,311 tokens. Extremely short pages and long required answers can miss the threshold. For example, a separate 216-token JUT snapshot cost 85 tokens originally, 74 with the URL and 62 with an existing source list. Never count the linked format as standalone.

Run python benchmark.py with curl, Node 20+, Python and the project dependencies to fetch the final URLs and repeat. The script reports changed page hashes and unavailable pages. Source pages can change. Redistributing website snapshots is avoided. The saved run is in the CSV. The original and compact passage selections are asserted equal. Run python check.py for offline retrieval and API regressions after tokenizer initialization.
