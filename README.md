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
Select Live web · Semantic in the browser. Web queries go to the SliceSearch backend and Exa. The backend uses Wikimedia search and full article extracts, Mwmbl for general web results, and Stack Exchange for programming queries. Exa can receive candidate URLs for extraction. Public search has rate limits. Avoid sensitive queries. Wikipedia remains an independent option. The Python /web route still serves the Wikipedia integration. Browser web results are kept separate from the local SQLite index.

The app requests five results. Expand a title to read its excerpt or visit the source. The starred source supplied the top passage. The browser compares up to three full texts, trying the remaining URLs if all three fail. Ranking considers query terms, agreement among results, expected answer form and nearby context. The result may be incomplete or incorrect. Quote checking uses the selected source text when available.


## Full-page measurements and suggestions
For Exa results the baseline is extracted page text. The Wikipedia fallback uses the article extract. For a live search we now request the cited URL through Exa web_fetch_exa without a relevance query. We follow explicit continuations up to six calls, remove the provider envelope, and require the returned passage to appear verbatim. Only the cited page contributes to the baseline. The full page is the reader's extracted document, which can differ from rendered HTML, dynamic content or the latest site revision.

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

## Live question benchmark, December 26, 2026

SliceSearch-Live.csv covers 100 new English factual questions across ten topic groups. Two earlier batches of 100 each informed development. This is an internal test with familiar question types. It does not measure general open-web accuracy. The final questions and answer patterns were fixed before discovery (SHA256 23433fc8187a1aef10a6d50dcedc4ea9ce3ff6f6f8767931b50cb34447c46061). A variable initialization error interrupted the first scoring attempt and was corrected before reviewing results.

Exa hit its public rate limit. This run used connected live web search for discovery, preferring distinct hosts and HTML, then direct HTTPS retrieval and BeautifulSoup to extract body text excluding scripts, navigation, footers, hidden markup and forms. Up to five candidates per query were passed to the browser ranking code. The selected results span 67 hostnames. The same candidate set went to the previous excerpt ranker. Results can vary by provider. This tests the ranking and payload code separately from the deployed network path. No page snapshots are redistributed. The older benchmark.py still exercises the separate fixed-page test above.

The old and new passages matched 59 and 96 expected patterns respectively. A single AI reviewer checked question, evidence and citation for answer support, including conventional element tables, alternate spellings and spelled-out numbers. Incidental mentions and ambiguous answers fail. This evaluates short answer retrieval, not every statement on the page. Rows 16 and 86 were supported despite pattern misses. Rows 37, 47, 48 and 54 had misleading matches.

On the unseen run, 94 answers were supported, 97 searches saved at least 70%, and 91 met both. One excerpt (21) had no full page and no savings credit. The average reduction over 99 measured pages was 89.76%. Columns prefixed unseen_ preserve this run. After review we added sentence selection for over-budget passages and replayed the same data. Only rows 6 and 74 changed. All 99 measured pages reached 70%, including 13 below 500 tokens. Mean savings reached 90.15%, with 93 of 100 meeting both goals. This replay is not another blind trial. Very short pages can still exceed budget. The response includes its URL. Search, page downloads and ranking costs are excluded.

To erase local history, select Clear history and then Delete all. Cancel keeps the entries. Previously started searches cannot restore erased records in that tab.

## Direct deployment test and attachments – December 26, 2026

The direct test is the best available indicator of production performance. SliceSearch-Direct.csv records 100 additional English questions with predefined answer keys across practical technology, travel, cooking, units, sports and science. They are author-created questions, not customer logs or an independently sampled distribution. The question file SHA256 was 0c0c6c6fe9e9ca8fd9c39d6fbdd10849a1c06c916e91265ed944d56ed13ca79f. Exact questions were checked against the three previous live sets. Topics overlap.

The test opened the public deployment in Chromium, disabled live suggestions and submitted all 100 via the search form in three tabs before the animation update. No alternate search service, offline replay or retries by the test harness. The app's own retries and Wikipedia fallback remained enabled. At least one HTTP 429 occurred during 93 searches, including some that still obtained valid results. A single AI reviewer checked the returned passages in context for support of the expected answer. Equivalent units, spellings and formulas count. An unrelated mention, ambiguous URL or unsupported guess fails. This measures evidence retrieval, not generated responses.

| Provider | Searches | Supported | ≥70% reported savings | Both |
|---|---:|---:|---:|---:|
| Exa | 70 | 57 | 65 | 52 |
| Wikipedia fallback | 30 | 7 | 30 | 7 |
| Combined | 100 | 64 | 95 | 59 |

