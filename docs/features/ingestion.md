# Ingestion: downloading faculty lists

Status: Approved December 26, 2026.

"Ingestion" means getting data from other websites into our project. This note covers downloading the faculty lists for six departments, saving them, and turning them into one consistent list of people.

## Goal

This part is done when:

- [ ] One command downloads the AOS page, saves it and prints its faculty
- [ ] The same command works for all six departments, about 200 people in total
- [ ] Running it again when nothing changed saves nothing new
- [ ] A bad download never replaces good data
- [ ] Tests run without the internet, using saved pages

Out of scope: database tables, OpenAlex, the Symposium books (they will reuse the same downloader), and pages after the first 100 people.

## How it works

```
1. Download  ->  2. Check  ->  3. Save raw page  ->  4. Parse  ->  5. Check people
   (httpx2)      (is it the     (exact bytes,        (pull out     (enough of them?)
                  real page?)    plus a record)       the people)
```

**Why save the raw page before parsing it?** If the parser has a bug, we fix it and run it again on the saved file. We don't have to bother the website again, and we can always see exactly what a fact came from.

## Sources

Checked December 26, 2026.

| Department | Type | People | With email | With website |
| --- | --- | --- | --- | --- |
| AOS | HTML page | 20 | 20 | 20 |
| CS | Staff endpoint | 55 | 55 | 18 |
| Statistics | Staff endpoint | 36 | 36 | 17 |
| Psychology | Staff endpoint | 36 | 36 | 33 |
| Biochemistry | Staff endpoint | 27 | 27 | 23 |
| Kinesiology | Staff endpoint | 26 | 25 | 0 |

- **HTML page:** a normal web page. We find people by their place in the page's table.
- **Staff endpoint:** a public web address that returns the same list as JSON (labeled data, like a Python dictionary). It also sends a header, `X-WP-Total`, with the number of people we should have received.

The exact URLs live in one file, `sources.py`, so a moved page is a one-line fix.

## Data shapes

**Source:** one department we download.

| Field | Example |
| --- | --- |
| `department` | `"cs"` |
| `name` | `"Computer Sciences"` |
| `kind` | `"aos_html"` or `"uw_staff"` |
| `url` | the page or endpoint |
| `min_people` | `44` |

**RawDocument:** the record we keep for each saved page. It becomes the `raw_documents` table later.

| Field | Meaning |
| --- | --- |
| `url` | Where it came from |
| `fetched_at` | When we first saved this version |
| `last_checked_at` | When we last confirmed the page still looks like this |
| `content_hash` | A SHA-256 fingerprint of the page. Same bytes, same fingerprint |
| `storage_key` | The saved file's path, such as `faculty/cs/20261227T150405Z-1a2b3c4d.json` |

Each department's records are kept in a `history.json` file beside its saved pages, oldest first. We chose this over using only file names, which would lose the URL and the last-checked date. The database replaces it once the tables exist.

**FacultyRecord:** one person, in the same format for every department.

| Field | Can be blank? | Notes |
| --- | --- | --- |
| `department` | No | |
| `full_name` | No | As the site writes it, with extra spaces removed |
| `first_name`, `last_name` | Yes | Only when the source gives them separately. AOS doesn't, and we don't guess |
| `title` | Yes | Blank for 25 of 27 people in Biochemistry |
| `email` | Yes | |
| `website` | Yes | The professor's own site, when listed |
| `source_url` | No | So every fact can be traced |

## Files and function signatures

```
backend/src/brf/pipeline/
├── sources.py         # the six departments and their URLs
├── fetch.py           # download, robots.txt, retries, checks
├── storage.py         # save and load raw files
├── parse_faculty.py   # one parser per source type
└── __main__.py        # the command we run
```

```python
# fetch.py
async def fetch_page(client: httpx2.AsyncClient, url: str) -> FetchedPage: ...
async def fetch_sources(
    client: httpx2.AsyncClient,  # tests pass one that talks to a fake website
    sources: list[Source],
    store: RawStore,
    max_at_once: int = 4,
) -> list[FetchResult]: ...
def check_page(source: Source, page: FetchedPage) -> None: ...  # raises BadPageError

# storage.py
class RawStore(Protocol):
    def save(self, key: str, body: bytes) -> None: ...
    def load(self, key: str) -> bytes: ...

# parse_faculty.py
def parse_aos(body: bytes, source: Source) -> list[FacultyRecord]: ...
def parse_uw_staff(body: bytes, source: Source) -> list[FacultyRecord]: ...
```

