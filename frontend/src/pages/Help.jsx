// How data extraction works — a developer-facing explainer of the pipeline
// in ukg_extract_pipeline_dashboard.py: the endpoints it calls, the dates
// each response carries, and how one response feeds the next request.
// The diagrams are inline SVG in the Techne Path tokens so the labels stay
// crisp and match the app without any image assets.

function Method({ children }) {
  return <span className={`ep-method m-${children.toLowerCase()}`}>{children}</span>;
}

function Endpoint({ method, path }) {
  return (
    <p className="ep">
      <Method>{method}</Method>
      <code>{path}</code>
    </p>
  );
}

function Stage({ kicker, title, children }) {
  return (
    <section className="stage">
      <p className="stage-kicker">{kicker}</p>
      <h2>{title}</h2>
      {children}
    </section>
  );
}

function WindowFigure() {
  return (
    <figure>
      <img
        src="/help/window.png"
        alt="The extraction window drawn over the full pay-period calendar; only pay dates inside it are kept"
        loading="lazy"
      />
    </figure>
  );
}

function RelayFigure() {
  return (
    <figure>
      <img
        src="/help/relay.png"
        alt="A relay: the calendar response feeds window requests, whose responses feed per-employee requests, whose results consolidate to one CSV per table"
        loading="lazy"
      />
    </figure>
  );
}