The average across 99 measured responses was 85.67%. Search 23 was unmeasured. Searches 33, 46, 47 and 64 fell below 70%. All four had fewer than 110 reported source tokens. Among 24 measured sources under 500 tokens, 20 cleared the threshold. The app uses the text supplied by each provider. Several appeared incomplete, especially rows 82 and 88. These are dashboard measurements, not independent confirmation of full original pages. Discovery and processing costs are excluded. The two numeric targets did not hold in this run. Passage hashes are included instead of republishing scraped pages.

## Using the updated search box

Attach files opens the native picker. Drag files onto the page or paste an image. Attachments switch to local search. Up to eight files can be open in one tab. Text, Markdown, JSON, CSV, LOG, SRT, VTT, DOCX and text PDFs up to 20 MB each can be searched, with a limit of 300,000 characters and 200 PDF pages. Tables, complex layouts and scanned documents may require manual notes. PDF.js 4.10.38 and fflate 0.8.2 are bundled with licenses in both HTML files.

Images, audio and videos up to 100 MB each use browser-native previews when supported. Add descriptions, transcripts or subtitle files to search media. No automatic OCR, video analysis or speech recognition. Attachments are local to this tab and are not saved to search history. Remove all or reload to clear them. Switching back to a web mode sends typed queries to the selected web services.

The active search stage and elapsed time appear while work is pending. Stop discards the result, though requests already sent may finish. Show full answer skips the word reveal. Reduced motion skips animations. The passage is retrieved before animation starts.

## GitHub Pages retrieval evaluation — December 27, 2026

The v3 GitHub Pages benchmark covered the previous release. The site at https://refurbishedphones001-tech.github.io/SliceSearch-Demo/ searches for article candidates, checks direct topic matches, compares up to three reference extracts when general web sources are limited and scores candidate passages for question type, relevance and response size. A rate limit during discovery pauses further Exa discovery attempts in that tab for 60 seconds. Wikipedia receives fallback search terms. No external answer model is used. The budget is a ranking preference and cannot be guaranteed on arbitrary documents.

Two separate batches were submitted through the public GitHub Pages search form. The Chromium runner used two clean tabs with suggestions off, checked each tab's HTML against the local build byte for byte and waited for the answer animation to finish. A version query string avoided stale site caches. There was no alternate discovery service or local result injection. Each batch used 100 newly written practical English questions and expected answers prepared before the run. They were not sampled from customer traffic. Topics overlap across sets. There was no filtering by outcome.

| Build and CSV | Exa selected | Wikipedia selected | Supported | ≥70% saved | Both | Mean reduction |
|---|---:|---:|---:|---:|---:|---:|
| SliceSearch-Pages-v2.csv | 51 | 49 | 70 | 99 | 69 | 89.46% |
| SliceSearch-Pages-v3.csv | 0 | 100 | 64 | 100 | 64 | 95.39% |

V2 selected 49 supported Exa answers and 21 supported fallback answers. V3 was revised after reviewing v2. All v3 selections used live Wikipedia because discovery remained rate limited and the browser backed off between attempts. These are different test sets with different provider mixes. A direct comparison cannot isolate the impact of code changes. Neither run demonstrated 90% accuracy. All 5 v3 sources below 500 tokens met the savings threshold, with 2 supporting the expected answer. The smallest v3 input was 190 tokens. Minimum v3 savings were 73.68%.

A single AI reviewer judged whether the displayed evidence and its citation support the expected answer. Equivalent forms and straightforward inferences count. Incidental mentions, wrong subjects and missing answers fail. Review notes explain misses. This is a retrieval test, not an independent factual audit. The domain of all final-run sources was Wikipedia. Do not extrapolate to the full web.

For savings, we used 100 × (1 − tokens in compact JSON [URL, passage] / provider-supplied document tokens). Browser cl100k_base counts for the returned payload matched independent Python tiktoken counts in all 200 rows. Source counts are the app's reported extracted text, not independently verified copies of rendered pages. Search costs, provider calls and ranking are excluded. The http_429s column counts rate-limited HTTP responses observed by that tab during each search. A zero does not mean Exa was available during backoff.

### Reproduce the checks

Run from the project directory with dependencies installed. The online test sends your CSV questions to live providers. Use a new output folder per run. Live results can change. The browser harness is a portable adaptation of the test runner and verifies the current demo. Reusing the CSV is a replay, not another unseen test.

    node check-ranking.cjs
    python -m pip install playwright
    python -m playwright install chromium
    python pages_benchmark.py SliceSearch-Pages-v3.csv --out benchmark-cache/run3
    python audit_pages.py benchmark-cache/run3 > token-audit.csv