- **`RawStore` is a Protocol**, which works like a Java interface: it lists the methods a storage class must have. We start with `LocalRawStore` (a folder on the Mac) and add an S3 version on January 16 without changing the downloader.
- **At most 4 downloads at once**, using an `asyncio.Semaphore`. Six pages gain little from this. It matters for the 200 OpenAlex searches that reuse the same approach.
- **Parsers take bytes and return a list.** They never touch the internet, so tests can hand them a saved page.

## What the fingerprint saves us

If the new fingerprint matches the last one, we skip saving and only update `last_checked_at`. We still have to download the page to compute the fingerprint, so this saves storage and repeat work, not downloads. On December 26 we downloaded all six sources twice, and every fingerprint matched.

## Design choices

### 1. Who counts as a professor?

- **A. Everyone in the site's own faculty category (chosen).** For CS that is "Core Faculty". It works even when the job title is blank.
- **B. Anyone whose title contains "Professor".** More precise when titles exist, but it would drop 25 of 27 people in Biochemistry.

### 2. How does the command get its settings on the Mac?

Today only Docker reads `.env`, and the database host in it, `db`, only exists inside Docker.

- **A. Run on the Mac with `uv run --env-file ../.env` (chosen).** Quick to rerun after a code change, and downloading needs no database. When loading starts on January 4, `.env` would use `localhost`, and `docker-compose.yml` would set the `db` host for the API container.
- **B. Run inside Docker.** Settings already work there. But every code change needs a rebuild, and saved files need a shared folder to survive.

With either option, pipeline settings get their own class, so the public API never needs the OpenAlex key to start.

### 3. Keep old versions of a page?

- **A. Keep every changed version (chosen).** We can see what a page said when we used it. Unchanged pages add nothing, and each file is under 1 MB.
- **B. Keep only the newest.** Simpler, but an old fact can no longer be traced.

### 4. What if a page suddenly has far fewer people?

- **A. A fixed minimum for each department (chosen).** About 80% of today's count, such as 44 of 55 for CS. Easy to explain and test. We must update it if a department really shrinks.
- **B. Compare with the last run.** Adjusts by itself, but the first run has nothing to compare with, and slow losses go unnoticed.

### 5. What name does our downloader give to websites?

- **A. The project name and a link to the GitHub repo (chosen).** This is good manners: a site owner can see who we are and ask us to stop. It makes the project visible to them.
- **B. A generic name.** More private, but it looks more like an unwanted bot. We would not include an email address in either case.

## Failure cases

In every case the old data stays, the problem is logged with the URL, and the other departments continue. The command ends with an error if any department failed.

| What goes wrong | How we notice | What we do |
| --- | --- | --- |
| Empty `202` reply ("accepted, but not ready") | Status isn't `200` | Treat it as an error. There is no data in it, so trusting it would look like everyone left |
| "Loading…" page | Right status, but wrong content type or no people in it | Error |
| Layout changed | Fewer people than `min_people` | Keep the raw page for debugging, reject the people |
| Page moved | `404`, or a redirect to a different address | `404` is an error. A redirect is followed and logged so we update `sources.py` |
| Some people missing | The count doesn't match `X-WP-Total` | Error. This also catches a list that grows past 100 |
| Site busy or slow (`429`, `5xx`, timeout) | Status or timeout | Try 3 times, waiting longer each time, then error |
| robots.txt forbids the page | Checked before every download | Don't download it. Error |
| Blank title, email or website | Empty text | Save as blank. Not an error |
| Mac shuts down during a save | Not needed | Write to a temporary file, then rename it, so there is never a half-written file |

## New dependencies

- **httpx2:** downloads pages, with async support. It is a continuation of httpx, maintained by the Pydantic team, and is used the same way. Our tests use the older httpx today, and FastAPI's test client now warns that httpx is deprecated there and asks for httpx2. Switching gives us one library for both jobs and removes the warning. The cost is that most tutorials still say `httpx`.
- **selectolax:** reads HTML and finds parts of a page. It is faster than BeautifulSoup, though fewer tutorials cover it.

Reading robots.txt, fingerprints and JSON all come with Python.

Two ignore files change too: saved pages go in `backend/data/`, which is added to `.gitignore` and `backend/.dockerignore`.

## Tests

- AOS parser on a saved page: right number of people, accents kept (`Ángel`), emeritus faculty left out
- Staff parser: blank title, blank email, blank website, double spaces in a name, a nickname in brackets
- Each failure case in the table, using fake replies instead of real websites
- Same page twice: one saved file, newer `last_checked_at`
- One department fails: the others still finish
- Never more than 4 downloads at once