export default function Help() {
  return (
    <div className="help">
      <h1>How data extraction works</h1>
      <p className="lead">
        This page explains what happens when the console extracts data from
        UKG: which API endpoints run, in what order, the dates each response
        carries, and how one response becomes the input to the next request.
        It is written for developers reading the pipeline for the first time;
        the source of truth is <code>ukg_extract_pipeline_dashboard.py</code>.
      </p>

      <Stage kicker="The run window" title="Start and Stop dates bound everything">
        <p>
          Every extraction runs with a <strong>Start</strong> and{" "}
          <strong>Stop</strong> date. Stop defaults to today (UTC) and Start to
          30 days before that; both can be set per run. They travel to UKG as
          timestamps like <code>2026-12-01T00:00:00.000Z</code>.
        </p>
        <p>
          One counter-intuitive fact before any endpoint details: the first
          request is <em>not</em> &ldquo;give me pay periods between Start and
          Stop&rdquo;. The calendar endpoint returns the whole calendar no
          matter what the window is — the window is applied in code, right
          after the response arrives.
        </p>
        <WindowFigure />
      </Stage>

      <Stage kicker="Stage 1" title="Pull the pay-period calendar — whole">
        <Endpoint method="GET" path="payroll/v1/paygroup-payperiods" />
        <p>
          One paged request sequence, 1000 rows per page (<code>per_Page</code>).
          The pipeline follows the <code>Link</code> response header until the
          last page, exactly the way a browser follows &ldquo;next&rdquo;
          links. Each returned row carries a <code>payGroup</code> and a{" "}
          <code>payDate</code> — the date employees were actually paid — plus
          fields like the pay frequency.
        </p>
        <p>
          From this single response the pipeline builds two lists that the rest
          of the run reads:
        </p>
        <ul>
          <li>
            <strong>in-range pay dates</strong> — every <code>payDate</code>{" "}
            that falls inside the Start/Stop window; and
          </li>
          <li>
            <strong>every pay group seen</strong> — kept whole, even groups
            with no in-window pay date (Stage 2 explains why).
          </li>
        </ul>
      </Stage>

      <Stage kicker="Stage 2" title="Pay statements — one POST per pay group">
        <Endpoint method="POST" path="payroll/v1/companies/pay-statements" />
        <p>
          The request body carries the window and the group:{" "}
          <code>{"{ startDate, endDate, payGroup, page: 1, per_Page: 1000, pagesCount: 1 }"}</code>.
          This endpoint paginates differently from Stage 1: the page number
          lives <em>in the JSON body</em>, so the paginator re-POSTs with{" "}
          <code>page</code> incremented until a page comes back short.
        </p>
        <p>
          There is one request per cached pay group — even a group whose pay
          dates all fall outside the window gets one, because{" "}
          <code>startDate</code>/<code>endDate</code> bound the result anyway.
          The window does the filtering; the group list just says which
          companies to ask.
        </p>
      </Stage>

      <Stage kicker="Stage 3" title="Register and deductions — one GET per pay date">
        <Endpoint method="GET" path="payroll/v1/pay-register?payDate=…&per_Page=1000" />
        <Endpoint method="GET" path="payroll/v1/payroll-deductions-history?payDate=…&per_Page=1000" />
        <p>
          Here the in-range pay dates from Stage 1 become request parameters:
          one GET per date, several dates in flight at once. Each response only
          covers the pay runs that actually happened on that date.
        </p>
        <p>
          The pay-register response carries an <code>employeeId</code> on every
          row. The pipeline collects the distinct values — that set is the
          entire input to Stage 4.
        </p>
      </Stage>

      <Stage kicker="Stage 4" title="Employee details — one GET per employeeId">
        <p>
          For every distinct <code>employeeId</code> cached in Stage 3, the
          pipeline calls six detail endpoints — all with the same{" "}
          <code>employeeId</code> query parameter:
        </p>
        <table>
          <thead>
            <tr>
              <th>Endpoint</th>
              <th>id parameter</th>
              <th>Returns, among others</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><code>personnel/v1/employee-employment-details</code></td>
              <td><code>employeeId</code></td>
              <td>
                status, <code>original_hire_date</code>,{" "}
                <code>last_hire_date</code>, <code>date_in_job</code>,{" "}
                <code>termination_date</code>, pay group
              </td>
            </tr>
            <tr>
              <td><code>personnel/v1/employee-job-history-details</code></td>
              <td><code>employeeId</code></td>
              <td>job rows with effective dates</td>
            </tr>
            <tr>
              <td><code>personnel/v1/compensation-details</code></td>
              <td><code>employeeId</code></td>
              <td>rate and salary snapshot</td>
            </tr>
            <tr>
              <td><code>personnel/v1/person-details</code></td>
              <td><code>employeeId</code></td>
              <td>name and personal details</td>
            </tr>
            <tr>
              <td><code>personnel/v1/employee-demographic-details</code></td>
              <td><code>employeeId</code></td>
              <td>demographic profile</td>
            </tr>
            <tr>
              <td><code>personnel/v1/employee-education</code></td>
              <td><code>employeeId</code></td>
              <td>education history</td>
            </tr>
          </tbody>
        </table>
        <p className="note">
          If the window contains no pay dates at all, no{" "}
          <code>employeeId</code>s were cached and these stages write empty
          output. That is the correct result, not a failure: nobody was paid in
          the window, so nobody has details to fetch.
        </p>
      </Stage>

      <Stage kicker="The relay" title="How a response becomes the next request">
        <p>
          The pipeline is a relay: each leg&rsquo;s response hands the next leg
          its parameters. The handoffs live in an in-memory cache that exists
          for the duration of one run and is gone when the run ends.
        </p>
        <RelayFigure />
        <table>
          <thead>
            <tr>
              <th>A response carries</th>
              <th>Cached as</th>
              <th>Consumed by</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><code>payGroup</code> (calendar)</td>
              <td>pay groups</td>
              <td>statements POST body (Stage 2)</td>
            </tr>
            <tr>
              <td><code>payDate</code>, in window</td>
              <td>pay dates</td>
              <td>register + deductions query (Stage 3), reconciliation coverage</td>
            </tr>
            <tr>
              <td><code>employeeId</code> (register rows)</td>
              <td>employee ids</td>
              <td>six detail GETs (Stage 4)</td>
            </tr>
          </tbody>
        </table>
      </Stage>

      <Stage kicker="Under the hood" title="dlt: how the data actually moves">
        <p>
          The stages above decide <em>what</em> to request from UKG. dlt is the
          library that does the moving: it paginates, retries, types the
          columns, and writes the files that end up on a tenant&rsquo;s Files
          page. It has no dashboard of its own here — it is plumbing, and
          knowing where its settings live explains most of its behavior.
        </p>

        <h3>The .toml files worth knowing</h3>
        <table>
          <thead>
            <tr>
              <th>File</th>
              <th>What lives there</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><code>.dlt/config.toml</code></td>
              <td>
                Non-secret settings: the retry policy (10 attempts, 1.5&times;
                backoff, 120&thinsp;s timeout), the destination —{" "}
                <code>filesystem</code> — and its <code>bucket_url</code>{" "}
                (where files land), plus{" "}
                <code>disable_compression</code> so extracts stay plain
                readable <code>.csv</code>/<code>.jsonl</code> instead of
                gzip.
              </td>
            </tr>
            <tr>
              <td><code>.dlt/secrets.toml</code></td>
              <td>
                Credentials: the UKG tenant keys, the service account, and
                optionally <code>START_DATE</code>/<code>END_DATE</code>.
                Code reads them only through{" "}
                <code>dlt.secrets[…]</code> — values are never printed,
                logged, or written to extracts.
              </td>
            </tr>
            <tr>
              <td><code>.dlt/state</code>, <code>.dlt/data</code></td>
              <td>
                dlt&rsquo;s local working area: schema records and load
                bookkeeping between runs. Safe to inspect, no credentials.
              </td>
            </tr>
          </tbody>
        </table>
        <p className="note">
          The console never edits the repo&rsquo;s config. Before each
          tenant&rsquo;s run it writes a fresh{" "}
          <code>.dlt/config.toml</code> inside that tenant&rsquo;s own
          directory, with <code>bucket_url</code> pointing at{" "}
          <code>&lt;extracts root&gt;/&lt;tenant-slug&gt;/data_extracts</code>{" "}
          — one dlt destination per tenant, so tenants never share files.
        </p>

        <h3>Folders worth knowing</h3>
        <ul>
          <li>
            <code>&lt;extracts root&gt;/&lt;tenant-slug&gt;/data_extracts/ukg_extracts/&lt;table&gt;/</code>{" "}
            — dlt&rsquo;s output: part files per run, and (for pay statements)
            one <code>.jsonl</code> file per API page. Consolidation merges
            them into the single <code>&lt;table&gt;.csv</code> the Files page
            shows.
          </li>
          <li>
            <code>pipeline_metrics.sqlite</code> — one row per stage per run:
            rows, bytes, duration, and failure notes. The Metrics page reads
            it; a failed stage is recorded here too, not silently dropped.
          </li>
          <li>
            <code>.dlt/.workspace</code> — marks the dlthub workspace (the
            project root). Tooling uses it, the pipeline itself does not.
          </li>
        </ul>

        <h3>What dlt is doing inside each stage</h3>
        <p>
          Every stage except pay statements runs as{" "}
          <code>pipeline.run(resource(), loader_file_format=…)</code>. Inside
          that call dlt works in three phases:
        </p>
        <ol>
          <li>
            <strong>Extract</strong> — the generator (one of the stages above)
            yields plain Python dicts row by row. dlt buffers them in bounded
            chunks, which is why a long run never holds a whole table in
            memory.
          </li>
          <li>
            <strong>Normalize</strong> — dlt resolves the schema (column
            names, money as exact decimals, dates parsed) and writes the
            buffered rows into a <em>load package</em>: part files in the
            requested format, uncompressed per config.
          </li>
          <li>
            <strong>Load</strong> — the filesystem destination places those
            part files under <code>bucket_url/ukg_extracts/&lt;table&gt;/</code>.
            Every resource uses <code>replace</code>, so each run rewrites a
            table&rsquo;s files completely — the Start/Stop window defines
            what is in them, and nothing is appended from earlier runs.
          </li>
        </ol>
        <p>
          After Load, project code consolidates the part files into one{" "}
          <code>&lt;table&gt;.csv</code>, and the stage&rsquo;s metrics are
          recorded whether it succeeded or failed.
        </p>
        <p className="note">
          Pay statements are the one exception: they bypass{" "}
          <code>pipeline.run()</code> entirely. The runner POSTs per pay group
          and writes one <code>.jsonl</code> file per API page itself,
          recording its own metrics — because at that point dlt&rsquo;s trace
          would still belong to the previous stage.
        </p>
      </Stage>

      <Stage kicker="After the run" title="Pages become tables, tables become checks">
        <p>
          Every paged response lands on disk as <code>.jsonl</code> page files
          under <code>data_extracts/ukg_extracts/&lt;table&gt;/</code>, then a
          consolidation step merges them into one <code>&lt;table&gt;.csv</code>{" "}
          per table — the files you browse on a tenant&rsquo;s Files page.
        </p>
        <p>
          Data Reconciliation — the card on each tenant&rsquo;s page — reads
          those CSVs. The pay dates the calendar produced define each pay
          group&rsquo;s covered window — that is how an employee absent from
          pay statements gets classified as an expected recent hire rather than
          a gap: their start date is later than every covered pay date of their
          group.
        </p>
        <p className="note">
          Every HTTP call is logged as{" "}
          <code>METHOD path -&gt; status (ms)</code> in the run output. When a
          stage looks wrong, that trace is the first place to look.
        </p>
      </Stage>
    </div>
  );
}