For a fresh test use a CSV with a question column. Keep reference answers separate from the app and review the saved JSON passages individually. Raw test output stays local. The published CSV includes URLs and hashes for inspection without copying web pages.

| Version | Published index.html Git blob | SHA256 of question and key lines (question, vertical bar, key, LF) |
|---|---|---|
| v2 | bbac803aab59ea0137e2a476e34918e88131e520 | ff2b119984abd00e4c196850545a4f2032258a0f332441153da5991a3b070455 |
| v3 | 54d74bf7aceacf6f593f4530b9d96a853a6e81ca | 72bdcd0064e6e1d59204c303f311f6916c7ef7b7b9bba688fcf58d2cf4096c8b |

## GitHub Pages v4

[Try the deployed app](https://refurbishedphones001-tech.github.io/SliceSearch-Demo/). Mwmbl and Exa run concurrently. Mwmbl adds up to six HTTPS results. Wikipedia can supply article text for relevant search hits even when Exa throttles requests. General web extraction still depends on Exa. There is no guarantee of provider availability.

Ranking uses question type, title relevance, introductory definitions and measurement units. Before returning a measured result the app checks that its passage occurs in the retrieved text. The related-terms notice looks for overlap in names or numbers and query terms on another host. This is a review aid and cannot confirm a fact. Read the cited passage. An excerpt alone has no measurable full-document savings.

Run node check-ranking.cjs for the offline provider and ranking tests. Use pages_benchmark.py with a fresh CSV containing a question column to test the public site. The CSV expected answers are for scoring only. The site never receives them.

### V4 live test

SliceSearch-Pages-v4.csv records 100 new English questions and expected answers written for this run. They were checked for exact duplicates against prior CSVs. Four Chromium tabs submitted the questions through GitHub Pages with suggestions disabled. Both the served HTML and local demo had Git blob 9a6019e4966b60afe3814e586b0e3ff742552e3e. The scoring rules above apply. These are factual lookups rather than a representative sample of search traffic.

* 73/100 cited passages supported the expected answer.
* 99/100 met the 70% reduction threshold. Mean savings were 95.30% and minimum savings were 73.68% across 99 measured results.
* 72/100 met both conditions.
* Mwmbl returned HTTP 200 on 100 queries. This measures endpoint availability during this run. It does not establish result quality. Selected sources by route were {'Wikipedia fallback': 85, 'Mwmbl → Wikipedia': 7, 'Mwmbl': 1, 'Exa': 7}.

Recounting applies to the outgoing URL and passage only. The denominator comes from the app's extracted text. Search, network and extraction costs are excluded. The test used different questions from v3, so differences cannot be attributed solely to provider changes.

## V5 retrieval and evaluation

The deployed [GitHub Pages app](https://refurbishedphones001-tech.github.io/SliceSearch-Demo/) calls the public SliceSearch Worker at /v5/search. Its standalone adapter is in search-backend.mjs. The hosted version shares the existing suggestion service. Only fixed provider destinations are supported. The gateway sends no account credentials. Avoid personal information in search terms. The endpoint sends web queries to Mwmbl, Wikipedia and, for programming topics, Stack Exchange. Exa discovery and page extraction run from the browser. When the gateway fails, direct browser requests can supply fallback results.

Each candidate needs a passage with a source. Up to 48 high-scoring candidates enter local latent semantic analysis. The browser normalizes terms and concept aliases, computes a TF-IDF Gram matrix, estimates the leading eight singular directions by power iteration and blends projected cosine similarity with lexical similarity and relation scores. This small query-specific model does not require an external language model. The final selection prefers passages within budget. A verbatim check can establish provenance but cannot establish factual correctness.

An accepted Stack Overflow answer uses the returned answer text as its denominator. It is not the entire discussion. Wikimedia uses article extracts. Exa uses page reader text. Search and extraction costs are outside the reported reduction. The denominator is supplied by the app. Only the serialized citation and passage are independently tokenized during the audit.

Offline checks

    node check-backend.mjs
    node check-ranking.cjs
    python check.py

Direct browser test with the recorded questions

    python pages_benchmark.py SliceSearch-Pages-v5.csv --tabs 4 --out benchmark-cache/run5
    python audit_pages.py benchmark-cache/run5

### V5 live benchmark

The 100 English questions and keys were written for this evaluation, checked against earlier CSVs for exact duplicates, and frozen before the run. These are factual lookups, not sampled user traffic. Four Chromium tabs submitted only the questions through GitHub Pages with suggestions disabled. The demo HTML matched Git blob a785630fc5c3613ef075fde42251529c595bc292. The key file SHA-256 was ebc0d88cb37f6b77125957a8f7d34575df73dd783d87abcccdbf398a53950018. A single AI reviewer compared the top cited passage and title to each key, accepting equivalent language and straightforward inferences. The CSV records reasons for misses. Questions differ across versions.

* 76/100 supported the keyed answer.
* 100/100 met the reduction threshold, with mean 95.77% and minimum 70.08% among 100 measured results.
* 76/100 met both criteria.
* The app reported an API response with candidates in 99 cases and reranked measured passages in 100 cases. A backend response can contain only snippets. The selected source may come from direct fallback.
* 100 citations pointed to Wikipedia. This limits generalization to open web searches.
* Median time to display was 4.29 seconds. Browser HTTP counts exclude server-side requests.

## TryProduck · Hack the Flame 2.0 · Team Eclipse.exe

The local Python adapter in `flame.py` implements the find, inspect and open operations of agent-search/1. It selects public sources by topic and role, retrieves documents over HTTPS, and ranks passages and table rows against the query. Open returns the selected evidence with its slice ID. The GitHub Pages app uses a separate browser engine.

### Official Practice results

| Build | Solved out of 55 | Blocker 1 out of 15 | Median tokens reported by Flame |
| --- | ---: | ---: | ---: |
| Original | 0 | 0 | — |
| First retrieval revision with failed network access | 0 | 0 | — |
| Corrected HTTPS proxy and source routing | 11 | 6 | 524 |
| Revised passage and table selection | 26 | 13 | 279 |
| Report exhibits, definitions and opinion extraction | 29 | 13 | 248 |
| Fiscal-year matching, retries and expanded sources | 32 | 15 | 217 |
| Search result ranking and fixture support | 34 | 15 | 230 |
| Publisher links and review filtering | 37 | 15 | 262 |
| More complete source passages | 40 | 15 | 269 |
| Court PDFs and short replies | 40 | 15 | 269 |
| PDF spacing and landmark retrieval | 42 | 15 | 299 |
| Event dates and role-specific searches | 45 | 15 | 380 |
| Shorter discovery replies and dated tables | 45 | 15 | 217 |
| Compact outlines and contextual evidence | 45 | 15 | 196 |

The published build scored 45/55 with all 15 Blocker #1 tasks solved. Across these last three runs the sum of grader-reported reply tokens for all 55 tasks went from 27,476 to 19,546 to 18,403. This is a 33.0% reduction overall and a 48.4% reduction in median reply tokens relative to the first 45/55 run. The same ten tasks remain unsolved. The following table lists the remaining misses for the published build. Direct requests to AWS Lambda and Google Cloud Run documentation returned HTTP 403 during local checks.

| Grader reason | Remaining Practice tasks |
| --- | --- |
| missing_fact | A2-13, A2-15, A5-07, B4-1, B6-1, B9-5, B9-6, H-FV-01 |
| wrong_source | A2-05, A2-08 |

These are repeated Practice runs. We used Practice prompts and grader feedback to tune retrieval. The results do not estimate accuracy on unseen tasks. The median token count alone cannot establish a percentage reduction. No Final attempt was used.

The adapter covers selected public sites, including SEC filings, standards registries and technical documentation. It ranks public search links within the same benchmark site group. For fixture forum reads it accepts an organizer-provided account only on the matching HTTPS login host. Private replies stay in memory and require matching account information to open. Authentication coverage is incomplete. Date filtering and source coverage remain incomplete.

The updated parser follows links to annual report exhibits, matches fiscal years, preserves definition lists and isolates judicial opinions from commentary. For ACL proceedings it reads the front matter from up to 24 PDF pages with pypdf. For selected appeals court opinions the adapter extracts up to 70 pages, preferring Poppler’s pdftotext when installed and falling back to pypdf. The Practice environment used Poppler. Other PDFs are unsupported. Short linked CSV results can supplement public benchmark studies when they share the study’s origin. Multi-hop retrieval uses entity links and structured records, with no guarantee that all required facts are present.

### Local checks

Install the Python dependencies from requirements.txt. Run `python3 check_flame.py` for offline checks. For a live smoke check, install Node 22 or later and download run-benchmark.sh from the [official guide](https://hack.produck.dev/flame/benchmark/). In Bash run

    MODE=check ENGINE_CMD="python3 flame.py" QUERY="Voice over Internet Protocol" bash run-benchmark.sh

This checks the retrieval round trip without submitting a scored run.
